# ReLoq C

ReLoq C is a speech synthesis project that preserves the familiar character of Eloquence while improving pronunciation, responsiveness and control over the voice. Apple Eloquence serves as the reference for language behaviour and sound.

The shared synthesis engine is written in C. NVDA, Android, Windows SAPI5 and Linux use the same core. The project is developed and tested with screen-reader users; language reliability, responsiveness and lower resource use remain active priorities.

**2.7.0** adds custom pause durations and a switch for reading emoji. It fixes delayed character descriptions in NVDA, US area codes at the start of a line and missing speech on Android. It also adjusts pitch changes on Android, iOS and iPadOS. See the [release notes](docs/releases/2.7.0.md).

**2.6.2** adds number reading preferences across platforms and an iOS option for saving a copy of the unsigned IPA with voice settings. See the [release notes](docs/releases/2.6.2.md).

**2.6.1** updates Apple system voice settings and adds separate repeat counts for symbols and emoji to NVDA, Linda, SAPI5, Speech Dispatcher and Apple voices. See the [release notes](docs/releases/2.6.1.md).
**2.6.0** adds Central Catalan on all platforms, with all eight voice presets. See the [release notes](docs/releases/2.6.0.md).
**2.5.2** improves repeated symbol and emoji announcements on Android, preserves sentence intonation and silences isolated line breaks. See the [release notes](docs/releases/2.5.2.md).
**2.5.1** adds an optional setting to ignore SSML tags in text on all platforms. See the [release notes](docs/releases/2.5.1.md).
**2.5.0** adds system speech on iPhone, iPad and Mac with pronunciation dictionaries and manual updates. It also corrects English apostrophes and the Latin American Spanish names of V and W. See the [release notes](docs/releases/2.5.0.md).
**2.4.2** fixes audio ducking in NVDA and Linda.
**2.4.1** improves context-sensitive abbreviation reading, corrects the German ending of “Orchester”, and shows release notes when updates are offered in NVDA, Linda, SAPI5 and Android.
**2.4.0** speeds up dictionary loading, extends cardinal number reading, adds Android output and accessibility controls, and adds ARM64 Linux packages.
**2.3.2** corrects English noun stress in phrases such as “unsaved project” and the German vowel onset in “eins von zwei”, while retaining the established s-to-f transition.
**2.3.1** preserves internal pauses during continuous reading and language changes when shortening only at the text end, and adds dictionary updates for the Linux Speech Dispatcher module.
**2.3.0** adds a shared pitch-decline slider. The default 100 retains the original decline; 4 matches the earlier German option. Chinese and Japanese keep their native contours regardless of this setting. English s+k and syllable boundaries return to their 2.1.3 behavior, while the 2.2.1 vowel corrections are retained.
**2.1.3** improves German compound boundaries and pronunciations of “wächst” and related forms, and Greek pronunciation of English phrases and symbol names.
**2.1.2** improves the sound of English “sh” before “r” and the schwa in transitions such as “Iowa awaits”.
**2.1.1** adds adjustable ECI pitch transitions and improves CamelCase stress and German dictionary entries inside quotation marks.
**2.1.0** preserves Mandarin intonation with shortened pauses and improves uppercase letter-and-number combinations.
**2.0.0** adds Aragonese, improves number handling and supplies additional NVDA interface translations.
**1.4.1** improves CamelCase and acronym handling and makes automatic NVDA dictionary updates non-modal.
**1.4.0** improves optional word segmentation and NVDA dictionary import,
fixes Italian words ending in an apostrophe, and adds Android x86-64 packages.
**1.2.2** adds an optional exact base pitch in hertz and improves German final
A before pauses. **1.2.1** refined the optional mellow voice mode for a softer,
less breathy sound. **1.2.0** improved Greek pronunciation and sentence melody,
dictionary startup, speech volume and SAPI responsiveness, and added a choice of
question intonation for German and American English.

## Download and install

Choose the package for your platform from the [latest release](https://github.com/hozosch/Reloq-C/releases/latest).

| Platform | Package | Requirements |
| --- | --- | --- |
| NVDA | `.nvda-addon` | NVDA 2026.1 or later, 64-bit process |
| Android | ARM64 or x86-64 `.apk` | Android 8 or later, matching device architecture |
| Windows SAPI5 | `-setup.exe` | Installs x64 and x86 voices together on compatible Windows |
| Linux Speech Dispatcher | `-linux-x64-*.tar.gz` or `-linux-arm64-*.tar.gz` | x86-64 or ARM64, glibc 2.35+, Speech Dispatcher 0.11+ |
| Linda on Linux | `-synth-linux-x64-*.nvda-addon` or `-synth-linux-arm64-*.nvda-addon` | x86-64 or ARM64, glibc 2.35+ and Linda |
| macOS | Universal ZIP, ad-hoc signed | macOS 13 or later, Apple silicon or Intel |
| iPhone and iPad | Unsigned IPA, requires signing | iOS or iPadOS 16 or later |

See the [Apple signing instructions](apple/README.md#signing) for shared settings and dictionaries. For Linux installation instructions, see the [Linux guide](linux/README.md). If you are upgrading directly from the published 1.1 NVDA or Android package, consult the [1.1.1 transition notes](docs/releases/1.1.1.md) for the one-time identity change. Source archives are for developers and are not installable packages.

## Current features

- **16 language choices in NVDA**, including German, American and British English, Chinese, Japanese, Korean, Greek, Aragonese and [Central Catalan](docs/CATALAN.md).
- **Eight voice presets:** Reed, Shelly, Bobby, Rocko, Glen, Sandy, Grandma and Grandpa, with adjustable head size, pitch, roughness and breathiness.
- **Optional exact base pitch in hertz**, alongside the normal pitch controls.
- **Seven sample rates from 8 to 48 kHz**, covering the classic sound and an extended frequency range.
- **Unicode and language-specific character names**, extending the handling of letters, accents and symbols.
- **Optional pronunciation dictionaries:** community data for German and American English, plus your own Dic files managed through NVDA settings or the Android dictionary screen.
- **Pause shortening, optional ECI commands and abbreviation dictionaries.**
- **Phrase prediction** is off by default. When on, it can add a pause even without punctuation, for example between “confused” and “why” in “I think I'm confused why the program isn't handling this properly.” Turn it off to remove predicted breaks. Pauses at punctuation still work.
- **Volume boost** is off by default. Choose +3, +6, +9, +12 or +16 dB with peak limiting in the native voice settings or use `VolumeBoost` in Speech Dispatcher.
- **Optional mellow mode** at 16 kHz and above, and a choice of question intonation for German and American English.

## Read punctuation

Leave **Read punctuation** off to keep the usual language rules. When
you first enable it, **None** is selected. **Some** names common signs
such as @, #, %, + and currency signs. **Most** adds brackets, dashes
and other marks, leaving sentence punctuation unnamed. **All** includes
sentence punctuation. With **Custom**, type the characters themselves
in **Characters to read**, for example `.,!?`. The list accepts up to
128 characters. Each comma you type is part of the list.

ReLoq uses its own character names for the active language. In “Hello.
Next” it says the name of the period before the sentence pause. The
existing pause settings still control its duration. Character navigation,
explicit spelling and emoji have their own rules. A screen reader may
already have replaced a symbol with words or removed it.

Use **ReLoq C** in NVDA or Linda settings, Voice settings on Android or
in SAPI5, or Output and reading on Apple devices. Speech Dispatcher uses
`ReadPunctuation`, `PunctuationLevel` and `CustomPunctuation` in
`reloq.conf`.

## Ignore SSML tags in text

This optional reading setting is off by default. Turn it on when an app
sends literal speech markup. For example, `Call from <say-as interpret-as="telephone">Rahul Tomar</say-as>`
is read as “Call from Rahul Tomar”. Only the text is kept. The filter
does not run commands, speak aliases, follow links or load external data.

- In NVDA and Linda, open the ReLoq C voice settings.
- On Android, open Voice settings.
- In the SAPI5 voice settings, use the checkbox after Process ECI tags.
- On iOS and macOS, use Output and reading, then Reading.
- In Speech Dispatcher, set `IgnoreSSML 1` in the active `reloq.conf` and restart the service.

The filter looks for complete, recognized tags in one text segment before
pronunciation lookup. It keeps comparisons like `a < b`, unknown tags,
and incomplete or mismatched SSML. Ambiguous HTML elements such as `<p>`
need a surrounding `<speak>` or the `ssml:` prefix. Explicit character
reading bypasses the filter. To review SSML source as ordinary text,
leave the option off. The host may already have processed markup or
expanded punctuation before passing the text to ReLoq C. Apple and
Speech Dispatcher retain their existing handling of protocol SSML.

## Goals and platform roadmap

First, make the supported languages and everyday speech reliable. This includes word analysis, compounds, sentence melody and transitions between sounds. Accepted sound improvements, such as the German consonantal r and adjusted nasal vowels, are retained. Speech behaviour is currently evaluated in NVDA.

Next, reduce binary size, memory use and CPU demand, and keep navigation responsive even at high sample rates. These improvements belong in the shared C core so that every platform can benefit. The project aims for compact, independently expressed C rules without runtime bytecode or original DLL/SYN modules.

All four integrations are available. Android offers an offline TTS service, live controls and pronunciation dictionaries. SAPI5 provides one voice per language and a native dialog with live settings, optional shared parameters and a common synthesis rate. Its unified installer supplies both architectures, localized installation and Start menu entries for settings, the guide and removal. See the [SAPI guide](sapi/README.txt). Native Windows ARM64 SAPI support remains future work; the current Windows components are x64 and x86.

## Using the NVDA add-on

The synthesizer is listed as **ReLoq C**. It requires NVDA 2026.1 or later in a 64-bit process. The DLL is currently built for Windows x64.

Install the `.nvda-addon` file from [Releases](https://github.com/hozosch/Reloq-C/releases) with NVDA, restart NVDA and press **NVDA+Control+S** to select **ReLoq C**. Choose your language and voice in NVDA's Speech settings. The ReLoq settings category manages dictionaries and offers automatic and manual package update checks.

To update the pronunciation dictionaries, select ReLoq C as the synthesizer and open **NVDA Settings → ReLoq C → Pronunciation dictionaries**. Turn on **Use community pronunciation dictionaries** and choose the dictionary source. When you enable the dictionaries or change the source, **Apply** or **OK** checks the selected source for updates. Use **Update dictionaries now** to check again later. This is separate from add-on updates. Android and SAPI5 also offer dictionary updates in their settings. For Speech Dispatcher, run `reloq-dictionaries-update` to update the locally installed dictionaries; the module reloads them on the next utterance.

The [English user guide](docs/USER-GUIDE.en.md) and [German user guide](docs/USER-GUIDE.de.md) cover languages, settings and dictionaries.

## Android

The Android app targets **ARM64 and x86-64 devices running Android 8 or later**. It includes the supported languages and eight voice presets, runs offline, and appears as **ReLoq C** in Android's text-to-speech settings. Its launcher screen provides all voice/output controls, independent Android speed and pitch overrides, and optional community/custom dictionaries.

The [Android instructions](android/README.md) explain installation, building and validation limits. Android's live settings and speech engine have been confirmed in practical use. Automated host tests complement device testing; they do not establish audible performance on every device.

## iOS and macOS

ReLoq C runs on iPhone, iPad and Mac as a system speech voice for VoiceOver, Spoken Content and apps that use `AVSpeechSynthesizer`. It's an Audio Unit speech synthesis extension with a companion settings app. Apple and Android list Mandarin for mainland China (zh-CN) and Taiwan (zh-TW) separately. NVDA combines both writing systems into one Mandarin entry. This gives Apple 17 language choices and NVDA 16, with eight voice presets each. The project also builds for Intel Macs. We recommend iOS 17 or later and macOS 14 or later. See the [Apple instructions](apple/README.md) for setup and building with Xcode.

## Linux

On 64-bit Intel, AMD and ARM Linux systems, ReLoq C is available as a **Speech Dispatcher module** named `reloq`, for Orca and every other program that speaks through Speech Dispatcher, and as an add-on for **[Linda](https://github.com/Mudb0y/linda)**, the NVDA port to Linux. The Linda add-on is the NVDA add-on with the engine built for Linux, so it offers the same voices, settings, dictionaries and update checks. Both need the GNU C library 2.35 or later; the module needs Speech Dispatcher 0.11 or later.

Linux packages are available in the published release assets. The [Linux instructions](linux/README.md) cover installation, voices, settings, building and removal.

## Separate ReLoq Apple project

[ReLoq Apple](https://github.com/Quinton1110/ReLoq-Apple) is a separately maintained app that provides ReLoq C voices for VoiceOver and Spoken Content. It has its own downloads and version history. ReLoq Apple 0.1.5 uses the ReLoq C 1.4.1 engine with Apple fixes. It requires iOS/iPadOS 18 or later, or macOS 15 or later on an Apple-silicon Mac.

See the installation instructions in [English](docs/APPLE.en.md) or [German](docs/APPLE.de.md), including iPhone sideloading, Mac installation and voice selection.

## Feedback and contributions

Please report pronunciation errors, incomplete speech, freezes and everyday usability problems through [Issues](https://github.com/hozosch/Reloq-C/issues). Include a short example, language, voice preset, version, sample rate, and the expected and actual behaviour. Mention whether pronunciation dictionaries are enabled.

Developer information:

- [Build and packaging instructions, in German](docs/BUILD.md)
- [Technical work status and open faults, in German](docs/CURRENT-WORK.md)
- [Agreed pronunciation and sound choices, in German](GEWUENSCHTE-ABWEICHUNGEN-DE.md)
- [Earlier version notes](docs/history/README.md)

The original ReLoq C code is licensed under [GPL version 3 or any later version](LICENSE). See [NOTICE](NOTICE) for its scope and the redistribution terms for `eci.dll`. Matching source and build scripts are available in this repository. Third-party components and data retain their own licenses.

The [issue 81 provenance review](docs/ISSUE81-PROVENANCE.md) identifies remaining language inputs and explains how to check the packaged cores. Redistribution permission for the complete synthesizer remains unresolved.

The NVDA adapter is written in Python. Component and data notices are retained with their sources, including the [OpenEVV license](vendor/openevv61/LICENSE), [OpenEVV notices](vendor/openevv61/NOTICE) and [dictionary license](data/community/LICENSE.md).
