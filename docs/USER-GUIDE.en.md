# ReLoq C – user guide

## Version 2.7.0

Choose “Custom” under “Shorten pauses” to adjust ten pause durations. They start with the “Never” values and follow the speech rate. In NVDA and Linda, find this setting in the “ReLoq C” category. Edits and resets take effect on the next utterance.

Turn off “Read emoji” to skip emoji. When you move the cursor, ReLoq honors the delay before NVDA describes a character. Punctuation, digits and spaces no longer trigger an extra “space” announcement.

In US English, ReLoq reads parenthesized area codes digit by digit even at the start of a line. This version fixes a problem that could silence speech on Android and adjusts pitch changes for screen reader feedback on Android, iOS and iPadOS.

## Version 2.6.2

Number reading offers Value, Digits and Automatic. Digits starts at a configurable length of 1 to 20 digits, with 5 as the default. For example, 2026 remains a value and 12345 becomes one two three four five. Automatic recognizes labels such as “order number” and “phone number”. Monetary amounts, decimals, times and dates keep their usual reading. Android retains your existing selection. Other platforms default to Value. Only digits that reach the synthesizer can be processed.

## Version 2.6.1

In NVDA and Linda use the synthesizer settings, in SAPI5 the voice settings and in the Apple app Output and reading. Summarize repeated symbols and Summarize repeated emoji are independent and off by default. NVDA and Linda process symbols first. ReLoq counts only the original characters that reach the driver. In Speech Dispatcher use SmartSymbols 1 and SmartEmoji 1 in reloq.conf. Only characters that reach the synthesizer can be counted.

For VoiceOver, open the ReLoq app once after upgrading. The system voice reads the shared settings for each request, including changes to head size, breathiness, pauses and synthesis rate. The app and extension must be signed with access to the same App Group.

## Version 2.6.0

Select Catalan (Central) to use any of the eight voices in Central Catalan. The language code is ca-ES and the dictionary prefix is CAT.

## Version 2.5.0

In American and British English, closing single quotation marks after a word ending in s no longer add an extra syllable. Both “Charles’ car” and “Charles’s car” keep the possessive pronunciation. Latin American Spanish again reads V and W as “uve” and “doble uve”.

ReLoq C is also available as a system voice on iPhone, iPad and Mac. In the Apple app, open Pronunciation dictionaries to choose and update shared dictionaries or import your own ECI files. The app and speech extension need access to the same App Group.

## Version 2.4.1

Abbreviations are handled more according to their context. For example, “TX” is spelled in “TX card”, while state names are still expanded in addresses such as “Boston, MA”. “approx. 4” is expanded when the abbreviation dictionary is enabled. Quotation marks no longer prevent these rules from working. The German “Orchester” uses the same unstressed final er sound as “Fenster”.

When an add-on update is found, NVDA and Linda show a dialog with release notes. The download and install button has initial focus; the notes can be read in a separate text field.

SAPI5 and Android also show release notes with their update offers. On Android, select an update notification to open the offer and download the APK in the browser.

## Version 2.4.0

Dictionary loading is faster. Cardinal numbers can be spoken up to 19 digits in all supported languages when recognized as numbers. The German number-onset rule also applies in compounds such as “x64-Zweig”. ARM64 Linux and Linda packages are available alongside x64.

On Android, output gain can be set in steps up to +12 dB with a dynamic limiter. The digit-reading threshold is adjustable from 1 to 20 digits and defaults to 5. Repeated symbols and emoji can be counted separately. Settings can be exported and restored; personal dictionary files are not included.

## Version 2.3.2

English noun stress is corrected in phrases such as “unsaved project”. The German vowel onset in “eins von zwei” is corrected while the s-to-f transition in words such as “Kombinationsfeld” is retained.

## Version 2.3.1

With **Only at text end**, sentence pauses are retained while continuous reading has more text, as are pauses before a language change within the same utterance. The Linux Speech Dispatcher module supports dictionary updates and reloads them on the next utterance.

## Version 2.3.0

The shared **Pitch decline (%)** slider sets the maximum phrase-wide fall: 100 keeps the original decline, 4 matches the former German setting, and 0 stops the phrase-wide decline. Chinese and Japanese keep their original contours at every setting; the stored value still applies to other languages. English k after s and English syllable boundaries return to their 2.1.3 behavior.

## Version 2.2.1

The original pitch decline is restored by default. **Reduce pitch decline** enables the more even contour from 2.2.0. The American English “oi” vowel is no longer unintentionally attenuated.

## Version 2.2.0

Connected speech has a more consistent pitch in supported Western languages, and low head-size settings transition more smoothly, including at 8 kHz. English s and z before r and k after s are clearer. American English aw before r or y has a more even level while rhotic or retains its previous sound. Explicit English phonetic syllables are respected. In NVDA, unwanted padding from Earcons and Speech Rules is no longer announced as a space. After successful ReLoq add-on updates, NVDA and Linda offer to restart.

## Version 2.1.3

German compound boundaries are corrected in words such as “Schieberegler” and “Leserichtung”. “Wächst” and related “Gewächs” forms use /ks/; adjacent “ihr wachst” and “du wachst” are distinguished by their subject, including within quotation marks or parentheses. “Wachst ihr?” retains /ks/ when the question mark is spoken. In the Greek voice, English sentences use improved stress from the US analyzer, and symbol names, including those in malformed phonetic input, use the ordinary Greek text pronunciation. The Latin question mark `?` and Greek question mark `;` have distinguishable character names. The Greek question mark now produces question intonation.

## Version 2.1.2

The sound of “sh” before “r” after “t” is improved in American and British English. In American English, the schwa transition in phrases such as “Iowa awaits” has a more natural timbre.

## Version 2.1.1

Explicit pitch changes can glide over a configurable time using the `vfg` ECI tag. CamelCase stress is improved in English, and the priority of whole-word dictionaries can be selected when CamelCase splitting is enabled. German Main dictionary entries are recognized inside typographic quotation marks.

## Version 2.1.0

Mandarin retains its speech contour when pauses are shortened. Uppercase words in letter-and-number combinations such as `RICHEDIT50W` keep their usual reading.

## Version 2.0.0

Aragonese is now available. Uppercase words before numbers, currency amounts with uppercase B, and digits after voice changes are handled more reliably. The interface and Eloquence category are available in additional languages.

## Version 1.4.1

CamelCase words and plural acronyms are handled more reliably, while pronunciation dictionaries retain precedence. For automatic dictionary updates NVDA announces the result without opening a dialog. Manually requested updates still show a dialog.

## Version 1.4.0

In Brazilian Portuguese, 12 and 19 use their usual vowels within larger numbers as well. ECI inflection commands use the same intonation as the corresponding setting.

The ReLoq C NVDA settings category can optionally split unfamiliar English words, irrespective of capitalization. It is off by default and applies to American and British English. Fully capitalized words keep Eloquence's own spelling when the engine spells them; others can still be segmented. Known words and dictionary entries are preserved where possible; unfamiliar names and foreign words can still be misidentified.

The separate **Split camel-case words (all languages)** option inserts word boundaries at internal capitals, for example `myWord` and `HTTPServer`. It is initially off. When enabled, **Give dictionaries priority over camel case** appears immediately below it and is checked by default. Clear it to split recognized camel-case words before applying whole-word entries; native Eloquence dictionaries can still pronounce their individual parts. NVDA's own built-in speech dictionary may split camel case independently of this setting.

Manage NVDA speech dictionaries and Eloquence pronunciation dictionaries together under “Own dictionaries”. Choose “Add file”, confirm or change the suggested format, and select the language. For an NVDA file, choose one or all voices; for an Eloquence file, choose its dictionary volume. NVDA regular expressions, case sensitivity and comments are retained. An imported NVDA copy can be edited or removed without changing the original file. NVDA imports and edits take effect immediately; Eloquence files are saved with OK or Apply. NVDA dictionaries previously selected as Eloquence files are migrated on startup.

## Version 1.2.2

The base pitch can optionally be set exactly in hertz. German final A is now also used before commas, colons and other pauses. For new NVDA installations the default pitch of 65 corresponds to the default Reed voice.

## Version 1.2.1

Mellow mode has been refined with a broader reduction in voiced presence, no added richness and less breathiness during voicing.

## Version 1.2.0

Greek pronunciation and sentence melody have been refined. The first utterance waits for the selected dictionaries, speech volume and SAPI responsiveness have been improved, and a full stop after a single letter can end an English sentence. Mellow mode and original question intonation are available as optional settings.

## Version 1.1.3

A crash on certain long texts has been fixed. HTTPS addresses use the HTTP reader. English pronunciation in the Greek voice has been refined.

## Version 1.1.2

A separated dash before a number becomes a pause. Chinese and English switch more smoothly while Chinese inflection remains available, and German number-word corrections also apply in thousands.

## Version 1.1.1

The speech engine handles dashes in running text in tested European languages even without surrounding spaces. In German character reading, underscore uses noun stress.

## Version 1.1.0

The German E-I glide defaults to opening 85, backness 45 and softness 45. German sentence and sound planning improve hyphenated words, number words and question contours. English analysis retains the whole stem in “recosp” and the final vowel in “tzsche”.

## English clock readings with seconds

English clock times such as `13:28:25` keep the ordinary hours/minutes reading and append “and twenty five seconds”. One second uses the singular; fractional seconds remain in the normal number reader. This applies to US and British English in the native core, including NVDA and other ECI clients. Source indices remain attached to their original text positions.

The NVDA add-on from [ReLoq C](https://github.com/hozosch/Reloq-C) develops the familiar Eloquence sound with pronunciation corrections, Unicode support and additional voice controls. NVDA is the first integration and current speech testing platform. The same engine is also available for Android on ARM64 and x86-64, and for Windows SAPI5.

## Install and select

You need NVDA 2026.1 or later in a 64-bit process. The package contains a Windows x64 DLL.

1. Download a `.nvda-addon` file from [Releases](https://github.com/hozosch/Reloq-C/releases) when a package is available there.
2. Open it with NVDA, confirm installation and restart NVDA.
3. Press **NVDA+Control+S**, choose **ReLoq C** and confirm.
4. Choose a language and voice in NVDA's **Speech** settings.

On first use, ReLoq C selects NVDA's language when supported. A saved
language selection takes precedence.

The repository source ZIP is not an installable add-on. See the [NVDA user guide](https://download.nvaccess.org/documentation/en/userGuide.html) for general NVDA instructions.

## Languages and voices

There are 16 language choices. Both Chinese writing systems share one choice. Aragonese uses its own pronunciation, number and character-name rules.

| Language | Dictionary prefix |
| --- | --- |
| Mandarin Chinese | CHS |
| German | DEU |
| British English | ENG |
| American English | ENU |
| Latin American Spanish | ESM |
| Castilian Spanish | ESP |
| Finnish | FIN |
| French | FRA |
| Canadian French | FRC |
| Italian | ITA |
| Japanese | JPN |
| Korean | KOR |
| Brazilian Portuguese | PTB |
| Greek | ELL |
| Aragonese | ARA |
| Catalan (Central) | CAT |

The voice presets are **Reed, Shelly, Bobby, Rocko, Glen, Sandy, Grandma and Grandpa**. Language selects pronunciation; voice selects a sound profile. NVDA can automatically switch between supported languages in appropriately marked text when its automatic language switching option is enabled.

## Voice settings

These controls are in NVDA's Speech settings:

- **Rate and rate boost:** reading speed and its extended range.
- **Pitch, inflection and volume:** base pitch, sentence melody range and output level.
- **Head size:** resonance and voice character.
- **Roughness and breathiness:** additional voice-source characteristics.
- **Sample rate:** 8, 11.025, 16, 22.05, 32, 44.1 or 48 kHz; the default is 11.025 kHz. Higher rates extend the frequency range and use more CPU. If speech stutters, compare with 11.025 or 22.05 kHz to help identify the cause.

**Shorten pauses** offers **Never**, **Only at text end**, **Always** and **Custom**. The speech engine still decides where to pause. For example, the decimal point in 3.14 adds no pause. NVDA's delay before a character description and explicit ECI pauses retain their requested duration.

In the NVDA or Linda settings, open **ReLoq C** and set **Shorten pauses** to **Custom**. Press Tab to reach the ten spin boxes. Type a value or use the Up and Down arrows to change it by one millisecond at a time. After the last field, **Reset pause durations to defaults** restores all ten values for the selected language. Edits and resets take effect on the next utterance. The mode stays set to **Custom**. Choose **Apply** or **OK** to save. **Cancel** discards unsaved changes.

The fields initially show the **Never** base durations for the selected language. For English, the period, colon, exclamation mark, question mark and other pauses start at 400 ms, the semicolon at 250 ms, and the comma, opening and closing parentheses and dash at 150 ms. **Other pauses** includes the end of text without punctuation. Unchanged fields keep the original timing for each sentence. Entering the base value again restores this behavior.

Valid values are whole numbers from 0 to 5000 milliseconds. Values refer to the default Eloquence speed of **ECI 50**. Pauses shorten as speech speeds up and lengthen as it slows down. For example, 200 in the **Comma** field gives 200 ms at ECI 50 and 82 ms at NVDA rate 50 with rate boost off (ECI 95). The duration includes silence at the edges of the pause. Setting it to 0 preserves the release of the final sound. Changing the pause mode keeps your entries.

**Read punctuation** is off by default. Turn it on in **ReLoq C** settings and press Tab. The **Punctuation level** starts at **None**. **Some** names common signs like @, #, %, + and currency signs. **Most** adds marks such as parentheses and dashes. **All** includes sentence punctuation such as periods and commas.

For **Custom**, type up to 128 characters directly in **Characters to read**. Enter **.!?** for the period, exclamation point and question mark. A comma in the field also selects the comma.

ReLoq uses the character names for the active language. In “Hello. Next.” it says the name of the period, waits for the configured sentence pause and then reads “Next.” Character navigation and spelling still read individual marks. The option applies to characters the screen reader passes to ReLoq. Symbols already expanded into words remain words.

**Read emoji** is enabled by default. Turn it off to skip emoji, including repeated ones. If the screen reader has already replaced an emoji with words, ReLoq reads those words as ordinary text.

When Android, iOS or iPadOS controls pitch, Reed uses ECI 65 for ordinary speech. A strong reduction to 80% maps to ECI 58. A 95% link request maps to ECI 59 on Android and ECI 60 on iOS and iPadOS. A raised pitch of 120%, such as TalkBack's deletion feedback, maps to ECI 78. The screen reader chooses which pitch changes to request.

**Use original question intonation** uses the language core's question contour for German and American English. It is off by default, preserving the rising question contour.

**Volume boost** follows Volume in the NVDA speech settings. Choose Off, +3, +6, +9, +12 or +16 dB. The default is Off. With boost on, a peak limiter keeps loud sounds in range, so quiet passages can receive more gain than loud ones.

**Pitch decline (%)** limits the phrase-wide baseline fall for supported languages together. Chinese and Japanese retain their original contours at every value; the saved value applies again when switching to another language. The default 100 retains the original decline. 4 limits the fall to four percent, matching the former optional German setting; 0 prevents the phrase-wide decline. Accents and the languages’ own tonal contours are retained. The limit only takes effect when the original decline is greater than the chosen value. The slider is also available in the NVDA and Linda settings ring. For Speech Dispatcher, set `PitchDeclination 4` in `reloq.conf`.

**Mellow mode** softens voiced presence around 3–4 kHz at sample rates of 16 kHz and above and omits the added richness from 22 kHz. It also reduces breathiness during voicing and is off by default.

Under **NVDA settings → ReLoq C → Exact base pitch**, enable **Use base pitch in hertz**, enter a whole number, and choose **OK** or **Apply**. NVDA's regular pitch slider retains the 0–100 ECI scale. Changing that slider switches back to the ECI scale with an announcement; the Hertz value is retained for later. Voice and language changes preserve an active Hertz baseline. Inflection 0 is useful for checking the pitch; tonal languages can retain their linguistic contours.

Under **NVDA settings → ReLoq C → Exact speech rate**, the rate can instead be entered as a whole number from 1 to 6000 words per minute. The normal NVDA rate remains a separate saved value. Changing the normal rate slider or rate boost switches back to that scale with an announcement; the WPM value is retained. The actual number of words per minute depends on the language, text and pauses.

Hertz and WPM changes take effect immediately while the dialog is open. **Apply** or **OK** saves the current values; **Cancel** restores the last applied values.

Under **NVDA settings → ReLoq C → Equalizer**, bass, midrange and treble can each be adjusted from -12 to +12 dB. The Balanced, Warm, Bright and Smooth presets are starting points. Changing a band selects the custom setting, which is retained when switching presets. Changes are audible immediately and follow Apply, OK and Cancel. The equalizer is off by default; turning it off leaves the audio unchanged. Balanced sets the three simple bands to zero while leaving any advanced filters active. Advanced filters lets you enable and adjust five independent filters by frequency (1–24000 Hz), gain (-12 to +12 dB), and bandwidth (10–400 percent of an octave). 100 percent is one octave. Frequencies at or above half the sample rate remain saved but are inactive at that rate. The output is limited only when processing would otherwise exceed the PCM range.

**Process ECI tags** is off by default. When enabled, supported backtick commands in text can control pronunciation, spelling, emphasis, voice parameters, voices and languages. This option is not needed for ordinary reading. Pronunciation dictionaries can contain pronunciation annotations independently of this setting.

`` `vwpm150 `` sets the following speech to 150 using the native WPM timing rule. Whole numbers from 1 to 6000 are accepted; `` `vs50 `` returns to the usual ECI speed scale. At 1 to 4 WPM the control frames are slowed during synthesis to avoid overflow in the language rules; pitch is retained. Audible words per minute depend on the language, text and pauses; very high values may hit timing limits. These commands do not change saved sliders.

`` `vbhz150 `` sets the base pitch of the following text to 150 hertz; integer values from 1 to 24,000 hertz are supported. `` `vb65 `` returns to the usual ECI pitch scale. For measurements, `` `vf0 `` can turn off inflection; linguistic tones in tonal languages may remain. The sample rate must exceed twice the desired frequency, and the voice filters can attenuate very high values. An insufficient sample rate can distort the result or cause synthesis to fail. These tags do not change the saved settings.

`` `vfg40 `` sets the F0 transition time to 40 milliseconds. Whole numbers from 0 to 500 are supported; `` `vfg0 `` turns smoothing off. The value remains active for later speech and language changes until another `` `vfg `` command replaces it; it resets to 0 on restart. Smoothing applies to explicit pitch changes, such as `` `vbhz `` or NVDA pitch marks. Normal speech inflection remains in place. Smoothing is not yet reliable for Chinese text mixed with Latin words or for NVDA pitch marks within Japanese text. A pitch tag can also introduce an extra pause in some short Japanese kana sequences.

**Adjusting intonation with ECI commands**

`` `vfrange50 `` halves pitch excursions around the current voice pitch. `` `vfrange150 `` makes them 50 percent wider. The range is 0 to 200 percent. At 0 the voice follows the baseline alone. At 100 it uses its normal intonation. Explicit pitch changes still work.

`` `vfmin90 `` sets a floor of 90 Hz and `` `vfmax160 `` sets a ceiling of 160 Hz. Set either limit independently to 1 through 24000 Hz or use 0 to disable it. Limits also apply to explicit pitch changes. If the ceiling falls below the floor, the ceiling takes priority.

With ECI commands enabled, these settings persist across utterances and language changes until restart. Use `` `vfmin0 `vfmax0 `vfrange100 `` to reset all three. For Chinese, Japanese and Korean, place commands before the text. A change within a sentence may arrive late.

Use `` `vfc4 `` to give an English sentence a German pitch contour. With an English voice, try `` `vfc4 Would you like to read this book? ``. Use `` `vfc0 `` to restore the current language's own melody. A change starts at the next word and stays active until you change it or restart the engine.

The numbers follow the ECI language codes. Choose 1 for US English, 1.1 for British English, 2 for Castilian Spanish, 2.1 for Latin American Spanish, 3 for French, 3.1 for Canadian French, 4 for German, 5 for Italian, 6 and 6.1 for English passages in the Mandarin voices for China and Taiwan, 7 for Brazilian Portuguese or 9 for Finnish. Use a period before the dialect number, as in `` `vfc3.1 ``.

Try `` `vfc6 The time is five. `` with an English voice to hear how the Mandarin voice pitches English words. You can also apply this melody to German sentences. The reading language stays the same, so an English voice still says “five” for `` `vfc6 5 ``.

Both `` `vfc6 `` and `` `vfc6.1 `` preserve the full Mandarin melody even with pitch decline set to 0%. When you switch back to the original contour with `` `vfc0 ``, the saved setting applies again.

The engine plans a pitch curve using the syllables and stresses of the text. Pronunciation, word boundaries, pauses and reading positions stay intact. Pitch limits and range still apply. Chinese, Japanese and Korean retain their own melody. If the syllables cannot be aligned, the engine keeps the original curve for that phrase.

**Use abbreviation dictionary** controls native abbreviation expansion and starts enabled. Main and Root pronunciation dictionaries remain active independently. **Phrase prediction** is off by default. When enabled, it can insert a pause where there is no punctuation. For example, in “I think I'm confused why the program isn't handling this properly”, you may hear a pause between “confused” and “why”. Turn it off if you find these extra pauses distracting. The voice will still pause at punctuation. Both settings also appear on Android and apply to the next synthesis request. Equal speed values retain each language’s own duration model; they do not promise equal words or syllables per minute.

German uses the built-in C dictionary, as do the other languages. The supplemental German lexicon from earlier versions is no longer required. Optional pronunciation dictionaries remain available.

Emoji names are read in the selected language during ordinary reading and character navigation, including skin tones, flags, keycaps and joined emoji. This works in the shared engine, including Android. Ordinary digits and punctuation retain their existing treatment; text presentation selectors are respected. NVDA may also apply its own symbol pronunciation settings before sending text to the engine.

You can enable counts for repeated symbols and emoji separately on all platforms. Three exclamation marks on their own are read as “three exclamation mark”. In “Hello,, world!!!” the voice keeps its usual pauses and intonation. In running text, the engine counts repetitions only where it reads the symbol by name. Explicit spelling keeps every character.

Android requests containing only line breaks are silent, including during navigation. A punctuation mark sent as a separate request still has its name spoken. When automatic language selection splits a longer request, ReLoq keeps the surrounding text in mind when handling its parts.

## Pronunciation dictionaries

Select ReLoq C first, then open **NVDA Settings → ReLoq C**.

**Use community pronunciation dictionaries** adds German and American English entries from [eigencrow/IBMTTSDictionaries](https://github.com/eigencrow/IBMTTSDictionaries). It is off by default. When you enable the dictionaries or change the source, **Apply** or **OK** checks the selected source for updates in the background. Use **Update dictionaries now** to check again later. These checks require internet access.

Under **Dictionary source**, you can also select **Alternative IBM TTS Dictionaries**. This source currently provides US English and Castilian Spanish, but no German dictionary. It is downloaded in the background the first time it is needed; own files take priority. The source can only be selected while community dictionaries are turned on.

A manual update shows a dialog with the number of new distinct entries and new dictionary files. When an update happens automatically, NVDA announces the same result without opening a dialog. Changes and removals do not count as additions. The first download reports both totals; if the previous version cannot be compared, the result says so. Online updates currently retrieve a fixed set of supported filenames; other new files are not downloaded automatically.

Use **Add file** to select an NVDA or Eloquence dictionary and its language. An NVDA file is imported as a separate copy, which you can edit from the list; the original remains unchanged. An Eloquence dictionary stays at its original location. With multiple Eloquence files, later files take priority; **OK** or **Apply** saves their selection.

**Open dictionary folder** opens the existing `synthDrivers/reloqC/communityDictionaries` folder inside the add-on. This is where the bundled files live and editor changes are detected. With community dictionaries enabled, you can add files using a prefix from the language table and one of these suffixes:

- `main.dic` for Main words, such as `DEUmain.dic` or `ENUmain.dic`.
- `Root.dic` for word roots, such as `DEURoot.dic`.
- `abbr.dic` for abbreviations, such as `DEUabbr.dic`.

Files use the native Dic format: Windows-1252 encoding, one entry per line and a tab between the lookup word and replacement. Main keys are case-sensitive, and ordinary text replacements subsequently undergo normal text analysis. Root and pronunciation entries are handled at their respective dictionary stages.

Edits to selected Eloquence files and files in the dictionary folder are detected in the background, including newly created files and editor-style file replacements. Invalid data leaves the last valid set active. Community updates refresh the files in this add-on folder. Selected own files and locally edited or removed dictionary files are preserved. A locally edited volume takes priority over the downloaded volume.

The first utterance waits until the selected dictionaries have loaded completely. If no valid set is available at startup, an error dialog appears. Check the dictionary settings or temporarily choose another synthesizer.

Under **Add-on updates**, choose **Check for add-on updates** to check published GitHub Releases. If a newer package is available, a dialog shows the available release notes and focuses **Download and install update**. Choose it to verify the download and open NVDA’s normal installation and confirmation flow, or cancel to postpone the update. By default, checks also run automatically after NVDA starts and periodically thereafter; the same dialog appears for an automatic offer. You can turn automatic checks off here. If no package has been published, the panel says so. **Update dictionaries now** remains independent of package updates.

## Reporting problems

NVDA can process symbols before sending text to the synthesizer; its symbol settings therefore also affect which characters reach ReLoq. See the [technical work status](https://github.com/hozosch/Reloq-C/blob/main/docs/CURRENT-WORK.md) for details.

When [reporting an issue](https://github.com/hozosch/Reloq-C/issues), include a short example, language, voice, version, sample rate and whether dictionaries are enabled. Explain whether speech stops, pronunciation is wrong or NVDA itself exits.

## SAPI5 x64 and x86

Run the single SAPI5 `setup.exe`. Its Inno Setup language chooser offers the supported interface languages. It installs x64 and x86 voices together on compatible Windows, and x86 on 32-bit Windows.
After restarting existing SAPI applications, choose a **ReLoq C** language voice.
There is one registered voice per language. Open `ReLoqSettings.exe` or the
voice's SAPI properties to select a profile and additional language parameters.
Changes are saved immediately for the next utterance. The dialog follows the
supported Windows display language; the installer also offers an explicit language chooser. Its checkbox shares
all parameters across languages; turning it off restores separate language
settings. The Equalizer dialog provides bass, midrange, treble and five independently configurable filters, stored with the selected language or shared settings. The synthesis sample rate is common to every language. SAPI or the
application converts this signal to its own output format; requesting a higher
output rate does not change Eloquence's synthesis rate or bandwidth. By default
the SAPI application controls speed, pitch and volume. The Application overrides dialog
can instead set ReLoq's speed, pitch and volume independently. Without an override
or speed boost, SAPI rate 0 maps to native ECI 60, with ten native units per SAPI step.
All profile volumes default to 100.

With NVDA's SAPI5 driver, pitch 50 uses the saved base pitch. Reed defaults
to ECI 65 and Bobby to ECI 93. In ECI mode the slider runs from ECI 0 to the
base pitch and then to ECI 100. NVDA sends 51 distinct values. To select an
exact intermediate value, set the base pitch in ReLoq's voice settings and
leave the NVDA slider at 50. In Hz mode, 24 SAPI steps equal one octave.

Updates use the same installer. Windows Installed apps or the Start menu uninstall shortcut removes both architectures, retaining user dictionary files and settings. Basic x64 use is confirmed; further device and screen-reader UI testing remains necessary.
See [the SAPI guide](../sapi/README.txt) for controls, installation and limitations.
