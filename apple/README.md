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

All 16 language variants are offered, each with the eight presets Reed,
Shelly, Bobby, Rocko, Glen, Sandy, Grandma and Grandpa. They're named, for
example, **ReLoq Reed (American English)**.

## Use it as a system voice

1. Install and open the **ReLoq C** app once. Opening it registers the voices.
2. On **iPhone or iPad**, go to *Settings → Accessibility → VoiceOver →
   Speech → Voice* (or *Spoken Content → Voices*). Choose a language, then
   choose a ReLoq voice.
3. On **Mac**, go to *System Settings → Accessibility → Spoken Content →
   System voice → Manage Voices*. For VoiceOver, use *VoiceOver Utility →
   Speech*.

The app's settings apply to every ReLoq voice: base speed, pitch offset,
volume, sample rate, abbreviation dictionary, phrase prediction, compound and
CamelCase splitting, question melody, pause shortening and pitch decline.
VoiceOver's rate, pitch and volume controls scale these values. A new
sample rate takes effect when the system loads the voice again, for example
after you switch voices or restart VoiceOver.

The pronunciation dictionaries and automatic updates offered on the other
platforms aren't part of the Apple build yet.

## Build

Requirements: macOS with Xcode 15 or later, and
[XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`).

```sh
cd apple
xcodegen generate          # creates ReLoq.xcodeproj
open ReLoq.xcodeproj
```

Select the **ReLoq_iOS** or **ReLoq_macOS** scheme and run. The first build
compiles the C core into `build/apple/ReLoq.xcframework` through
`apple/build-core.sh`. That takes a few minutes. Later builds reuse it until
files in `src/`, `include/` or `vendor/openevv61/` change.

### Signing

Copy `Local.xcconfig.example` to `Local.xcconfig` and set:

- `DEVELOPMENT_TEAM`: your Apple Developer team ID.
- `RELOQ_BUNDLE_ID`: a bundle identifier prefix you own. The extension
  uses `<prefix>.voices`. The app and the extension share settings through
  the App Group `group.<prefix>` on iOS and `<TeamID>.<prefix>` on macOS.
  Xcode's automatic signing registers both.

Then run `xcodegen generate` again. A free Apple ID is enough for personal
installs on your own devices.

## Continuous integration

`.github/workflows/apple-app.yml` builds the core for every Apple platform
and runs the native ECI smoke test and a Swift engine and SSML smoke test on
macOS. It then builds the apps for macOS, iOS devices and the iOS Simulator,
and uploads three things:

- `ReLoq-C-macOS.zip`: the macOS app, ad-hoc signed.
- `ReLoq-C-iOS-unsigned.ipa`: an unsigned iOS app for re-signing with your
  own certificate, for example with a sideloading tool.
- The generated `ReLoq.xcodeproj`.

## Layout

| Path | Contents |
| --- | --- |
| `Extension/` | The Audio Unit speech provider: voice list, SSML requests, render block |
| `App/` | SwiftUI settings app with a test reader that uses the engine directly |
| `Shared/` | Language and preset catalogue, settings, SSML reader, Swift wrapper for the ECI API |
| `Tests/` | Command-line smoke test run in CI |
| `project.yml` | XcodeGen project specification |
| `build-core.sh` | Builds the C core XCFramework (`tools/apple/Makefile`) |
