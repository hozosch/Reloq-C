// Reduces the SSML that iOS and macOS send to a speech provider to text
// pieces with relative prosody and explicit pauses.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Foundation
#if canImport(FoundationXML)
import FoundationXML
#endif

/// Multipliers relative to the voice's configured values; 1 is unchanged.
struct ReLoqProsody: Equatable {
    var rate: Double = 1
    var pitch: Double = 1
    var volume: Double = 1
}

enum ReLoqSpeechPiece: Equatable {
    /// `characters` asks the engine to name each character.
    case text(String, characters: Bool, prosody: ReLoqProsody)
    case pause(seconds: Double)
}

final class ReLoqSSMLReader: NSObject, XMLParserDelegate {
    private var pieces: [ReLoqSpeechPiece] = []
    private var prosody: [ReLoqProsody] = [ReLoqProsody()]
    /// One entry per open element: whether it changed `prosody`.
    private var pushed: [Bool] = []
    private var characterDepth = 0
    /// One entry per open `say-as`: whether it requested spelling.
    private var characterFlags: [Bool] = []
    /// Text inside `sub` is replaced by its alias.
    private var skipDepth = 0
    private static let characterKinds: Set<String> = [
        "characters", "spell-out", "letters", "verbatim", "tts:char",
    ]

    /// Parses `ssml`. Input that is not well-formed XML is read as plain
    /// text after removing anything that looks like markup.
    static func pieces(from ssml: String) -> [ReLoqSpeechPiece] {
        let trimmed = ssml.trimmingCharacters(in: .whitespacesAndNewlines)
        if trimmed.hasPrefix("<"), let data = trimmed.data(using: .utf8) {
            let reader = ReLoqSSMLReader()
            let parser = XMLParser(data: data)
            parser.delegate = reader
            parser.shouldProcessNamespaces = true
            if parser.parse() {
                return reader.pieces
            }
        }
        let plain = trimmed.replacingOccurrences(of: "<[^>]*>", with: " ", options: .regularExpression)
        let text = decodeEntities(plain)
        return text.isEmpty ? [] : [.text(text, characters: false, prosody: ReLoqProsody())]
    }

    private static func decodeEntities(_ text: String) -> String {
        text.replacingOccurrences(of: "&lt;", with: "<")
            .replacingOccurrences(of: "&gt;", with: ">")
            .replacingOccurrences(of: "&quot;", with: "\"")
            .replacingOccurrences(of: "&apos;", with: "'")
            .replacingOccurrences(of: "&amp;", with: "&")
    }

    // MARK: XMLParserDelegate

    func parser(_ parser: XMLParser, didStartElement elementName: String,
                namespaceURI: String?, qualifiedName: String?,
                attributes: [String: String] = [:]) {
        let name = elementName.lowercased()
        var changed = false
        switch name {
        case "prosody":
            var next = prosody.last ?? ReLoqProsody()
            if let value = attributes["rate"], let factor = Self.rateFactor(value) {
                next.rate *= factor
            }
            if let value = attributes["pitch"], let factor = Self.pitchFactor(value) {
                next.pitch *= factor
            }
            if let value = attributes["volume"], let factor = Self.volumeFactor(value) {
                next.volume *= factor
            }
            prosody.append(next)
            changed = true
        case "say-as":
            let kind = (attributes["interpret-as"] ?? "").lowercased()
            let spelled = Self.characterKinds.contains(kind)
            characterFlags.append(spelled)
            if spelled {
                characterDepth += 1
            }
        case "break":
            appendPause(attributes)
        case "sub":
            if let alias = attributes["alias"] {
                appendText(alias)
            }
            skipDepth += 1
        case "p", "s":
            appendText(" ")
        default:
            break
        }
        pushed.append(changed)
    }

    func parser(_ parser: XMLParser, didEndElement elementName: String,
                namespaceURI: String?, qualifiedName: String?) {
        let name = elementName.lowercased()
        if let changed = pushed.popLast(), changed, prosody.count > 1 {
            prosody.removeLast()
        }
        switch name {
        case "say-as":
            if characterFlags.popLast() == true {
                characterDepth = max(0, characterDepth - 1)
            }
        case "sub":
            skipDepth = max(0, skipDepth - 1)
        case "p", "s":
            appendText(" ")
        default:
            break
        }
    }

    func parser(_ parser: XMLParser, foundCharacters string: String) {
        if skipDepth == 0 {
            appendText(string)
        }
    }

    func parser(_ parser: XMLParser, foundCDATA CDATABlock: Data) {
        if skipDepth == 0, let string = String(data: CDATABlock, encoding: .utf8) {
            appendText(string)
        }
    }

    // MARK: Pieces

    private func appendText(_ string: String) {
        guard !string.isEmpty else { return }
        let characters = characterDepth > 0
        let current = prosody.last ?? ReLoqProsody()
        if case let .text(previous, previousCharacters, previousProsody)? = pieces.last,
           previousCharacters == characters, previousProsody == current {
            pieces[pieces.count - 1] = .text(previous + string, characters: characters, prosody: current)
        } else {
            pieces.append(.text(string, characters: characters, prosody: current))
        }
    }

    private func appendPause(_ attributes: [String: String]) {
        var seconds: Double
        switch (attributes["strength"] ?? "").lowercased() {
        case "none": seconds = 0
        case "x-weak": seconds = 0.05
        case "weak": seconds = 0.1
        case "strong": seconds = 0.4
        case "x-strong": seconds = 0.7
        default: seconds = 0.25
        }
        if let time = attributes["time"]?.trimmingCharacters(in: .whitespaces).lowercased() {
            if time.hasSuffix("ms"), let value = Double(time.dropLast(2)) {
                seconds = value / 1000
            } else if time.hasSuffix("s"), let value = Double(time.dropLast()) {
                seconds = value
            }
        }
        seconds = min(max(seconds, 0), 10)
        if seconds > 0 {
            pieces.append(.pause(seconds: seconds))
        }
    }

    // MARK: Attribute values

    /// Reads "150%", "+20%", "-10%" or a bare multiplier such as "1.5".
    private static func relative(_ value: String) -> Double? {
        var text = value.trimmingCharacters(in: .whitespaces)
        if text.hasSuffix("%") {
            text.removeLast()
            guard let number = Double(text) else { return nil }
            if value.hasPrefix("+") || value.hasPrefix("-") {
                return max(0, 1 + number / 100)
            }
            return max(0, number / 100)
        }
        if let number = Double(text), !text.hasPrefix("+"), !text.hasPrefix("-") {
            return max(0, number)
        }
        return nil
    }

    static func rateFactor(_ value: String) -> Double? {
        switch value.lowercased() {
        case "x-slow": return 0.5
        case "slow": return 0.75
        case "medium", "default": return 1
        case "fast": return 1.5
        case "x-fast": return 2
        default: return relative(value)
        }
    }

    static func pitchFactor(_ value: String) -> Double? {
        switch value.lowercased() {
        case "x-low": return 0.7
        case "medium", "default": return 1
        #if os(iOS)
        case "low": return 0.8
        case "high": return 1.2
        #else
        case "low": return 0.85
        case "high": return 1.15
        #endif
        case "x-high": return 1.3
        default:
            // Absolute hertz and semitone values have no stable mapping to
            // the preset's native pitch scale; only relative forms are used.
            if value.lowercased().hasSuffix("hz") || value.lowercased().hasSuffix("st") {
                return nil
            }
            return relative(value)
        }
    }

    static func volumeFactor(_ value: String) -> Double? {
        let lower = value.lowercased().trimmingCharacters(in: .whitespaces)
        switch lower {
        case "silent": return 0
        case "x-soft": return 0.25
        case "soft": return 0.5
        case "medium", "default": return 1
        case "loud": return 1.25
        case "x-loud": return 1.5
        default:
            if lower.hasSuffix("db"), let decibels = Double(lower.dropLast(2)) {
                return pow(10, decibels / 20)
            }
            if lower.hasSuffix("%") || lower.hasPrefix("+") || lower.hasPrefix("-") {
                return relative(lower)
            }
            // SSML 1.0 numeric volume uses 0...100 with 100 as loudest.
            if let number = Double(lower) {
                return max(0, min(number, 100)) / 100
            }
            return nil
        }
    }
}
