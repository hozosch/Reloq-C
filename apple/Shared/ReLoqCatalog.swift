// Languages, voice presets and output rates offered by the Apple build.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Foundation

struct ReLoqLanguage: Hashable, Identifiable {
    /// ECI language dialect passed to eciNewEx.
    let dialect: Int32
    /// BCP 47 tag reported to the system.
    let locale: String
    let name: String
    /// Test sentence for the app's speech test.
    let sample: String
    var id: String { locale }
}

/// The NVDA add-on's eight shared presets (nvda/_reloq_languages.py).
struct ReLoqPreset: Hashable, Identifiable {
    let name: String
    let gender: Int32
    let headSize: Int32
    let pitch: Int32
    let inflection: Int32
    let roughness: Int32
    let breathiness: Int32
    let volume: Int32
    var id: String { name }
}

struct ReLoqSampleRate: Hashable, Identifiable {
    let hertz: Int
    /// ECI sample-rate code as the NVDA add-on numbers them.
    let code: Int32
    var id: Int { hertz }
}

enum ReLoqCatalog {
    static let languages: [ReLoqLanguage] = [
        .init(dialect: 0x0001_0000, locale: "en-US", name: "American English", sample: "Hello, this is ReLoq C speaking."),
        .init(dialect: 0x0001_0001, locale: "en-GB", name: "British English", sample: "Hello, this is ReLoq C speaking."),
        .init(dialect: 0x0002_0000, locale: "es-ES", name: "Castilian Spanish", sample: "Hola, soy ReLoq C."),
        .init(dialect: 0x0002_0001, locale: "es-MX", name: "Latin American Spanish", sample: "Hola, soy ReLoq C."),
        .init(dialect: 0x0003_0000, locale: "fr-FR", name: "French", sample: "Bonjour, ici ReLoq C."),
        .init(dialect: 0x0003_0001, locale: "fr-CA", name: "French Canadian", sample: "Bonjour, ici ReLoq C."),
        .init(dialect: 0x0004_0000, locale: "de-DE", name: "German", sample: "Hallo, hier spricht ReLoq C."),
        .init(dialect: 0x0005_0000, locale: "it-IT", name: "Italian", sample: "Ciao, sono ReLoq C."),
        .init(dialect: 0x0006_0000, locale: "zh-CN", name: "Mandarin Chinese", sample: "你好，我是 ReLoq C。"),
        .init(dialect: 0x0006_0001, locale: "zh-TW", name: "Taiwanese Mandarin", sample: "你好，我是 ReLoq C。"),
        .init(dialect: 0x0007_0000, locale: "pt-BR", name: "Brazilian Portuguese", sample: "Olá, aqui fala o ReLoq C."),
        .init(dialect: 0x0008_0000, locale: "ja-JP", name: "Japanese", sample: "こんにちは、ReLoq C です。"),
        .init(dialect: 0x0009_0000, locale: "fi-FI", name: "Finnish", sample: "Hei, tässä puhuu ReLoq C."),
        .init(dialect: 0x000a_0000, locale: "ko-KR", name: "Korean", sample: "안녕하세요, ReLoq C입니다."),
        .init(dialect: 0x0012_0000, locale: "el-GR", name: "Greek", sample: "Γεια σας, εδώ ReLoq C."),
        .init(dialect: 0x0013_0000, locale: "an-ES", name: "Aragonese", sample: "Ola, soi ReLoq C."),
        .init(dialect: 0x0014_0000, locale: "ca-ES", name: "Catalan (Central)", sample: "Bon dia. Aquesta és una prova de veu en català central."),
    ]

    static let presets: [ReLoqPreset] = [
        .init(name: "Reed", gender: 0, headSize: 50, pitch: 65, inflection: 30, roughness: 0, breathiness: 0, volume: 100),
        .init(name: "Shelly", gender: 1, headSize: 50, pitch: 81, inflection: 30, roughness: 0, breathiness: 50, volume: 100),
        .init(name: "Bobby", gender: 1, headSize: 22, pitch: 93, inflection: 35, roughness: 0, breathiness: 0, volume: 100),
        .init(name: "Rocko", gender: 0, headSize: 86, pitch: 56, inflection: 47, roughness: 0, breathiness: 0, volume: 100),
        .init(name: "Glen", gender: 0, headSize: 50, pitch: 69, inflection: 34, roughness: 0, breathiness: 0, volume: 100),
        .init(name: "Sandy", gender: 1, headSize: 56, pitch: 89, inflection: 35, roughness: 0, breathiness: 40, volume: 100),
        .init(name: "Grandma", gender: 1, headSize: 45, pitch: 68, inflection: 30, roughness: 3, breathiness: 40, volume: 100),
        .init(name: "Grandpa", gender: 0, headSize: 30, pitch: 61, inflection: 44, roughness: 18, breathiness: 20, volume: 100),
    ]

    static let sampleRates: [ReLoqSampleRate] = [
        .init(hertz: 8000, code: 0), .init(hertz: 11025, code: 1),
        .init(hertz: 16000, code: 3), .init(hertz: 22050, code: 2),
        .init(hertz: 32000, code: 4), .init(hertz: 44100, code: 5),
        .init(hertz: 48000, code: 6),
    ]

    /// The device's language when ReLoq offers it, otherwise American English.
    static var defaultLanguage: ReLoqLanguage {
        let locale = Locale.current
        let code = locale.language.languageCode?.identifier ?? "en"
        let region = locale.region?.identifier ?? ""
        return languages.first { $0.locale == "\(code)-\(region)" }
            ?? languages.first { $0.locale.hasPrefix(code + "-") }
            ?? languages[0]
    }

    static let identifierPrefix = "org.reloq.tts.voice."

    /// Stable identifier for one language and preset, e.g.
    /// `org.reloq.tts.voice.en-US.Reed`.
    static func voiceIdentifier(_ language: ReLoqLanguage, _ preset: ReLoqPreset) -> String {
        identifierPrefix + language.locale + "." + preset.name
    }

    static func voiceName(_ language: ReLoqLanguage, _ preset: ReLoqPreset) -> String {
        "ReLoq \(preset.name) (\(language.name))"
    }

    /// Resolves an identifier produced by `voiceIdentifier`. Unknown or
    /// missing identifiers fall back to the language part, then to
    /// American English Reed.
    static func resolve(voiceIdentifier identifier: String?) -> (ReLoqLanguage, ReLoqPreset) {
        var language = languages[0]
        var preset = presets[0]
        guard let identifier, identifier.hasPrefix(identifierPrefix) else {
            return (language, preset)
        }
        let rest = identifier.dropFirst(identifierPrefix.count)
        let parts = rest.split(separator: ".", maxSplits: 1).map(String.init)
        if let first = parts.first, let match = languages.first(where: { $0.locale == first }) {
            language = match
        }
        if parts.count > 1, let match = presets.first(where: { $0.name == parts[1] }) {
            preset = match
        }
        return (language, preset)
    }

    static func sampleRate(hertz: Int) -> ReLoqSampleRate {
        sampleRates.first(where: { $0.hertz == hertz }) ?? sampleRates[3]
    }
}
