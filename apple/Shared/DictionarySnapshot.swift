// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// Only this small pointer changes while the extension is reading. All volume
/// paths are derived locally, never from downloaded or imported filenames.
struct DictionarySnapshot: Codable, Equatable {
    enum Source: String, Codable {
        case off, community, alternative
    }
    var id = UUID()
    var source: Source = .off
    var revision = ""
    var personal: [String] = []
    var volumes: [String] = []

    static let prefixes: [Int32: String] = [
        0x10000: "ENU", 0x10001: "ENG", 0x20000: "ESP", 0x20001: "ESM",
        0x30000: "FRA", 0x30001: "FRC", 0x40000: "DEU", 0x50000: "ITA",
        0x60000: "CHS", 0x60001: "CHT", 0x70000: "PTB", 0x80000: "JPN",
        0x90000: "FIN", 0xa0000: "KOR", 0x120000: "ELL", 0x130000: "ARA", 0x140000: "CAT"
    ]
    static let suffixes = ["main", "Root", "abbr"]
    static let names = Set(prefixes.values.flatMap { prefix in
        suffixes.map { prefix + $0 + ".dic" }
    })

    static var sharedRoot: URL? {
        #if os(macOS) || os(iOS)
        guard let group = ReLoqSettings.appGroup else { return nil }
        return FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: group)?
            .appendingPathComponent("Library/Application Support/ReLoqDictionaries", isDirectory: true)
        #else
        return nil
        #endif
    }

    static func read(_ root: URL) throws -> Self {
        let data = try Data(contentsOf: root.appendingPathComponent("current.json"))
        let value = try JSONDecoder().decode(Self.self, from: data)
        guard Set(value.volumes).isSubset(of: names),
              Set(value.personal).isSubset(of: Set(value.volumes)) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        return value
    }

    func directory(_ root: URL) -> URL {
        root.appendingPathComponent(id.uuidString, isDirectory: true)
    }
}
