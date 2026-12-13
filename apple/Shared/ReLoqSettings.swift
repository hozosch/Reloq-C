// Settings shared between the ReLoq C app and its speech extension.
//
// The app writes them through the App Group named by the ReLoqAppGroup
// Info.plist key; the extension reads them for every request. The output
// sample rate is fixed per Audio Unit instance, so a changed rate applies
// once the system loads the voice again.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Foundation

struct ReLoqSettings: Equatable {
    /// Native ECI speed (0...250) used when the client asks for its normal rate.
    var speed: Int = 50
    /// Added to each preset's native pitch (-50...50).
    var pitchOffset: Int = 0
    /// Native volume (0...100).
    var volume: Int = 100
    var sampleRateHertz: Int = 22050
    var abbreviations: Bool = true
    var phrasePrediction: Bool = false
    /// 0 never shorten pauses, 1 only at the end, 2 always.
    var pauseMode: Int = 0
    var wordSegmentation: Bool = false
    var camelCase: Bool = false
    var originalQuestions: Bool = false
    /// Maximum cumulative phrase fall, 0...100; 100 is native.
    var pitchDeclination: Int = 100

    private enum Key {
        static let speed = "speed"
        static let pitchOffset = "pitchOffset"
        static let volume = "volume"
        static let sampleRate = "sampleRate"
        static let abbreviations = "abbreviations"
        static let phrasePrediction = "phrasePrediction"
        static let pauseMode = "pauseMode"
        static let wordSegmentation = "wordSegmentation"
        static let camelCase = "camelCase"
        static let originalQuestions = "originalQuestions"
        static let pitchDeclination = "pitchDeclination"
    }

    static var appGroup: String? {
        guard let group = Bundle.main.object(forInfoDictionaryKey: "ReLoqAppGroup") as? String,
              !group.isEmpty, !group.contains("$(") else { return nil }
        return group
    }

    static var defaults: UserDefaults {
        if let group = appGroup, let shared = UserDefaults(suiteName: group) {
            return shared
        }
        return .standard
    }

    static func load() -> ReLoqSettings {
        let store = defaults
        var settings = ReLoqSettings()
        func int(_ key: String, _ range: ClosedRange<Int>, _ fallback: Int) -> Int {
            guard store.object(forKey: key) != nil else { return fallback }
            return min(max(store.integer(forKey: key), range.lowerBound), range.upperBound)
        }
        func bool(_ key: String, _ fallback: Bool) -> Bool {
            store.object(forKey: key) == nil ? fallback : store.bool(forKey: key)
        }
        settings.speed = int(Key.speed, 0...250, settings.speed)
        settings.pitchOffset = int(Key.pitchOffset, -50...50, settings.pitchOffset)
        settings.volume = int(Key.volume, 0...100, settings.volume)
        settings.sampleRateHertz = ReLoqCatalog.sampleRate(
            hertz: int(Key.sampleRate, 8000...48000, settings.sampleRateHertz)).hertz
        settings.abbreviations = bool(Key.abbreviations, settings.abbreviations)
        settings.phrasePrediction = bool(Key.phrasePrediction, settings.phrasePrediction)
        settings.pauseMode = int(Key.pauseMode, 0...2, settings.pauseMode)
        settings.wordSegmentation = bool(Key.wordSegmentation, settings.wordSegmentation)
        settings.camelCase = bool(Key.camelCase, settings.camelCase)
        settings.originalQuestions = bool(Key.originalQuestions, settings.originalQuestions)
        settings.pitchDeclination = int(Key.pitchDeclination, 0...100, settings.pitchDeclination)
        return settings
    }

    func save() {
        let store = Self.defaults
        store.set(speed, forKey: Key.speed)
        store.set(pitchOffset, forKey: Key.pitchOffset)
        store.set(volume, forKey: Key.volume)
        store.set(sampleRateHertz, forKey: Key.sampleRate)
        store.set(abbreviations, forKey: Key.abbreviations)
        store.set(phrasePrediction, forKey: Key.phrasePrediction)
        store.set(pauseMode, forKey: Key.pauseMode)
        store.set(wordSegmentation, forKey: Key.wordSegmentation)
        store.set(camelCase, forKey: Key.camelCase)
        store.set(originalQuestions, forKey: Key.originalQuestions)
        store.set(pitchDeclination, forKey: Key.pitchDeclination)
    }
}
