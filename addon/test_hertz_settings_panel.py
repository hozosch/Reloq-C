"""Exercise live Hertz/WPM preview and NVDA's Apply/Cancel lifecycle."""
import builtins
import gettext
import io
import importlib.util
from pathlib import Path
import sys
import types


class Widget:
    def __init__(self,*args,**kwargs):
        self.value=kwargs.get('initial',False);self.label=kwargs.get('label','')
        self.enabled=True;self.visible=True;self.name='';self.selection=0;self.items=[]
    def Add(self,*a,**k):pass
    def Bind(self,*a,**k):pass
    def SetValue(self,value):self.value=value
    def ChangeValue(self,value):self.value=value
    def SetMaxLength(self,length):self.limit=length
    def GetValue(self):return self.value
    def Enable(self,value):self.enabled=value
    def Show(self,value):self.visible=value
    def Layout(self):pass
    def SetName(self,value):self.name=value
    def GetLabelText(self):return self.label
    def SetLabel(self,value):self.label=value
    def SetSelection(self,value):self.selection=value
    def GetSelection(self):return self.selection
    def Set(self,values):self.items=values
    def Skip(self):pass


class Spin(Widget):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.bounds = kwargs["min"], kwargs["max"]
        self.style = kwargs.get("style",0)
    def GetTextValue(self):return str(self.value)
    def GetValue(self):return int(self.value)


def module(name,**values):
    result=types.ModuleType(name);vars(result).update(values);sys.modules[name]=result;return result


def main():
    locale=sys.argv[1] if len(sys.argv)>1 else None
    if locale:
        from build_translations import translation_entries
        entries=translation_entries()
        translate=gettext.GNUTranslations(io.BytesIO(entries[f'locale/{locale}/LC_MESSAGES/nvda.mo'])).gettext
    else:
        translate=lambda value:value
    builtins._=translate
    module('addonHandler',initTranslation=lambda:None,
           getCodeAddon=lambda:types.SimpleNamespace(manifest={'name':'reloqC','version':'test'}))
    class Configuration(dict):
        spec = {}
    module('config',conf=Configuration(speech={'reloqC':{}},reloqCUpdates={'automatic':True,'lastOffered':''}))
    module('globalPluginHandler',GlobalPlugin=type('GlobalPlugin',(),{}))
    module('gui',__path__=[],messageBox=lambda *a,**k:None)
    class SettingsPanel(Widget):
        def onPanelActivated(self):pass
        def _sendLayoutUpdatedEvent(self):pass
    module('gui.settingsDialogs',SettingsPanel=SettingsPanel,
           NVDASettingsDialog=type('NVDASettingsDialog',(),{'categoryClasses':[]}))
    announcements=[]
    module('ui',message=announcements.append)
    wx=module('wx',TextCtrl=Widget,Dialog=Widget,StaticText=Widget,CheckBox=Widget,SpinCtrl=Spin,Choice=Widget,SP_ARROW_KEYS=4,
              ListBox=Widget,BoxSizer=Widget,Button=Widget,CallAfter=lambda fn,*a:fn(*a))
    for name in ('ALL','LEFT','RIGHT','BOTTOM','EXPAND','HORIZONTAL','EVT_CHECKBOX',
                 'EVT_SPINCTRL','EVT_TEXT','EVT_BUTTON','EVT_WINDOW_DESTROY','EVT_CHOICE','EVT_LISTBOX'):
        setattr(wx,name,1)
    langs=module('synthDrivers.reloqC._reloq_languages',LANGUAGES={},LANGUAGE_DISPLAY_ORDER=[])
    module('synthDrivers',__path__=[]);module('synthDrivers.reloqC',__path__=[],
        PAUSE_MODES=('Never','Only at text end','Always','Custom'),
        CUSTOM_PAUSES=[('key'+str(i),'Pause '+str(i),-1) for i in range(10)],
        EQ_PRESETS=((0,0,0),(4,0,-1),(-1,0,4),(0,-1,-4)))
    module('synthDrivers.reloqC._reloq_dictionary_manager',DictionarySource=object)
    defaults=[400,400,400,400,150,250,150,150,150,400]
    class Synth:
        punctuation=(False,0,"")
        def configure_punctuation(self,*state):self.punctuation=state
        pauseMode='0'
        pauses=defaults.copy()
        def default_pauses(self):return defaults
        live=defaults.copy()
        changes=0
        def custom_pauses(self):return [(str(i),v) for i,v in enumerate(self.live)]
        def configure_pauses(self,values,*,reset=False,preview=False):
            self.live=list(values)
            if preview:self.changes+=1
            else:self.pauses=list(values)
        def discard_pause_preview(self):self.live=self.pauses.copy()
        name='reloqC';communityDictionaries=False;_pitchInHertz=False;_pitchHertz=150
        _rateInWpm=False;_rateWpm=150
        _eqEnabled=False;_eqPreset=0;_eqCustomLow=0;_eqCustomMid=0;_eqCustomHigh=0
        filters=tuple((False,f,0,100) for f in (125,500,1200,3000,6000))
        def dictionary_manager(self):return types.SimpleNamespace(sources=[],repository='community')
        def configure_pitch_hertz(self,enabled,value):self._pitchInHertz=enabled;self._pitchHertz=value
        def configure_rate_wpm(self,enabled,value):self._rateInWpm=enabled;self._rateWpm=value
        def configure_equalizer(self,enabled,preset,low,mid,high):
            self._eqEnabled,self._eqPreset=enabled,preset
            self._eqCustomLow,self._eqCustomMid,self._eqCustomHigh=low,mid,high
        def equalizer_filters(self):return self.filters
        def configure_equalizer_filters(self,filters):self.filters=tuple(tuple(row) for row in filters)
        def configure_dictionaries(self,sources,enabled,callback,repository):callback(None,{})
        def saveSettings(self):
            self.saved=True
            sys.modules['config'].conf['speech'][self.name]['pauseMode']=self.pauseMode
    synth=Synth();module('synthDriverHandler',getSynth=lambda:synth)
    path=Path(__file__).parent/'synth/globalPlugins/reloqCDictionaries/__init__.py'
    spec=importlib.util.spec_from_file_location('reloq_panel_test',path)
    plugin=importlib.util.module_from_spec(spec);spec.loader.exec_module(plugin)
    panel=plugin.EloquenceSettingsPanel();panel.makeSettings(Widget())
    assert not hasattr(panel,'f0_glide_value')
    assert panel.pitch_hz_mode.enabled and not panel.pitch_hz_value.enabled
    assert panel.wpm_mode.enabled and not panel.wpm_value.enabled
    assert panel.pitch_hz_value.name==translate('Base pitch in hertz (1–24000):')
    assert panel.pitch_hz_mode.label==translate('Use base pitch in &hertz')
    assert panel.wpm_mode.label==translate('Use speech rate in &words per minute')
    assert panel.eq_mode.label==translate('Enable &equalizer')
    assert panel.community.label==translate('Use &community pronunciation dictionaries')
    assert panel.add_dictionary.label==translate('&Add file…')
    assert panel.community.enabled and not panel.repository.enabled
    panel.community.SetValue(True);panel.on_community_changed(Widget())
    assert panel.repository.enabled
    panel.community.SetValue(False);panel.on_community_changed(Widget())
    assert not panel.repository.enabled
    assert panel.package_button.label==translate('Check for add-on updates')
    if locale:
        assert panel.pitch_hz_value.name!='Base pitch in hertz (1–24000):',locale
        assert panel.package_button.label!='Check for add-on updates',locale
    assert panel.camel_case.enabled and not panel.camel_case.GetValue()
    assert not panel.camel_dictionary_priority.visible and panel.camel_dictionary_priority.GetValue()
    assert panel.camel_dictionary_priority.label == translate('Give dictionaries priority over camel case')
    if locale:
        assert panel.camel_dictionary_priority.label != 'Give dictionaries priority over camel case', locale
    assert not panel.punctuation_level.enabled and not panel.custom_punctuation.visible
    panel.read_punctuation.SetValue(True);panel.on_punctuation(Widget())
    assert panel.punctuation_level.enabled and synth.punctuation==(True,0,"")
    panel.punctuation_level.SetSelection(4);panel.on_punctuation(Widget())
    assert panel.custom_punctuation.visible and panel.custom_punctuation.name
    panel.custom_punctuation.SetValue("!…");panel.on_punctuation(Widget())
    assert synth.punctuation==(True,4,"!…")
    panel.pitch_hz_mode.SetValue(True);panel.on_pitch_changed(Widget())
    assert panel.pitch_hz_value.enabled and panel.pitch_dirty
    assert synth._pitchInHertz and synth._pitchHertz==150 and not hasattr(synth, 'saved')
    panel.pitch_hz_value.SetValue(151);panel.on_pitch_changed(Widget())
    assert synth._pitchHertz==151 and not hasattr(synth, 'saved')
    panel.camel_case.SetValue(True);panel.on_camel_changed(Widget())
    assert panel.camel_dictionary_priority.visible and panel.camel_dictionary_priority.enabled
    panel.camel_dictionary_priority.SetValue(False);panel.on_camel_priority_changed(Widget())
    panel.camel_case.SetValue(False);panel.on_camel_changed(Widget())
    assert not panel.camel_dictionary_priority.visible and not panel.camel_dictionary_priority.GetValue()
    panel.camel_case.SetValue(True);panel.on_camel_changed(Widget())
    assert panel.camel_dictionary_priority.visible and not panel.camel_dictionary_priority.GetValue()
    panel.onSave()
    assert synth._pitchInHertz and synth._pitchHertz==151 and synth.saved
    assert synth._camelCase and not panel.camel_dirty
    assert not synth._camelDictionaryPriority and not panel.camel_priority_dirty
    assert not panel.pitch_dirty
    assert panel.pause_mode.name and len(panel.pause_fields)==10
    assert all(not field.visible for label,field in panel.pause_fields)
    assert not panel.pause_reset.visible
    panel.pause_mode.SetSelection(3);panel.on_pause_mode_changed(Widget())
    assert synth.pauseMode=='3' and panel.pause_reset.visible
    assert all(isinstance(field,Spin) and field.bounds==(0,5000) and field.style & wx.SP_ARROW_KEYS
               for _,field in panel.pause_fields)
    assert all(field.visible for _,field in panel.pause_fields)
    assert [panel._pause_value(field) for _,field in panel.pause_fields]==synth.pauses
    comma=panel.pause_fields[4][1]
    for invalid in ("","-1","5001","1.5","x",translate("Automatic")):
        comma.SetValue(invalid)
        panel.on_pause_duration(Widget())
        assert synth.live==defaults and synth.changes==0
        try:panel._pause_value(comma)
        except ValueError:pass
        else:raise AssertionError(invalid)
    comma.SetValue('0');panel.on_pause_duration(Widget())
    panel.on_pause_duration(Widget())  # second event for the same change
    assert synth.live[4]==0 and synth.pauses[4]==150 and synth.changes==1
    panel.onPanelActivated()
    assert comma.GetValue()==0
    panel.onSave()
    assert synth.pauses==[400]*4+[0,250,150,150,150,400]
    for _,field in panel.pause_fields:field.SetValue(5000)
    panel.on_reset_pauses(Widget())
    assert panel.pause_reset.label==translate("Reset pause durations to defaults")
    assert announcements[-1]==translate("Pause durations reset. Choose Apply or OK to save.")
    assert synth.pauses[4]==0 and synth.live==defaults and synth.pauseMode=="3"
    assert [field.GetValue() for _,field in panel.pause_fields]==defaults
    panel.pause_mode.SetSelection(0);panel.on_pause_mode_changed(Widget())
    assert not panel.pause_reset.visible
    panel.pause_mode.SetSelection(3);panel.on_pause_mode_changed(Widget())
    panel.onPanelActivated()
    assert comma.GetValue()==150
    panel.onSave()
    assert synth.pauses==synth.live==defaults and synth.pauseMode=="3"
    comma.SetValue(321);panel.onSave()
    panel.on_reset_pauses(Widget())
    panel.pause_mode.SetSelection(1);panel.on_pause_mode_changed(Widget())
    panel.onSave()
    assert synth.pauses==synth.live==defaults and synth.pauseMode=="1"
    panel.pause_mode.SetSelection(3);panel.on_pause_mode_changed(Widget())
    comma.SetValue(111);panel.on_pause_duration(Widget())
    assert synth.live[4]==111 and synth.pauses==defaults
    panel.onSave()
    assert synth.pauses[4]==111
    panel.wpm_mode.SetValue(True);panel.on_wpm_changed(Widget())
    assert panel.wpm_value.enabled and panel.wpm_dirty
    panel.wpm_value.SetValue(50);panel.on_wpm_changed(Widget())
    assert synth._rateInWpm and synth._rateWpm==50
    panel.onSave()
    assert synth._rateInWpm and synth._rateWpm==50 and not panel.wpm_dirty
    # Apply becomes the new baseline; cancelling subsequent live changes
    # restores it instead of the values from when the dialog was opened.
    panel.on_reset_pauses(Widget())
    panel.pitch_hz_value.SetValue(220);panel.on_pitch_changed(Widget())
    panel.wpm_mode.SetValue(False);panel.on_wpm_changed(Widget())
    assert synth._pitchHertz==220 and not synth._rateInWpm
    panel.pause_mode.SetSelection(1);panel.on_pause_mode_changed(Widget())
    panel.onDiscard()
    assert synth.pauseMode=='3' and synth.pauses[4]==synth.live[4]==111
    assert (synth._pitchInHertz,synth._pitchHertz)==(True,151)
    assert (synth._rateInWpm,synth._rateWpm)==(True,50)
    assert not panel.pitch_dirty and not panel.wpm_dirty
    panel=plugin.EloquenceSettingsPanel();panel.makeSettings(Widget())
    panel.pause_fields[4][1].SetValue(987);panel.on_pause_duration(Widget())
    assert synth.live[4]==987 and synth.pauses[4]==111
    panel.pitch_hz_mode.SetValue(False);panel.on_pitch_changed(Widget())
    panel.wpm_value.SetValue(90);panel.on_wpm_changed(Widget())
    assert not synth._pitchInHertz and synth._rateWpm==90
    panel.pause_mode.SetSelection(1);panel.on_pause_mode_changed(Widget())
    panel.onDiscard()
    assert synth.pauseMode=='3' and synth.live[4]==111
    assert (synth._pitchInHertz,synth._pitchHertz)==(True,151)
    assert (synth._rateInWpm,synth._rateWpm)==(True,50)
    panel=plugin.EloquenceSettingsPanel();panel.makeSettings(Widget())
    assert not panel.eq_mode.GetValue() and not panel.eq_preset.enabled
    panel.eq_mode.SetValue(True);panel.on_equalizer_mode(Widget())
    panel.eq_preset.SetSelection(1);panel.on_equalizer_preset(Widget())
    assert synth._eqEnabled and synth._eqPreset==1
    assert tuple(b.GetValue() for b in panel.eq_bands)==(4,0,-1)
    panel.eq_bands[1].SetValue(3);panel.on_equalizer_band(Widget())
    assert (synth._eqPreset,synth._eqCustomLow,synth._eqCustomMid,synth._eqCustomHigh)==(4,4,3,-1)
    panel.onSave()
    changed_filters=list(synth.equalizer_filters());changed_filters[0]=(True,900,4,50)
    synth.configure_equalizer_filters(changed_filters);panel.eq_dirty=True
    panel.eq_preset.SetSelection(2);panel.on_equalizer_preset(Widget())
    assert synth._eqPreset==2 and (synth._eqCustomLow,synth._eqCustomMid,synth._eqCustomHigh)==(4,3,-1)
    panel.eq_preset.SetSelection(4);panel.on_equalizer_preset(Widget())
    assert tuple(b.GetValue() for b in panel.eq_bands)==(4,3,-1)
    panel.eq_mode.SetValue(False);panel.on_equalizer_mode(Widget())
    panel.onDiscard()
    assert (synth._eqEnabled,synth._eqPreset,synth._eqCustomLow,synth._eqCustomMid,synth._eqCustomHigh)==(True,4,4,3,-1)
    assert synth.equalizer_filters()[0]==(False,125,0,100)
    panel=plugin.EloquenceSettingsPanel();panel.makeSettings(Widget())
    # Incomplete typed input must not preview an invalid native value.
    panel.wpm_value.SetValue(0);panel.on_wpm_changed(Widget())
    assert synth._rateWpm==50 and not panel.wpm_dirty
    synth._rateInWpm=False
    panel.onPanelActivated()
    assert not panel.wpm_mode.GetValue() and not panel.wpm_value.enabled
    synth._pitchInHertz=False
    panel.onPanelActivated()
    assert not panel.pitch_hz_mode.GetValue() and not panel.pitch_hz_value.enabled
    synth._camelCase=False;panel.onPanelActivated()
    assert not panel.camel_case.GetValue()
    assert not panel.camel_dictionary_priority.visible and not panel.camel_dictionary_priority.GetValue()
    print(f'NVDA settings panel ({locale or "en"}): translations, live Hertz/WPM/EQ preview, apply, cancel and refresh passed')


if __name__=='__main__':main()
