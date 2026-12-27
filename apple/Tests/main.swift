// Command-line check of the Swift engine wrapper and SSML reader on macOS.
// Built by .github/workflows/apple-app.yml together with apple/Shared.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Foundation

var failures = 0
func check(_ condition: Bool, _ message: String) {
    if !condition {
        failures += 1
        FileHandle.standardError.write("FAIL: \(message)\n".data(using: .utf8)!)
    }
}

// Use the actual packaged Info.plist files in addition to the synthetic
// installations below. Only the system's folder lookup is simulated.
if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--test-live-ipa" {
    let app = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
    let voice = app.appendingPathComponent("PlugIns/ReLoqVoices.appex", isDirectory: true)
    for target in [app, voice] {
        let result = ReLoqAppGroups.resolve(bundle: target) { $0 == "group.org.reloq.tts.apple" ? app : nil }
        guard result.selection?.0 == "group.org.reloq.tts.apple" else { exit(1) }
    }
    print("Both installed bundle paths resolve the live IPA's App Group request")
    exit(0)
}

if CommandLine.arguments.count == 4 && CommandLine.arguments[1] == "--test-ipa" {
    let source = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[2]))
    var settings = ReLoqSettings()
    settings.pauseMode = 2
    settings.sampleRateHertz = 22050
    settings.numberMode = 1
    settings.digitThreshold = 9
    let reed = ReLoqCatalog.presets[0]
    var voice = settings.voice(reed)
    voice.headSize = 23
    settings.setVoice(voice, for: reed)
    let fm = FileManager.default
    let documents = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    let empty = try ReLoqVoicePackage.templates(in: documents)
    guard empty.isEmpty else { exit(1) }
    let input = documents.appendingPathComponent("ReLoq unsigned.IPA")
    try source.write(to: input)
    try Data().write(to: documents.appendingPathComponent("download.zip"))
    try fm.createDirectory(at: documents.appendingPathComponent("folder.ipa"), withIntermediateDirectories: false)
    let files = try ReLoqVoicePackage.templates(in: documents)
    guard files.map({ $0.lastPathComponent }) == [input.lastPathComponent] else { exit(1) }
    let first = try ReLoqVoicePackage.saveCopy(of: files[0], in: documents, settings: settings)
    let copy = try Data(contentsOf: first)
    settings.digitThreshold = 8
    let second = try ReLoqVoicePackage.saveCopy(of: input, in: documents, settings: settings)
    guard first.deletingLastPathComponent().lastPathComponent == "Exports",
          first.lastPathComponent == "ReLoq-my-settings.ipa",
          second.lastPathComponent == "ReLoq-my-settings-2.ipa",
          try Data(contentsOf: input) == source, try Data(contentsOf: first) == copy,
          try Data(contentsOf: second) != copy,
          try ReLoqVoicePackage.templates(in: documents).count == 1,
          (try? ReLoqVoicePackage.saveCopy(of: first, in: documents, settings: settings)) == nil
          else { exit(1) }
    try fm.copyItem(at: first, to: URL(fileURLWithPath: CommandLine.arguments[3]))
    try fm.removeItem(at: documents)
    print("Verified local IPA discovery, two settings exports and original preservation")
    for invalid in [Data(), Data(source.dropLast()), copy] {
        if (try? ReLoqVoicePackage.personalized(invalid, settings: settings)) != nil { exit(1) }
    }
    exit(0)
}

if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--test-embedded" {
    let profile = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[2]))
    let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    let suite = UUID().uuidString
    let prefs = UserDefaults(suiteName: suite)!
    let local = ReLoqSettingsStorage(group: nil, root: nil, defaults: prefs)
    let shared = ReLoqSettingsStorage(group: "test", root: folder, defaults: prefs)
    guard let embedded = ReLoqVoicePackage.profile(in: profile),
          embedded.voice(ReLoqCatalog.presets[0]).headSize == 23,
          embedded.digitThreshold == 9, !local.save(ReLoqSettings()),
          local.load(embedded: { embedded }) == embedded,
          shared.save(ReLoqSettings()), shared.load(embedded: { embedded }) == ReLoqSettings()
          else { exit(1) }
    try FileManager.default.removeItem(at: folder)
    prefs.removePersistentDomain(forName: suite)
    print("Verified exported Reed settings without an App Group and live settings precedence")
    exit(0)
}

// Launch a second process with its own preferences. The provider must
// see the entire app snapshot and must not depend on a cached suite.
func simulatedFolders(in root: URL) -> [ReLoqLiveFolder] {
    (1...5).map { ReLoqLiveFolder(id: "group.test.\($0)",
        container: root.appendingPathComponent(String($0)), appID: "org.test") }
}

if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--read-settings" {
    let store = ReLoqSettingsStorage(group: nil, root: URL(fileURLWithPath: CommandLine.arguments[2]),
                                      defaults: UserDefaults(suiteName: UUID().uuidString)!)
    // Keep this provider alive across edits. A fixed IPA snapshot must
    // yield to every live revision, including a reset to factory defaults.
    var embedded = ReLoqSettings()
    embedded.digitThreshold = 9
    let multiple = ReLoqAppGroups.Resolution(selection: nil, message: "", details: "",
        alternatives: simulatedFolders(in: store.root!))
    while let command = readLine() {
        let current = command == "multiple"
            ? ReLoqSettingsStorage.resolve(multiple, voice: true, defaults: store.defaults) : store
        var data = try JSONEncoder().encode(current.load(embedded: { embedded }))
        data.append(10)
        FileHandle.standardOutput.write(data)
    }
    exit(0)
}

// Build a synthetic installation. These fixtures contain only public names,
// never a developer's real provisioning profile.
func verifyGroupSelection() throws {
    let fm = FileManager.default
    let base = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    defer { try? fm.removeItem(at: base) }
    let app = base.appendingPathComponent("ReLoq C.app")
    let voice = app.appendingPathComponent("PlugIns/ReLoqVoices.appex")
    try fm.createDirectory(at: voice, withIntermediateDirectories: true)
    func install(_ target: URL, alternate: Any = [String](), profile: Any? = nil) throws {
        var info: [String: Any] = ["CFBundleIdentifier": target == app ? "org.new" : "org.new.voices",
                                   "ReLoqAppGroup": "group.old", "ALTAppGroups": alternate]
        if target != app {
            info["NSExtension"] = [
                "NSExtensionPointIdentifier": "com.apple.AudioUnit",
                "NSExtensionAttributes": ["AudioComponents": [["manufacturer": "Rloq", "subtype": "rlqc"]]]
            ] as [String: Any]
        }
        try PropertyListSerialization.data(fromPropertyList: info, format: .binary, options: 0)
            .write(to: target.appendingPathComponent("Info.plist"))
        let file = target.appendingPathComponent("embedded.mobileprovision")
        if let profile = profile {
            let value = ["Entitlements": ["com.apple.security.application-groups": profile]]
            var data = Data([0, 0xff, 1])
            data.append(try PropertyListSerialization.data(fromPropertyList: value, format: .xml, options: 0))
            data.append(contentsOf: [0xff, 0])
            try data.write(to: file)
        } else {
            try? fm.removeItem(at: file)
        }
    }
    func expect(_ allowed: [String], _ expected: String?, _ message: String) {
        for target in [app, voice] {
            let selected = ReLoqAppGroups.resolve(bundle: target) { group in
                allowed.contains(group) ? base : nil
            }
            check(selected.selection?.0 == expected, message + " in " + target.pathExtension)
            let status = selected.details + selected.message
            check(!status.contains("group.") && !status.contains(base.path), "no private metadata in status")
        }
    }
    try install(app)
    try install(voice)
    expect(["group.old", "group.org.new"], "group.old", "existing group")
    expect(["group.org.new"], "group.org.new", "renamed app fallback")
    try install(app, alternate: ["group.other", "group.old.TEAM"])
    expect(["group.other", "group.old.TEAM"], "group.old.TEAM", "host-only installer metadata")
    try install(app, alternate: ["group.stale"], profile: ["group.private", "group.custom"])
    try install(voice, profile: ["group.custom", "group.voice"])
    expect(["group.private", "group.custom", "group.stale"], "group.custom", "shared signed group")
    expect([], nil, "no accessible container")
    try install(voice, profile: ["group.voice"])
    expect(["group.private", "group.voice"], nil, "disjoint profiles")
    try install(voice, profile: ["group.custom", "group.private"])
    expect(["group.private", "group.custom"], nil, "ambiguous unrelated groups")
    expect(["group.private"], "group.private", "one granted group in broader profiles")
    expect(["group.custom"], "group.custom", "one granted group, different sort order")
    let rejected = ReLoqAppGroups.resolve(bundle: app) { _ in nil }
    check(rejected.details.contains("Folders checked 2, available 0"), "diagnose inaccessible groups")

    // FlareStore 1.6.0 report in #93. All five folders open in the app,
    // the voice profile is absent and the extension may already be alive.
    let groups = (1...5).map { "group.other.\($0)" }
    try install(app, profile: Array(groups.reversed()))
    try install(voice)
    func folder(_ id: String) -> URL { base.appendingPathComponent(id) }
    let host = ReLoqAppGroups.resolve(bundle: app, container: folder)
    let reader = ReLoqAppGroups.resolve(bundle: voice, container: folder)
    let limited = ReLoqAppGroups.resolve(bundle: voice) { $0 == groups[3] ? folder($0) : nil }
    check(host.selection == nil && host.alternatives.map(\.id) == groups, "stable order, no automatic choice")
    check(host.details.contains("in app 5, in extension unknown")
          && host.details.contains("Folders checked 5, available 5"), "reported five-folder status")
    let appSuite = UUID().uuidString, voiceSuite = UUID().uuidString
    let prefs = UserDefaults(suiteName: appSuite)!, otherPrefs = UserDefaults(suiteName: voiceSuite)!
    defer {
        prefs.removePersistentDomain(forName: appSuite)
        otherPrefs.removePersistentDomain(forName: voiceSuite)
    }
    func provider(_ result: ReLoqAppGroups.Resolution) -> ReLoqSettingsStorage {
        ReLoqSettingsStorage.resolve(result, voice: true, defaults: otherPrefs)
    }
    func writer() -> ReLoqSettingsStorage {
        ReLoqSettingsStorage.resolve(host, voice: false, defaults: prefs)
    }
    var value = ReLoqSettings()
    check(!writer().save(value) && provider(reader).root == nil, "local until a choice")
    check(groups.allSatisfy { !fm.fileExists(atPath: folder($0).path) }, "no probe writes")
    do {
        try ReLoqLiveFolder.choose("group.invalid", in: host.alternatives, settings: value, defaults: prefs)
        check(false, "unknown folder rejected")
    } catch { }
    try ReLoqLiveFolder.choose(groups[3], in: host.alternatives, settings: value, defaults: prefs)
    check(writer().group == nil && writer().root != nil, "fallback shares settings only")
    for size in [25, 85, 65] {
        let reed = ReLoqCatalog.presets[0]
        var preset = value.voice(reed)
        preset.headSize = size
        value.setVoice(preset, for: reed)
        check(writer().save(value), "save changed head size")
        check(provider(reader).load() == value && provider(limited).load() == value,
              "running voice reads the chosen folder on the next request")
    }
    check(groups.filter { fm.fileExists(atPath: folder($0).path) } == [groups[3]], "publish to one folder")
    check(otherPrefs.data(forKey: "settings.v1") == nil, "voice does not write")
    try ReLoqLiveFolder.choose(groups[0], in: host.alternatives, settings: value, defaults: prefs)
    check(!host.alternatives[3].isPublished && provider(reader).load() == value, "change without restart")
    check(provider(reader).root == writer().root, "host and provider paths agree")
    try ReLoqLiveFolder.choose(nil, in: host.alternatives, settings: value, defaults: prefs)
    check(writer().root == nil && provider(reader).root == nil && writer().load() == value,
          "disconnect keeps settings local")
    check(!host.alternatives.contains(where: { $0.isPublished }), "no remaining publication")
    try install(app, profile: "group.renamed")
    try install(voice, profile: "group.renamed")
    expect(["group.renamed"], "group.renamed", "single group string")
    try install(app, alternate: ["group.extra", "group.installed"])
    try install(voice, alternate: ["group.installed", "group.extra"])
    expect(["group.installed"], "group.installed", "many installer hints, one grant")
    try install(app)
    try install(voice, profile: ["group.new.TEAM", "group.*", "group.", "group.a/b", "group.$(ID)"])
    expect(["group.new.TEAM"], "group.new.TEAM", "only provider has a profile")
    try Data("<plist><dict>".utf8).write(to: voice.appendingPathComponent("embedded.mobileprovision"))
    expect(["group.org.new"], "group.org.new", "malformed profile")
    try install(voice, alternate: ["group.installer"])
    expect(["group.installer"], "group.installer", "only provider has installer metadata")
    try install(voice, alternate: "group.renamed")
    let other = voice.deletingLastPathComponent().appendingPathComponent("Widget.appex")
    try fm.createDirectory(at: other, withIntermediateDirectories: false)
    let moved = voice.deletingLastPathComponent().appendingPathComponent("Renamed.appex")
    try fm.moveItem(at: voice, to: moved)
    for target in [app, moved] {
        let result = ReLoqAppGroups.resolve(bundle: target) { $0 == "group.renamed" ? base : nil }
        check(result.selection?.0 == "group.renamed", "find the renamed ReLoq audio unit")
    }
    try fm.removeItem(at: moved)
    let missing = ReLoqAppGroups.resolve(bundle: app) { _ in
        check(false, "do not probe folders for a missing provider")
        return base
    }
    check(missing.selection == nil && missing.details.contains("missing"), "no extension installed")
    print("Verified App Group selection for both targets")
}
try verifyGroupSelection()

func verifySharedSettings() throws {
    let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    let suite = UUID().uuidString
    let prefs = UserDefaults(suiteName: suite)!
    defer {
        try? FileManager.default.removeItem(at: dir)
        prefs.removePersistentDomain(forName: suite)
    }
    let store = ReLoqSettingsStorage(group: "group.test", root: dir, defaults: prefs)
    let local = ReLoqSettingsStorage(group: nil, root: nil, defaults: prefs)
    prefs.set(Data("{\"pauseMode\":1}".utf8), forKey: "settings.v1")
    check(store.load().pauseMode == 1 && store.load().repeatCounts == 0, "legacy settings upgrade")
    let task = Process(), requests = Pipe(), responses = Pipe()
    task.executableURL = URL(fileURLWithPath: CommandLine.arguments[0])
    task.arguments = ["--read-settings", dir.path]
    task.standardInput = requests
    task.standardOutput = responses
    try task.run()
    defer {
        requests.fileHandleForWriting.closeFile()
        task.waitUntilExit()
        check(task.terminationStatus == 0, "settings reader process")
    }
    func providerRead(_ command: String = "") throws -> ReLoqSettings {
        requests.fileHandleForWriting.write(Data((command + "\n").utf8))
        var data = Data()
        while data.last != 10 {
            let part = responses.fileHandleForReading.availableData
            guard !part.isEmpty else { throw CocoaError(.fileReadCorruptFile) }
            data.append(part)
        }
        return try ReLoqSettings.imported(data)
    }
    check(try providerRead().digitThreshold == 9, "embedded fallback before first publication")
    var value = ReLoqSettings()
    let reed = ReLoqCatalog.presets[0]
    var voice = value.voice(reed)
    voice.headSize = 23
    voice.breathiness = 64
    value.setVoice(voice, for: reed)
    value.pauseMode = 2
    value.sampleRateHertz = 16000
    value.smartEmoji = true
    value.smartSymbols = true
    value.numberMode = 1
    value.digitThreshold = 7
    value.equalizerEnabled = true
    value.systemPitch = false
    check(!local.save(value) && local.load() == value, "local-only settings")
    check(store.save(value), "publish settings")
    let reader = try providerRead()
    check(reader == value && reader.voice(reed) == voice, "provider sees all settings")
    voice.headSize = 85
    voice.breathiness = 10
    value.setVoice(voice, for: reed)
    value.sampleRateHertz = 22050
    value.pauseMode = 0
    check(store.save(value), "publish a second live edit")
    check(try providerRead() == value, "running provider reads the new settings")
    check(store.save(ReLoqSettings()), "publish reset")
    check(try providerRead() == ReLoqSettings(), "provider sees reset")
    try Data("invalid".utf8).write(to: dir.appendingPathComponent("settings.v1.json"))
    check(store.load() == ReLoqSettings(), "damaged snapshot uses suite")
    let folders = simulatedFolders(in: dir)
    check(try providerRead("multiple").digitThreshold == 9, "no implicit folder before choice")
    for item in [folders[0], folders[4]] {
        try ReLoqLiveFolder.choose(item.id, in: folders, settings: value, defaults: prefs)
        check(try providerRead("multiple") == value, "running provider found selected folder")
        voice.headSize = 25
        value.setVoice(voice, for: reed)
        check(item.storage(defaults: prefs).save(value), "publish a live edit to chosen folder")
        check(try providerRead("multiple") == value, "live edit after folder change")
    }
    try ReLoqLiveFolder.choose(nil, in: folders, settings: value, defaults: prefs)
    check(try providerRead("multiple").digitThreshold == 9, "unpublished settings use embedded values")
}
try verifySharedSettings()

#if canImport(AVFoundation)
for (source, target) in [(8000,48000), (48000,8000), (16000,22050), (22050,44100), (44100,11025)] {
    let converter = ReLoqRateConverter(source: source, target: target)!
    var converted = [Int16]()
    let signal = (0..<source).map { Int16(8000.0 * sin(Double($0) * 880.0 * Double.pi / Double(source))) }
    for start in stride(from: 0, to: source, by: 997) {
        let chunk = Array(signal[start..<min(start+997,source)])
        chunk.withUnsafeBufferPointer { pcm in
            converter.push(pcm) { converted.append(contentsOf: $0) }
        }
    }
    converter.finish { converted.append(contentsOf: $0) }
    check(abs(converted.count - target) < 16 && converted.contains { $0 > 5000 },
          "provider conversion \(source) to \(target), \(converted.count) samples")
}
#endif

// SSML as iOS and macOS deliver it to a speech provider.
let ssml = """
<?xml version="1.0" encoding="UTF-8"?>
<speak version="1.1" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">\
<prosody rate="200%" pitch="+10%">Hello &amp; welcome.<break time="300ms"/>\
<say-as interpret-as="characters">ABC</say-as> <sub alias="doctor">Dr.</sub></prosody></speak>
"""
let pieces = ReLoqSSMLReader.pieces(from: ssml)
let fast = ReLoqProsody(rate: 2, pitch: 1.1, volume: 1)
check(pieces.first == .text("Hello & welcome.", characters: false, prosody: fast), "SSML text and prosody: \(pieces)")
check(pieces.contains(.pause(seconds: 0.3)), "SSML break")
check(pieces.contains(.text("ABC", characters: true, prosody: fast)), "SSML say-as characters")
check(pieces.contains { if case let .text(text, _, _) = $0 { return text.contains("doctor") && !text.contains("Dr.") }; return false },
      "SSML sub alias")
check(ReLoqSSMLReader.pieces(from: "plain <b>text</b>") == [.text("plain  text ", characters: false, prosody: ReLoqProsody())],
      "plain text fallback")

let (resolvedLanguage, resolvedPreset) = ReLoqCatalog.resolve(
    voiceIdentifier: ReLoqCatalog.voiceIdentifier(ReLoqCatalog.languages[6], ReLoqCatalog.presets[3]))
check(resolvedLanguage.locale == "de-DE" && resolvedPreset.name == "Rocko", "voice identifier round trip")

var ids = Set<String>()
for language in ReLoqCatalog.languages {
    for preset in ReLoqCatalog.presets {
        let id = ReLoqCatalog.voiceIdentifier(language, preset)
        let (decoded, voice) = ReLoqCatalog.resolve(voiceIdentifier: id)
        check(ids.insert(id).inserted && decoded.locale == language.locale && voice.name == preset.name,
              "voice identity " + id)
    }
}
check(ids.count == 136, "expected 17 dialects with eight voices each")

let samples: [String: String] = [
    "en": "Hello world.", "es": "Hola mundo.", "fr": "Bonjour le monde.", "de": "Hallo Welt.",
    "it": "Ciao mondo.", "zh": "你好世界。", "pt": "Olá mundo.", "ja": "こんにちは世界。",
    "fi": "Hei maailma.", "ko": "안녕하세요 세계.", "el": "Γεια σου κόσμε.", "an": "Hola mundo.", "ca": "Hola, món.",
]
for rate in [ReLoqCatalog.sampleRate(hertz: 11025), ReLoqCatalog.sampleRate(hertz: 22050), ReLoqCatalog.sampleRate(hertz: 48000)] {
    let engine = ReLoqEngine(sampleRate: rate)
    for language in ReLoqCatalog.languages {
        let text = samples[String(language.locale.prefix(2))] ?? "Hello."
        var count = 0
        let ok = engine.speak([.text(text, characters: false, prosody: ReLoqProsody())],
                              language: language, preset: ReLoqCatalog.presets[1],
                              settings: ReLoqSettings()) { count += $0.count }
        check(ok && count > rate.hertz / 4, "\(language.locale) at \(rate.hertz) Hz: ok=\(ok) samples=\(count)")
    }
}

check(ReLoqVoiceMath.mobilePitch(65, factor: 0.8) == 58, "lower mobile feedback")
check(ReLoqVoiceMath.mobilePitch(65, factor: 0.95) == 60, "mobile link pitch")
check(ReLoqVoiceMath.mobilePitch(65, factor: 1.2) == 78, "raised mobile feedback")
for base in 0...100 {
    var previous = 0
    for percent in 1...250 {
        let pitch = ReLoqVoiceMath.mobilePitch(base, factor: Double(percent) / 100)
        check(pitch >= previous && pitch <= 100, "mobile pitch is bounded and monotone")
        previous = pitch
    }
}
check(ReLoqVoiceMath.mobilePitch(65, factor: 1) == 65, "normal pitch")
check(ReLoqVoiceMath.mobilePitch(93, factor: 1.2) == 100, "mobile pitch limit")
var customTiming = ReLoqSettings()
check(customTiming.pauseMilliseconds == Array(repeating: 0xffff, count: 10), "default to native pauses")
let oldPauses = Data(#"{"pauseMilliseconds":[800,800,800,800,300,300,300,300,300,0]}"#.utf8)
let migratedPauses = try JSONDecoder().decode(ReLoqSettings.self, from: oldPauses)
check(migratedPauses.pauseMilliseconds == ReLoqSettings.defaultPauses, "migrate dev1 pause defaults")
check((0..<10).map { customTiming.pauseValue($0, dialect: 0x40000) } ==
      [400, 400, 400, 400, 150, 250, 150, 150, 150, 400], "initial German pause times")
customTiming.setPauseValue(200, index: 4, dialect: 0x40000)
check(customTiming.pauseValue(4, dialect: 0x40000) == 200, "changed comma time")
customTiming.setPauseValue(150, index: 4, dialect: 0x40000)
check(customTiming.pauseValue(4, dialect: 0xa0000) == 110 &&
      customTiming.pauseMilliseconds == ReLoqSettings.defaultPauses, "restore original timing")
customTiming.pauseMode = 3
customTiming.readEmoji = false
customTiming.readPunctuation = true
customTiming.punctuationLevel = 4
customTiming.customPunctuation = "?!…@"
check(customTiming.punctuationMode == 5, "custom punctuation")
customTiming.pauseMilliseconds = [-1, ReLoqSettings.nativePause, 10, 40, 100, 400, 900, 1200, 4500, 5001]
customTiming.clamp()
let restoredTiming = try JSONDecoder().decode(ReLoqSettings.self, from: JSONEncoder().encode(customTiming))
check(restoredTiming == customTiming && restoredTiming.pauseMode == 3 &&
      restoredTiming.pauseMilliseconds.first == 0 && restoredTiming.pauseMilliseconds.last == 5000 &&
      !restoredTiming.readEmoji, "custom timing and emoji survive settings export")
for db in [0, 3, 6, 9, 12, 16] {
    var settings = ReLoqSettings()
    settings.volumeGainDb = db
    settings.clamp()
    let saved = try JSONEncoder().encode(settings)
    let restored = try JSONDecoder().decode(ReLoqSettings.self, from: saved)
    check(restored.volumeGainDb == db, "volume boost survives settings export")
}
// Match the Android streaming test, including lookahead across small chunks.
func limitedSamples(_ samples: [Int16], rate: Int, db: Int, block: Int) -> [Int16] {
    var limiter = ReLoqVolumeGain(decibels: db, sampleRate: rate)
    var result = [Int16]()
    samples.withUnsafeBufferPointer { pcm in
        for start in stride(from: 0, to: pcm.count, by: block) {
            let end = min(start + block, pcm.count)
            let chunk = UnsafeBufferPointer(rebasing: pcm[start..<end])
            result += limiter.process(chunk)
        }
    }
    result += limiter.finish()
    return result
}
for rate in [8000, 11025, 16000, 22050, 32000, 44100, 48000] {
    var samples = [Int16](repeating: 1000, count: rate / 20)
    let middle = samples.count / 2
    samples[middle] = Int16.max
    samples[middle + 1] = Int16.min
    for db in ReLoqSettings.volumeBoostSteps {
        let whole = limitedSamples(samples, rate: rate, db: db, block: samples.count)
        let chunks = limitedSamples(samples, rate: rate, db: db, block: 13)
        check(whole == chunks && whole.count == samples.count, "streaming boost \(db) dB at \(rate) Hz")
        let quiet = Int16((1000.0 * pow(10.0, Double(db) / 20.0)).rounded())
        check(whole.first == quiet, "quiet signal at \(db) dB")
        check(whole.allSatisfy { abs(Int($0)) <= 29203 }, "peak limit at \(db) dB")
    }
}
// Rate and pitch mapping shared with Android.
check(ReLoqVoiceMath.targetSpeed(1) == ReLoqVoiceMath.normalSpeed, "normal rate maps to native 55")
let double = ReLoqVoiceMath.targetSpeed(2)
check(abs(ReLoqVoiceMath.timeScale(55) / ReLoqVoiceMath.timeScale(double) - 2) < 0.1, "twice the rate: \(double)")
check(ReLoqVoiceMath.scaledPitch(65, factor: 1) == 65, "pitch factor 1 keeps the pitch")
check(ReLoqVoiceMath.scaledPitch(65, factor: 1.2) > 65, "higher pitch factor")

// Settings survive a JSON round trip and tolerate missing keys.
var custom = ReLoqSettings()
custom.equalizerEnabled = true
custom.equalizerPreset = .custom
custom.customLow = 6
custom.filters[2].enabled = true
custom.filters[2].gain = -6
var edited = custom.voice(ReLoqCatalog.presets[0])
edited.pitchHertzMode = true
edited.pitchHertz = 180
custom.setVoice(edited, for: ReLoqCatalog.presets[0])
check(!ReLoqSettings().ignoreSSML, "literal SSML filter defaults off")
custom.ignoreSSML = true
let restored = try! ReLoqSettings.imported(custom.exported())
check(restored == custom, "settings JSON round trip")
check((try? ReLoqSettings.imported(Data("{\"manualSpeed\": 999}".utf8)))?.manualSpeed == 250,
      "partial settings are clamped")

func verifyBackupSelection(_ original: ReLoqSettings) throws {
    let fm = FileManager.default
    let folder = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
    try fm.createDirectory(at: folder, withIntermediateDirectories: false)
    defer { try? fm.removeItem(at: folder) }
    func file(_ name: String) -> URL { folder.appendingPathComponent(name) }
    let exported = file("ReLoq-settings.json")
    try original.exported().write(to: exported)
    try Data(#"{"manualSpeed":999,"futureKey":true}"#.utf8).write(to: file("Older.JSON"))
    try Data().write(to: file("notes.txt"))
    try fm.createDirectory(at: file("folder.json"), withIntermediateDirectories: false)
    try fm.createSymbolicLink(at: file("link.json"), withDestinationURL: exported)
    let choices = try ReLoqSettingsBackup.files(in: folder)
    check(choices.map { $0.lastPathComponent } == ["Older.JSON", "ReLoq-settings.json"],
          "List only regular JSON files in the chosen folder")
    let backup = try ReLoqSettingsBackup(file: exported)
    let older = try ReLoqSettingsBackup(file: file("Older.JSON"))
    check(backup.name == "ReLoq-settings.json" && backup.settings == original, "Restore an exported backup")
    check(older.settings.manualSpeed == 250, "Accept older settings and clamp values")
    for content in ["{}", "[]", "broken", #"{"unrelated":true}"#, #"{"manualSpeed":"fast","rateBoost":true}"#] {
        try Data(content.utf8).write(to: exported)
        check((try? ReLoqSettingsBackup(file: exported)) == nil, "Reject damaged or unrelated settings")
    }
    check(backup.settings == original, "Keep the validated copy until confirmation")
    check((try? ReLoqSettingsBackup(file: file("notes.txt"))) == nil, "Reject a non-JSON file")
    check((try? ReLoqSettingsBackup(file: file("link.json"))) == nil, "Reject a link")
}
do { try verifyBackupSelection(custom) }
catch { check(false, "Settings backup selection failed: \(error)") }

// Every option the app offers reaches the engine without failing speech.
var everything = custom
everything.systemRate = false
everything.speedWpmMode = true
everything.manualWpm = 250
everything.volumeGainDb = 16
everything.mellowMode = true
everything.pauseMode = 2
everything.wordSegmentation = true
everything.camelCase = true
everything.processTags = true
everything.originalClockLocales.insert("en-US")
let optionsEngine = ReLoqEngine(sampleRate: ReLoqCatalog.sampleRate(hertz: 22050))
func providerSamples(_ text: String, _ options: ReLoqSettings, spelled: Bool = false) -> [Int16] {
    optionsEngine.useSampleRate(ReLoqCatalog.sampleRate(hertz: options.sampleRateHertz))
    var samples = [Int16]()
    let ok = optionsEngine.speak([.text(text, characters: spelled, prosody: ReLoqProsody())],
        language: ReLoqCatalog.languages[0], preset: ReLoqCatalog.presets[0],
        settings: options) { samples.append(contentsOf: $0) }
    check(ok && !samples.isEmpty, "provider rendered \(text)")
    return samples
}
var markOptions = ReLoqSettings()
let punctuationExample = "Hello! Testing @ here."
let originalMarks = providerSamples(punctuationExample, markOptions)
check(markOptions.punctuationMode == 0, "native punctuation by default")
markOptions.readPunctuation = true
check(markOptions.punctuationMode == 1, "first level is none")
markOptions.punctuationLevel = 4
markOptions.customPunctuation = "!@"
let bothMarks = providerSamples(punctuationExample, markOptions)
markOptions.customPunctuation = "!"
check(providerSamples(punctuationExample, markOptions) != bothMarks, "shorter punctuation list")
markOptions.readPunctuation = false
check(providerSamples(punctuationExample, markOptions) == originalMarks, "native punctuation restored")
var voiceOptions = ReLoqSettings()
let originalSpeech = providerSamples("Hello, testing.", voiceOptions)
var reedOptions = voiceOptions.voice(ReLoqCatalog.presets[0])
reedOptions.headSize = 25
reedOptions.breathiness = 65
voiceOptions.setVoice(reedOptions, for: ReLoqCatalog.presets[0])
check(providerSamples("Hello, testing.", voiceOptions) != originalSpeech, "edited Reed")
voiceOptions.sampleRateHertz = 8000
check(providerSamples("Hello, testing.", voiceOptions).count < originalSpeech.count / 2, "live rate change")
let standard = ReLoqSettings()
check(providerSamples("Hello, testing.", standard) == originalSpeech, "restore defaults")
var numbers = ReLoqSettings()
numbers.numberMode = 1
check(providerSamples("12345", numbers) == providerSamples("1 2 3 4 5", standard), "digit mode")
numbers.digitThreshold = 6
check(providerSamples("12345", numbers) == providerSamples("12345", standard), "digit threshold")
numbers.numberMode = 2
check(providerSamples("Order number 12345", numbers) == providerSamples("Order number 1 2 3 4 5", standard), "automatic identifier")
var repeats = ReLoqSettings()
repeats.smartSymbols = true
check(providerSamples(",,", repeats) == providerSamples("2 comma", standard), "count punctuation")
check(providerSamples("😀😀", repeats) == providerSamples("😀😀", standard), "emoji independent")
repeats.smartEmoji = true
check(providerSamples("😀😀", repeats) == providerSamples("2 😀", standard), "count emoji")
check(providerSamples("Hello!!!", repeats) == providerSamples("Hello!!!", standard), "sentence prosody")
check(providerSamples(",,", repeats, spelled: true) == providerSamples(",,", standard, spelled: true),
      "preserve explicit spelling")

func literalSamples(_ text: String, ignore: Bool) -> [Int16] {
    var options = ReLoqSettings()
    options.ignoreSSML = ignore
    var samples = [Int16]()
    let ok = optionsEngine.speak([.text(text, characters: false, prosody: ReLoqProsody())],
        language: ReLoqCatalog.languages[0], preset: ReLoqCatalog.presets[0],
        settings: options) { samples.append(contentsOf: $0) }
    check(ok && !samples.isEmpty, "literal SSML speech")
    return samples
}
let markedText = "Call from <say-as interpret-as='telephone'>Rahul Tomar</say-as>"
let plainCall = literalSamples("Call from Rahul Tomar", ignore: false)
check(literalSamples(markedText, ignore: true) == plainCall, "literal SSML content preserved")
check(literalSamples(markedText, ignore: false) != plainCall, "literal SSML filter resets")
var plain = 0, boosted = 0
var peak = 0
optionsEngine.speak([.text("Testing every option.", characters: false, prosody: ReLoqProsody())],
                    language: ReLoqCatalog.languages[0], preset: ReLoqCatalog.presets[1],
                    settings: ReLoqSettings()) { plain += $0.count }
check(optionsEngine.speak([.text("Testing every option.", characters: false, prosody: ReLoqProsody())],
                          language: ReLoqCatalog.languages[0], preset: ReLoqCatalog.presets[0],
                          settings: everything) { buffer in
    boosted += buffer.count
    peak = max(peak, buffer.map { abs(Int($0)) }.max() ?? 0)
} && boosted > 0, "speech with every option (\(boosted) samples)")
check(peak <= Int(Double(Int16.max) * pow(10, -1.0 / 20)) + 1, "volume gain limiter ceiling (\(peak))")

// Full SSML request, then cancellation from inside the audio callback.
let engine = ReLoqEngine(sampleRate: ReLoqCatalog.sampleRate(hertz: 22050))
var normal = 0
check(engine.speak(pieces, language: ReLoqCatalog.languages[0], preset: ReLoqCatalog.presets[0],
                   settings: ReLoqSettings()) { normal += $0.count } && normal > 6615,
      "SSML request synthesized \(normal) samples")
var cancelled = 0
let long = String(repeating: "This sentence keeps the engine busy for a while. ", count: 20)
let completed = engine.speak([.text(long, characters: false, prosody: ReLoqProsody())],
                             language: ReLoqCatalog.languages[0], preset: ReLoqCatalog.presets[0],
                             settings: ReLoqSettings()) { buffer in
    cancelled += buffer.count
    engine.cancel()
}
check(!completed && cancelled <= ReLoqEngine.bufferSamples, "cancel stops synthesis (\(cancelled) samples)")
// A second interruption arrived before the earlier request got CPU time.
let stale = engine.cancel()
let latest = engine.cancel()
var discarded = 0
let staleResult = engine.speak(pieces, language: ReLoqCatalog.languages[0],
                               preset: ReLoqCatalog.presets[0], settings: ReLoqSettings(),
                               request: stale) { discarded += $0.count }
check(!staleResult && discarded == 0, "queued cancellation produced audio")
var after = 0
check(engine.speak([.text("Again.", characters: false, prosody: ReLoqProsody())],
                   language: ReLoqCatalog.languages[0], preset: ReLoqCatalog.presets[0],
                   settings: ReLoqSettings(), request: latest) { after += $0.count } && after > 0,
      "speech after cancel")

if failures == 0 {
    print("ReLoq Apple engine smoke test passed.")
    exit(0)
}
print("ReLoq Apple engine smoke test: \(failures) failure(s).")
exit(1)
