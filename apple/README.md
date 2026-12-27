# ReLoq C for iOS and macOS

ReLoq C runs on iPhone, iPad and Mac as a **system speech voice**. It's built
as an Audio Unit speech synthesis extension
(`AVSpeechSynthesisProviderAudioUnit`), so VoiceOver, Spoken Content and any
app that uses `AVSpeechSynthesizer` can select it. It uses the same C core as
the NVDA, Android, SAPI5 and Linux builds, and works offline.

| Platform | Minimum | Architectures |
| --- | --- | --- |
| iOS / iPadOS | 16 (system voice selection: 17 or later recommended) | arm64 |
| macOS | 13 (system voice selection: 14 or later recommended) | Apple silicon and Intel |

All 17 language variants including Central Catalan are offered, each with the eight presets Reed,
Shelly, Bobby, Rocko, Glen, Sandy, Grandma and Grandpa. They're named, for
example, **ReLoq Reed (American English)**.

## Release packages

For 2.7.0, use `reloq-c-macos-2.7.0.zip` on Mac or
`reloq-c-ios-2.7.0-unsigned.ipa` on iPhone or iPad. The Mac app is
ad-hoc signed and has not been notarized. The IPA requires signing.
For shared settings and dictionaries, sign both targets with the
same App Group as described under [Signing](#signing).

## Use it as a system voice

1. Install and open the **ReLoq C** app once. Opening it registers the voices.
2. On **iPhone or iPad**, go to *Settings → Accessibility → VoiceOver →
   Speech → Voice* (or *Spoken Content → Voices*). Choose a language, then
   choose a ReLoq voice.
3. On **Mac**, go to *System Settings → Accessibility → Spoken Content →
   System voice → Manage Voices*. For VoiceOver, use *VoiceOver Utility →
   Speech*.

## Settings

ReLoq saves changes immediately. With a shared App Group, the voice
extension reads them on its next speech request, even if it is already
running. The preview also works when sharing is unavailable.

- **Voice settings**
  - Speed follows VoiceOver and apps, with an optional rate boost, or is
    set by hand as ECI speed (0–250) or words per minute.
  - Pitch and volume can follow VoiceOver and apps. Volume boost is off by
    default and offers +3, +6, +9, +12 and +16 dB with a peak limiter. Pitch decline is adjustable.
  - Each of the eight voices can be edited: pitch (native 0–100 or exact
    hertz), inflection, volume, voice model, head size, roughness and
    breathiness. Each voice can be reset to its defaults.
- **Output and reading**: sample rate (8–48 kHz), mellow mode, pause
  shortening, abbreviation dictionary, phrase prediction, original question
  intonation, ECI tags and the original 5 ms acoustic timing per language.
  **Split unfamiliar English words** applies to US and British English.
  **Split camel-case words** applies to all languages. **Phrase prediction**
  can insert pauses even without punctuation. It is off by default.
- **Equalizer**: Balanced, Warm, Bright, Smooth or custom bass, midrange and
  treble (±12 dB). There are also five advanced peaking filters, each with
  its own frequency, gain and width.
- **Back up and restore**: export and import all settings as JSON, or
  reset them.

On iOS, choose **Back up and restore settings → Import settings → Browse
for a JSON file**. Activate the exported file once. In ReLoq C, choose
**Restore settings from** followed by its filename. You can cancel before
any settings change. The selected shared folder stays in place.

If the system file picker only offers **Cancel**, use Files to copy the
JSON file to **On My iPhone → ReLoq C** or **On My iPad → ReLoq C**.
Return to **Import settings** and choose its filename under **Backups in
ReLoq C**. Use **Refresh list** if needed, then confirm **Restore settings**.
This route reads the file directly from the app's folder.

Under **Output and reading**, set **Shorten pauses** to **Custom** to edit
ten durations from 0 to 5000 ms. Values start at the language's **Never**
defaults and scale with speech rate from ECI speed 50. Only existing pauses
change. **Read emoji** is on by default. The separate options to summarize
repeated symbols and emoji are off by default.

On iPhone and iPad, with pitch controlled by the system, a 120% pitch
request raises Reed from ECI 65 to 78. Requests for 95% and 80% lower Reed
to 60 and 58. The app preserves the existing pitch scale on Mac.

The system voice reads a complete settings snapshot on each request. When
the synthesis rate changes, the provider converts the new audio to the bus
format the system negotiated at startup. This keeps playback speed stable.

The Android app's number reading modes,
automatic language detection and app update checks
aren't part of the Apple build yet.

## Pronunciation dictionaries

Open **Pronunciation dictionaries** in the app. Shared dictionaries start
disabled. Choose **Community** for German and US English. This set is
included for offline use. The **Alternative** source provides US English
and Spanish (Spain) and needs internet access on first use. Both the
app and the extension must be signed with access to the same App Group.

Use **Check for updates and install** to refresh the selected source.
The app reads the current master revision from GitHub and checks each
file against the size and Git blob ID recorded in that tree. It checks
the native volumes before publishing the new set. A failed update keeps
the previous set. The system voice reads only local files.

* Community comes from [eigencrow/IBMTTSDictionaries](https://github.com/eigencrow/IBMTTSDictionaries).
  Its license accompanies the bundled files.
* Alternative comes from [Mohamed00/AltIBMTTSDictionaries](https://github.com/Mohamed00/AltIBMTTSDictionaries).

To add a personal ECI dictionary, select the language and Main, Root or
Abbreviations, then choose a native .dic file with tab-separated words and
pronunciations, up to 8 MiB. The app copies one file per language and type.
Import again to replace that copy. Personal entries take precedence in
the same volume and remain active with shared dictionaries off.
Changes apply on the next utterance. Dictionary files are separate from
the JSON settings backup. NVDA regular expression dictionaries are unsupported.

## Build

Requirements: macOS with Xcode 15 or later, and
[XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`).

```sh
cd apple
./build-core.sh            # builds build/apple/ReLoq.xcframework
xcodegen generate          # creates ReLoq.xcodeproj
open ReLoq.xcodeproj
```

`build-core.sh` compiles the C core for every Apple platform, which takes a
few minutes. Run it once before the first build: Xcode checks for the
XCFramework before it runs any build script, so it can't create it itself.
After that, every build runs the script again, and it rebuilds the core only
when files in `src/`, `include/` or `vendor/openevv61/` change.

Select the **ReLoq_iOS** or **ReLoq_macOS** scheme and run.

### VoiceOver without a shared App Group

If the app reports that live settings are unavailable, it cannot publish
your changes to the common container. Check the App Group on both targets
first. If your signing service cannot provide one, you can prepare a copy
of the unsigned release with fixed voice settings on your iPhone or iPad.

1. Install this build, keeping its original unsigned IPA. If you have the
   GitHub Actions ZIP, extract it first. Adjust your voice in the preview.
2. Choose **Save IPA with settings** under the warning or under **Back up
   and restore settings**. This creates a folder for exports in Files.
3. In Files, copy the unsigned IPA into **On My iPhone** (or **On My
   iPad**) → **ReLoq C**. Return to the app, choose **Refresh IPA list**
   and activate **Create copy from** followed by the filename. This path
   requires no system picker. Alternatively, **Choose original unsigned
   IPA** opens the input picker. If only Cancel is available, use the
   folder method.
4. VoiceOver announces the new filename. Find it under **ReLoq C** →
   **Exports** or use **Share**. Each export has a separate name. Sign and
   install this copy with the ReLoqVoices extension included. Select the
   same voice and language in VoiceOver and compare with the preview.

The app works locally. The new IPA contains your settings, so keep it
private and only use a signing method you trust. It does not include
personal dictionaries. Live shared settings take precedence. Without
a shared container, repeat the export, signing and installation to change
VoiceOver settings again. The warning concerns live updates and can
remain visible with a working embedded profile.

### Signing

Copy `Local.xcconfig.example` to `Local.xcconfig` and set:

- `DEVELOPMENT_TEAM`: your Apple Developer team ID.
- `RELOQ_BUNDLE_ID`: a bundle identifier prefix you own. The extension
  uses `<prefix>.voices`. The app and the extension share settings through
  the App Group `group.<prefix>` on iOS and `<TeamID>.<prefix>` on macOS.
  Xcode's automatic signing registers both.

Then run `xcodegen generate` again. Check that the signing profiles for
both targets include the shared App Group.

### Testing live settings after signing on iOS

For development builds, use **ReLoq-C-iOS-live.ipa** from the separate
**reloq-ios-live** artifact. Its temporary ad-hoc signatures advertise
the same App Group request on both targets so an installer can detect it.
Sign and install it once with the voice extension included. The installer
and signing account still need to authorize a shared group. This build
contains no provisioning profile, certificate or personalized settings.
The unsigned IPA in **reloq-apple-apps** remains the input for the optional
settings export.

If the signing tool renames the group, both targets now check their
installed Info.plist files for ReLoqAppGroup and ALTAppGroups, the app
identifier and, where available, the group names in their own embedded
provisioning profiles. These are local hints only. Profile formats can
change. The system must grant access to the chosen container. If two
profiles list different groups, only a group present in both qualifies.
If a profile lists several candidates, ReLoq asks iOS which folders
are available. It can select a single accessible fallback even when
other groups appear in both profiles. A renamed voice extension is identified
by its ReLoq audio component. Settings and pronunciation dictionaries
use the same group when the installer identifies one unambiguous group.

If several other folders are available, open **Choose a shared folder**
on the main screen or under **Back up and restore settings**. Choose
one group you trust. Folder 1 is the first accessible fallback in
alphabetical order. Other apps with access to that group can read and
modify the shared voice settings. The choice is saved privately on the
device. ReLoq publishes only one settings file under a directory for this
app ID. Personal dictionaries and suite defaults stay out of that folder.
The voice reads the published file on each speech request, even if it
started before you made the choice. It does not need write access.

To check the connection, change **Head size** for the selected voice
and move VoiceOver focus. A successful save confirms only that the app
can write. If the voice does not change, try another trusted folder.
Changing folders removes the previous publication. **Stop sharing settings**
removes the shared file and keeps your settings in the app. You can
change settings without reinstalling or exporting another IPA.
Thanks to [Quinton's ReLoq Apple project](https://github.com/Quinton1110/ReLoq-Apple)
for pointing to installer metadata and the importance of declaring the
group in both signatures.

Under **Back up and restore settings**, the sharing status indicates
whether the app saved its settings to shared storage. **Copy sharing
status** copies only the outcome and counts, never identifiers, file paths,
profile contents or voice settings. An unknown count means the profile
was unavailable or unreadable. Zero means no explicit group was found
in the profile. A folder count reports access from the app. Only a listening
test can confirm that VoiceOver reads them. If a changed setting is heard
on the next item, no export, re-signing, reinstall or restart is needed
for subsequent edits. A live settings file also takes precedence over
any older fixed settings in the extension.

For a VoiceOver check after upgrading, open ReLoq once. Choose the same
language and preset in the app and VoiceOver, for example American English
Reed. Change head size to 25 and breathiness to 65, then move focus to
another item in VoiceOver. Compare 8 and 22.05 kHz and compare Never
with Always for pauses. Restore the original values and check that the
next utterance follows them. If only the preview changes, report the
signing method and whether the app displays the sharing warning.

## Continuous integration

`.github/workflows/apple-app.yml` builds the core for every Apple platform
and runs the native ECI smoke test and a Swift engine and SSML smoke test on
macOS. It then builds the apps for macOS, iOS devices and the iOS Simulator,
and uploads the standard **reloq-apple-apps** artifact containing:

- `ReLoq-C-macOS.zip`: the macOS app, ad-hoc signed.
- `ReLoq-C-iOS-unsigned.ipa`: an unsigned iOS app for re-signing with your
  own certificate, for example with a sideloading tool.
- The generated `ReLoq.xcodeproj`.

The separate **reloq-ios-live** artifact contains the IPA prepared for
installers that detect App Groups from signatures.

## Layout

| Path | Contents |
| --- | --- |
| `Extension/` | The Audio Unit speech provider: voice list, SSML requests, render block |
| `App/` | SwiftUI settings app (voice, output, equalizer, backup) with a test reader that uses the engine directly |
| `Shared/` | Language and preset catalogue, settings, rate and pitch mapping, volume limiter, SSML reader, Swift wrapper for the ECI API |
| `Tests/` | Command-line smoke test run in CI |
| `project.yml` | XcodeGen project specification |
| `build-core.sh` | Builds the C core XCFramework (`tools/apple/Makefile`) |


Number reading
--------------

Number reading offers Value, Digits and Automatic. Digits starts at a configurable length of 1 to 20 digits, with 5 as the default. For example, 2026 remains a value and 12345 becomes one two three four five. Automatic recognizes labels such as “order number” and “phone number”. Monetary amounts, decimals, times and dates keep their usual reading. Android retains your existing selection. Other platforms default to Value. Only digits that reach the synthesizer can be processed.
