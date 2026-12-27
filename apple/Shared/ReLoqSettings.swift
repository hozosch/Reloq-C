// Settings shared between the ReLoq C app and its speech extension. They
// follow the Android app's settings (android/java/org/reloq/tts/VoiceSettings.java).
//
// App and extension share an atomic snapshot. Only the app writes settings.
// The provider keeps its host bus format while the engine rate can change.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Foundation

/// Editable copy of one of the eight presets.
struct ReLoqVoiceSettings: Codable, Equatable {
    var gender: Int
    var headSize: Int
    var pitch: Int
    /// Use `pitchHertz` instead of the native 0...100 pitch.
    var pitchHertzMode = false
    var pitchHertz = 150
    var inflection: Int
    var roughness: Int
    var breathiness: Int
    var volume: Int

    init(_ preset: ReLoqPreset) {
        gender = Int(preset.gender)
        headSize = Int(preset.headSize)
        pitch = Int(preset.pitch)
        inflection = Int(preset.inflection)
        roughness = Int(preset.roughness)
        breathiness = Int(preset.breathiness)
        volume = Int(preset.volume)
    }

    mutating func clamp() {
        gender = min(max(gender, 0), 1)
        headSize = min(max(headSize, 0), 100)
        pitch = min(max(pitch, 0), 100)
        pitchHertz = min(max(pitchHertz, 1), 24000)
        inflection = min(max(inflection, 0), 100)
        roughness = min(max(roughness, 0), 100)
        breathiness = min(max(breathiness, 0), 100)
        volume = min(max(volume, 0), 100)
    }
}

/// One peaking filter of the advanced equalizer.
struct ReLoqEqualizerFilter: Codable, Equatable {
    var enabled = false
    /// 1...24000 Hz; filters above half the sample rate have no effect.
    var frequency: Int
    /// -12...12 dB.
    var gain = 0
    /// 10...400 percent of an octave.
    var width = 100

    mutating func clamp() {
        frequency = min(max(frequency, 1), 24000)
        gain = min(max(gain, -12), 12)
        width = min(max(width, 10), 400)
    }
}

enum ReLoqEqualizerPreset: Int, Codable, CaseIterable, Identifiable {
    case balanced, warm, bright, smooth, custom
    var id: Int { rawValue }

    var name: String {
        switch self {
        case .balanced: return "Balanced"
        case .warm: return "Warm"
        case .bright: return "Bright"
        case .smooth: return "Smooth"
        case .custom: return "Custom"
        }
    }

    /// Bass, midrange and treble in dB; nil for `custom`.
    var bands: (low: Int, mid: Int, high: Int)? {
        switch self {
        case .balanced: return (0, 0, 0)
        case .warm: return (4, 0, -1)
        case .bright: return (-1, 0, 4)
        case .smooth: return (0, -1, -4)
        case .custom: return nil
        }
    }
}

struct ReLoqSettings: Codable, Equatable {
    // MARK: Speed

    /// Follow the rate that VoiceOver or the app requests.
    var systemRate = true
    /// Multiplies the requested rate by 1.6.
    var rateBoost = false
    /// Manual speed: words per minute instead of native ECI speed.
    var speedWpmMode = true
    var manualSpeed = 55
    var manualWpm = 190

    // MARK: Pitch and volume

    /// Follow pitch changes that VoiceOver or the app requests.
    var systemPitch = true
    /// Follow volume changes that VoiceOver or the app requests.
    var systemVolume = true
    /// Additional gain steps in dB. Zero bypasses the peak limiter.
    static let volumeBoostSteps = [3, 6, 9, 12, 16]
    var volumeGainDb = 0
    /// Maximum cumulative phrase fall, 0...100; 100 is native.
    var pitchDeclination = 100

    /// Edited presets, keyed by preset name. Missing entries use the defaults.
    var voices: [String: ReLoqVoiceSettings] = [:]

    // MARK: Output

    var sampleRateHertz = 22050
    /// Reduce periodic presence from 16 kHz.
    var mellowMode = false
    /// 0 never shorten pauses, 1 only at the end, 2 always, 3 custom.
    var pauseMode = 0
    static let nativePause = 0xffff
    static let defaultPauses = Array(repeating: nativePause, count: 10)
    var nativePauseDefaults = true
    var pauseMilliseconds = Self.defaultPauses

    /// Nominal pause rule times at ECI speed 50, in ECI parameter order.
    static func pauseDefaults(for dialect: Int32) -> [Int] {
        switch dialect {
        case 0x60000: return [500, 500, 500, 500, 300, 250, 25, 25, 300, 500]
        case 0x80000: return [700, 300, 300, 700, 300, 300, 300, 300, 300, 300]
        case 0xa0000: return [600, 600, 600, 600, 110, 250, 110, 110, 110, 600]
        case 0x120000: return [400, 400, 400, 400, 150, 400, 150, 150, 150, 400]
        default: return [400, 400, 400, 400, 150, 250, 150, 150, 150, 400]
        }
    }

    func pauseValue(_ index: Int, dialect: Int32) -> Int {
        let value = pauseMilliseconds[index]
        return value == Self.nativePause ? Self.pauseDefaults(for: dialect)[index] : value
    }

    mutating func setPauseValue(_ value: Int, index: Int, dialect: Int32) {
        if pauseMilliseconds[index] != value {
            pauseMilliseconds[index] = value == Self.pauseDefaults(for: dialect)[index] ? Self.nativePause : value
        }
    }

    var readPunctuation = false
    var punctuationLevel = 0
    var customPunctuation = ""
    var punctuationMode: Int32 { readPunctuation ? Int32(1 + min(4, max(0, punctuationLevel))) : 0 }
    var readEmoji = true
    var numberMode = 0
    var digitThreshold = 5
    /// Locales that use the original 5 ms Eloquence acoustic clock.
    var originalClockLocales: Set<String> = ["es-ES", "el-GR", "an-ES", "ca-ES"]

    // MARK: Reading

    var abbreviations = true
    var phrasePrediction = false
    var originalQuestions = false
    var wordSegmentation = false
    var camelCase = false
    /// Process inline ECI commands such as `vs50 in the text.
    var processTags = false
    var ignoreSSML = false
    var smartSymbols = false
    var smartEmoji = false
    var repeatCounts: Int32 { (smartSymbols ? 1 : 0) | (smartEmoji ? 2 : 0) }

    // MARK: Equalizer

    var equalizerEnabled = false
    var equalizerPreset = ReLoqEqualizerPreset.balanced
    var customLow = 0
    var customMid = 0
    var customHigh = 0
    var filters: [ReLoqEqualizerFilter] = Self.defaultFilters

    static let defaultFilters = [125, 500, 1200, 3000, 6000].map { ReLoqEqualizerFilter(frequency: $0) }

    init() {}

    // A user-selected file must contain at least one usable ReLoq setting.
    // Keep the tolerant decoder for automatic loading of existing snapshots.
    private static let checkingBackup = CodingUserInfoKey(rawValue: "ReLoqSettingsBackup")!

    static func decodeBackup(_ data: Data) throws -> ReLoqSettings {
        let decoder = JSONDecoder()
        decoder.userInfo[checkingBackup] = true
        return try decoder.decode(Self.self, from: data)
    }

    // Decoding tolerates settings written by other versions: missing keys
    // keep their defaults.
    init(from decoder: Decoder) throws {
        self.init()
        let c = try decoder.container(keyedBy: CodingKeys.self)
        var found = false
        var invalid = false
        func read<T: Decodable>(_ key: CodingKeys, _ value: inout T) {
            guard c.contains(key) else { return }
            if let decoded = try? c.decode(T.self, forKey: key) {
                value = decoded
                found = true
            } else {
                invalid = true
            }
        }
        read(.systemRate, &systemRate)
        read(.rateBoost, &rateBoost)
        read(.speedWpmMode, &speedWpmMode)
        read(.manualSpeed, &manualSpeed)
        read(.manualWpm, &manualWpm)
        read(.systemPitch, &systemPitch)
        read(.systemVolume, &systemVolume)
        read(.volumeGainDb, &volumeGainDb)
        read(.pitchDeclination, &pitchDeclination)
        read(.voices, &voices)
        read(.sampleRateHertz, &sampleRateHertz)
        read(.mellowMode, &mellowMode)
        read(.pauseMode, &pauseMode)
        read(.pauseMilliseconds, &pauseMilliseconds)
        if !c.contains(.nativePauseDefaults) &&
            pauseMilliseconds == [800, 800, 800, 800, 300, 300, 300, 300, 300, 0] {
            pauseMilliseconds = Self.defaultPauses
        }
        read(.readPunctuation, &readPunctuation)
        read(.punctuationLevel, &punctuationLevel)
        read(.customPunctuation, &customPunctuation)
        read(.readEmoji, &readEmoji)
        read(.numberMode, &numberMode)
        read(.digitThreshold, &digitThreshold)
        read(.originalClockLocales, &originalClockLocales)
        read(.abbreviations, &abbreviations)
        read(.phrasePrediction, &phrasePrediction)
        read(.originalQuestions, &originalQuestions)
        read(.wordSegmentation, &wordSegmentation)
        read(.camelCase, &camelCase)
        read(.processTags, &processTags)
        read(.ignoreSSML, &ignoreSSML)
        read(.smartSymbols, &smartSymbols)
        read(.smartEmoji, &smartEmoji)
        read(.equalizerEnabled, &equalizerEnabled)
        read(.equalizerPreset, &equalizerPreset)
        read(.customLow, &customLow)
        read(.customMid, &customMid)
        read(.customHigh, &customHigh)
        read(.filters, &filters)
        if decoder.userInfo[Self.checkingBackup] as? Bool == true && (!found || invalid) {
            throw ReLoqSettingsBackup.Failure.invalidSettings
        }
        clamp()
    }

    mutating func clamp() {
        manualSpeed = min(max(manualSpeed, 0), 250)
        manualWpm = min(max(manualWpm, 1), 6000)
        volumeGainDb = Self.volumeBoostSteps.last(where: { $0 <= volumeGainDb }) ?? 0
        pitchDeclination = min(max(pitchDeclination, 0), 100)
        sampleRateHertz = ReLoqCatalog.sampleRate(hertz: sampleRateHertz).hertz
        pauseMode = min(max(pauseMode, 0), 3)
        if pauseMilliseconds.count != Self.defaultPauses.count {
            pauseMilliseconds = Self.defaultPauses
        }
        pauseMilliseconds = pauseMilliseconds.map {
            $0 == Self.nativePause ? $0 : min(max($0, 0), 5000)
        }
        punctuationLevel = min(max(punctuationLevel, 0), 4)
        customPunctuation = String(customPunctuation.unicodeScalars.prefix(128))
        numberMode = min(max(numberMode, 0), 2)
        digitThreshold = min(max(digitThreshold, 1), 20)
        customLow = min(max(customLow, -12), 12)
        customMid = min(max(customMid, -12), 12)
        customHigh = min(max(customHigh, -12), 12)
        if filters.count != Self.defaultFilters.count {
            filters = Self.defaultFilters
        }
        for index in filters.indices { filters[index].clamp() }
        for key in Array(voices.keys) {
            if ReLoqCatalog.presets.contains(where: { $0.name == key }) {
                voices[key]?.clamp()
            } else {
                voices[key] = nil
            }
        }
    }

    func voice(_ preset: ReLoqPreset) -> ReLoqVoiceSettings {
        voices[preset.name] ?? ReLoqVoiceSettings(preset)
    }

    mutating func setVoice(_ voice: ReLoqVoiceSettings, for preset: ReLoqPreset) {
        voices[preset.name] = voice == ReLoqVoiceSettings(preset) ? nil : voice
    }

    /// Bass, midrange and treble in dB that the engine should apply.
    var equalizerBands: (low: Int, mid: Int, high: Int) {
        guard equalizerEnabled else { return (0, 0, 0) }
        return equalizerPreset.bands ?? (low: customLow, mid: customMid, high: customHigh)
    }

    func usesOriginalClock(_ language: ReLoqLanguage) -> Bool {
        originalClockLocales.contains(language.locale)
    }

    // MARK: Storage

    #if os(iOS)
    static var storage: ReLoqSettingsStorage { ReLoqSettingsStorage.live() }
    #else
    static let storage = ReLoqSettingsStorage.live()
    #endif
    static var appGroup: String? { storage.group }

    static func load() -> ReLoqSettings {
        storage.load()
    }

    @discardableResult
    func save() -> Bool {
        Self.storage.save(self)
    }

    /// Readable JSON for settings export.
    func exported() throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        return try encoder.encode(self)
    }

    static func imported(_ data: Data) throws -> ReLoqSettings {
        try JSONDecoder().decode(ReLoqSettings.self, from: data)
    }
}
