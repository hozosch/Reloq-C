"""Exercise the real updater controls and per-user persistence on Windows."""
import argparse
import ctypes
from ctypes import wintypes
import subprocess
import time
import winreg
from pathlib import Path

parser=argparse.ArgumentParser();parser.add_argument('--directory',type=Path,required=True);args=parser.parse_args()
exe=args.directory.resolve()/'ReLoqUpdate.exe';assert exe.is_file(),exe
key_path=r'Software\ReLoq C\SAPI5'
with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key_path) as key:
    try:old,old_type=winreg.QueryValueEx(key,'AutomaticUpdates')
    except FileNotFoundError:old=None;old_type=None
    winreg.SetValueEx(key,'AutomaticUpdates',0,winreg.REG_DWORD,1)

user32=ctypes.WinDLL('user32',use_last_error=True)
user32.GetDlgItem.argtypes=[wintypes.HWND,ctypes.c_int];user32.GetDlgItem.restype=wintypes.HWND
user32.IsWindowVisible.argtypes=[wintypes.HWND];user32.IsWindowVisible.restype=wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
user32.SendMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
user32.SendMessageW.restype=wintypes.LPARAM
user32.PostMessageW.argtypes=user32.SendMessageW.argtypes;user32.PostMessageW.restype=wintypes.BOOL
callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
proc=subprocess.Popen([str(exe)])
try:
    end=time.monotonic()+15;window=None
    while time.monotonic()<end and not window:
        found=[]
        @callback
        def visit(handle,unused):
            pid=wintypes.DWORD();user32.GetWindowThreadProcessId(handle,ctypes.byref(pid))
            # The dialog creates its controls one at a time in WM_INITDIALOG.
            # Wait until it is visible before inspecting the complete UI.
            if pid.value==proc.pid and user32.IsWindowVisible(handle) and user32.GetDlgItem(handle,300):found.append(handle)
            return True
        user32.EnumWindows(visit,0)
        if found:window=found[0]
        elif proc.poll() is not None:raise AssertionError('Updater settings exited early')
        else:time.sleep(.05)
    assert window,'Updater settings did not open'
    checkbox=user32.GetDlgItem(window,300);check_button=user32.GetDlgItem(window,301)
    close_button=user32.GetDlgItem(window,1)
    assert checkbox and check_button and close_button
    assert user32.SendMessageW(checkbox,0x00F0,0,0)==1
    user32.SendMessageW(checkbox,0x00F5,0,0)
    assert user32.SendMessageW(checkbox,0x00F0,0,0)==0
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key_path) as key:
        assert winreg.QueryValueEx(key,'AutomaticUpdates')[0]==0
    user32.PostMessageW(window,0x0010,0,0)
    assert proc.wait(timeout=10)==0
    print('SAPI updater: native settings dialog, checkbox and per-user persistence passed')
finally:
    if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key_path) as key:
        if old is None:
            try:winreg.DeleteValue(key,'AutomaticUpdates')
            except FileNotFoundError:pass
        else:winreg.SetValueEx(key,'AutomaticUpdates',0,old_type,old)

# Exercise the same native offer used by manual and automatic checks without
# making a network request or launching an installer.
test_exe=args.directory.resolve()/'Test-Update.exe';assert test_exe.is_file()
class GuiThreadInfo(ctypes.Structure):
    _fields_=[('cbSize',wintypes.DWORD),('flags',wintypes.DWORD),('hwndActive',wintypes.HWND),
              ('hwndFocus',wintypes.HWND),('hwndCapture',wintypes.HWND),('hwndMenuOwner',wintypes.HWND),
              ('hwndMoveSize',wintypes.HWND),('hwndCaret',wintypes.HWND),('rcCaret',wintypes.RECT)]
user32.GetGUIThreadInfo.argtypes=[wintypes.DWORD,ctypes.POINTER(GuiThreadInfo)]
user32.GetGUIThreadInfo.restype=wintypes.BOOL
user32.GetWindowTextLengthW.argtypes=[wintypes.HWND];user32.GetWindowTextLengthW.restype=ctypes.c_int
user32.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
user32.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int];user32.GetWindowLongW.restype=ctypes.c_long
def text_of(handle):
    # GetWindowText does not retrieve another process's edit-control text.
    length=user32.SendMessageW(handle,0x000E,0,0)  # WM_GETTEXTLENGTH
    buffer=ctypes.create_unicode_buffer(length+1)
    user32.SendMessageW(handle,0x000D,len(buffer),ctypes.addressof(buffer))  # WM_GETTEXT
    return buffer.value

for accept in (False,True):
    proc=subprocess.Popen([str(test_exe),'--test-offer'])
    try:
        end=time.monotonic()+15;window=None
        while time.monotonic()<end and not window:
            found=[]
            @callback
            def visit_offer(handle,unused):
                pid=wintypes.DWORD();user32.GetWindowThreadProcessId(handle,ctypes.byref(pid))
                if pid.value==proc.pid and user32.IsWindowVisible(handle) and user32.GetDlgItem(handle,400):found.append(handle)
                return True
            user32.EnumWindows(visit_offer,0)
            if found:window=found[0]
            elif proc.poll() is not None:raise AssertionError('Update offer exited early')
            else:time.sleep(.05)
        assert window,'Update offer did not open'
        notes=user32.GetDlgItem(window,400);label=user32.GetDlgItem(window,401)
        install=user32.GetDlgItem(window,1);cancel=user32.GetDlgItem(window,2)
        assert notes and label and install and cancel
        assert text_of(label) and text_of(install) and '99.0.0' in text_of(window)
        assert 'First change.' in text_of(notes) and 'Second change.' in text_of(notes)
        assert user32.GetWindowLongW(notes,-16)&0x800, 'Release notes must be read-only'
        pid=wintypes.DWORD();thread=user32.GetWindowThreadProcessId(window,ctypes.byref(pid))
        info=GuiThreadInfo();info.cbSize=ctypes.sizeof(info)
        assert user32.GetGUIThreadInfo(thread,ctypes.byref(info)) and info.hwndFocus==install, 'Install button did not receive focus'
        user32.PostMessageW(window,0x0111,1 if accept else 2,0)
        assert proc.wait(timeout=10)==(0 if accept else 7)
    finally:
        if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
print('SAPI update offer: notes, button focus, accept and postpone passed')
