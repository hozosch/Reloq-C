// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit

enum DictionaryFailure: String, LocalizedError {
    case storage = "The shared App Group is unavailable. Check the signing and App Group settings."
    case busy = "Another dictionary change is in progress."
    case invalid = "Invalid ECI dictionary. Use tab-separated entries in the language's native encoding."
    case size = "A dictionary exceeds the 8 MiB limit."
    case remote = "Cannot retrieve the complete dictionary set from GitHub."
    case verification = "The downloaded files do not match the requested Git revision."
    case load = "The speech engine could not load these dictionaries."
    var errorDescription: String? { rawValue }
}

private extension DictionarySnapshot.Source {
    var repository: String {
        self == .alternative ? "Mohamed00/AltIBMTTSDictionaries" : "eigencrow/IBMTTSDictionaries"
    }
    var files: [String: String] {
        if self == .alternative {
            return ["ENUmain.dic": "enumain.dic", "ENURoot.dic": "enuroot.dic", "ESPmain.dic": "espmain.dic"]
        }
        let names = ["DEUmain.dic", "DEURoot.dic", "DEUabbr.dic", "ENUmain.dic",
                     "ENURoot.dic", "ENUabbr.dic", "LICENSE.md"]
        return Dictionary(uniqueKeysWithValues: names.map { ($0, $0) })
    }
}

/// All requests use fixed repositories. Only the app has outgoing network access.
struct DictionaryRelease: Codable {
    struct Blob: Codable { let sha: String; let size: Int }
    struct Branch: Decodable { struct Commit: Decodable { let sha: String }; let commit: Commit }
    struct Tree: Decodable {
        struct Item: Decodable { let path, type, sha: String; let size: Int? }
        let truncated: Bool
        let tree: [Item]
    }
    let repository, branch, commit: String
    let files: [String: Blob]
    static let limit = 8 * 1024 * 1024

    static func validSHA(_ value: String) -> Bool {
        value.utf8.count == 40 && value.utf8.allSatisfy { (48...57).contains($0) || (97...102).contains($0) }
    }

    static func read(_ url: URL, maxBytes: Int = limit) throws -> Data {
        let handle = try FileHandle(forReadingFrom: url)
        defer { try? handle.close() }
        var result = Data()
        while let block = try handle.read(upToCount: 65536), !block.isEmpty {
            guard block.count <= maxBytes - result.count else { throw DictionaryFailure.size }
            result.append(block)
        }
        return result
    }

    static func download(_ address: String, _ maximum: Int) async throws -> Data {
        guard let url = URL(string: address) else { throw DictionaryFailure.remote }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        request.setValue("ReLoq-C-dictionaries", forHTTPHeaderField: "User-Agent")
        let (stream, response) = try await URLSession.shared.bytes(for: request)
        guard (response as? HTTPURLResponse)?.statusCode == 200,
              response.url?.scheme == "https", response.url?.host == url.host,
              response.expectedContentLength <= maximum else { throw DictionaryFailure.remote }
        var data = Data()
        for try await byte in stream {
            if data.count >= maximum { throw DictionaryFailure.size }
            data.append(byte)
        }
        return data
    }

    func verify(_ data: Data, named name: String) throws {
        guard let info = files[name], info.size == data.count, data.count <= Self.limit else {
            throw DictionaryFailure.verification
        }
        var sha = Insecure.SHA1()
        sha.update(data: Data("blob \(data.count)\0".utf8))
        sha.update(data: data)
        let actual = sha.finalize().map { String(format: "%02x", $0) }.joined()
        guard actual == info.sha else { throw DictionaryFailure.verification }
    }

    typealias Fetch = (String, Int) async throws -> Data
    static func fetch(_ source: DictionarySnapshot.Source, into directory: URL,
                      get: Fetch = download) async throws {
        let api = "https://api.github.com/repos/" + source.repository
        let head = try await get(api + "/branches/master", 1024 * 1024)
        let revision = try JSONDecoder().decode(Branch.self, from: head).commit.sha
        guard validSHA(revision) else { throw DictionaryFailure.verification }
        let json = try await get(api + "/git/trees/" + revision, 2 * 1024 * 1024)
        let response = try JSONDecoder().decode(Tree.self, from: json)
        guard !response.truncated else { throw DictionaryFailure.remote }
        var files: [String: Blob] = [:]
        for (name, remote) in source.files {
            guard let item = response.tree.first(where: { $0.path == remote && $0.type == "blob" }),
                  validSHA(item.sha), let size = item.size, (0...limit).contains(size) else {
                throw DictionaryFailure.verification
            }
            files[name] = Blob(sha: item.sha, size: size)
        }
        let release = Self(repository: source.repository, branch: "master", commit: revision, files: files)
        let raw = "https://raw.githubusercontent.com/\(source.repository)/\(revision)/"
        for (name, remote) in source.files {
            let bytes = try await get(raw + remote, limit)
            try release.verify(bytes, named: name)
            try bytes.write(to: directory.appendingPathComponent(name))
        }
        try JSONEncoder().encode(release).write(to: directory.appendingPathComponent("manifest.json"))
    }

    static func load(_ source: DictionarySnapshot.Source, at folder: URL) throws -> (String, [String: Data]) {
        let data = try read(folder.appendingPathComponent("manifest.json"), maxBytes: 1024 * 1024)
        let manifest = try JSONDecoder().decode(Self.self, from: data)
        guard manifest.repository.lowercased() == source.repository.lowercased(),
              manifest.branch == "master", validSHA(manifest.commit),
              Set(manifest.files.keys) == Set(source.files.keys) else { throw DictionaryFailure.verification }
        var result: [String: Data] = [:]
        for name in source.files.keys {
            let bytes = try read(folder.appendingPathComponent(name))
            try manifest.verify(bytes, named: name)
            if name.hasSuffix(".dic") { result[name] = bytes }
        }
        return (manifest.commit, result)
    }
}

/// Merge by native key bytes. Only German root entries ignore case.
/// Personal entries override the corresponding community entries.
struct DictionaryVolume {
    var entries: [Data: (Data, Data)] = [:]
    static func trim(_ data: Data.SubSequence) -> Data {
        var slice = data
        func space(_ b: UInt8) -> Bool { b == 32 || (9...13).contains(b) }
        while let b = slice.first, space(b) { slice = slice.dropFirst() }
        while let b = slice.last, space(b) { slice = slice.dropLast() }
        return Data(slice)
    }

    static func alternative(_ input: Data) -> Data {
        guard var text = String(data: input, encoding: .utf8) else { return input }
        if text.first == "\u{feff}" { text.removeFirst() }
        var result = Data()
        for row in text.components(separatedBy: .newlines) where !row.isEmpty {
            if let bytes = row.data(using: .windowsCP1252) ??
                row.folding(options: .diacriticInsensitive, locale: nil).data(using: .windowsCP1252) {
                result.append(bytes)
                result.append(10)
            }
        }
        return result
    }

    mutating func add(_ input: Data, name: String, personal: Bool, context: inout Set<String>) throws {
        guard input.count <= DictionaryRelease.limit, !input.contains(0) else { throw DictionaryFailure.invalid }
        var found = false
        let prefix = String(name.prefix(3))
        for line in input.split(whereSeparator: { $0 == 10 || $0 == 13 }) {
            guard let tab = line.firstIndex(of: 9) else { continue }
            let key = Self.trim(line[..<tab]), value = Self.trim(line[(tab+1)...])
            if key.isEmpty || value.isEmpty { continue }
            guard key.count <= 128, value.count <= 512 else { throw DictionaryFailure.invalid }
            let identity = name == "DEURoot.dic" ? Data(key.map { b -> UInt8 in
                ((65...90).contains(b) || ((192...222).contains(b) && b != 215)) ? b + 32 : b
            }) : key
            entries[identity] = (key, value)
            found = true
            if personal && (prefix == "ENU" || prefix == "ENG") && key.count == 2 &&
                key.allSatisfy({ (65...90).contains($0) || (97...122).contains($0) }) {
                context.insert("P=\(prefix):" + String(decoding: key, as: UTF8.self).uppercased() + "\n")
            }
        }
        if personal && !found { throw DictionaryFailure.invalid }
    }

    func data() throws -> Data {
        var result = Data()
        for (key, value) in entries.values.sorted(by: { $0.0.lexicographicallyPrecedes($1.0) }) {
            result.append(key)
            result.append(9)
            result.append(value)
            result.append(10)
            if result.count > DictionaryRelease.limit { throw DictionaryFailure.size }
        }
        return result
    }
}

actor DictionaryStore {
    static let shared = DictionaryStore()
    typealias Source = DictionarySnapshot.Source
    private let root, bundle: URL?
    private var busy = false
    init(root: URL? = DictionarySnapshot.sharedRoot,
         bundle: URL? = Bundle.main.url(forResource: "community", withExtension: nil)) {
        self.root = root
        self.bundle = bundle
    }

    func current() throws -> DictionarySnapshot {
        guard let root else { throw DictionaryFailure.storage }
        do { return try DictionarySnapshot.read(root) }
        catch CocoaError.fileReadNoSuchFile { return DictionarySnapshot() }
    }

    /// Build and validate an unpublished generation. The app is the only
    /// writer. Readers may still be opening the previous generation.
    func apply(source requested: Source? = nil, update: Bool = false,
               personalName: String? = nil, file: URL? = nil,
               get: DictionaryRelease.Fetch = DictionaryRelease.download) async throws -> DictionarySnapshot {
        guard let root else { throw DictionaryFailure.storage }
        guard !busy else { throw DictionaryFailure.busy }
        busy = true
        defer { busy = false }
        let previous = try current()
        let old = previous.directory(root)
        let fm = FileManager.default
        var state = DictionarySnapshot()
        state.source = requested ?? previous.source
        let folder = state.directory(root)
        try fm.createDirectory(at: folder, withIntermediateDirectories: true)
        var published = false
        defer { if !published { try? fm.removeItem(at: folder) } }

        // Retain both verified downloads and the original personal files,
        // so switching sources and disabling updates work offline too.
        for item in ["community", "alternative", "personal"] {
            let from = old.appendingPathComponent(item)
            if fm.fileExists(atPath: from.path) {
                try fm.copyItem(at: from, to: folder.appendingPathComponent(item))
            }
        }
        let personal = folder.appendingPathComponent("personal")
        state.personal = previous.personal
        if let name = personalName {
            guard DictionarySnapshot.names.contains(name) else { throw DictionaryFailure.invalid }
            let target = personal.appendingPathComponent(name)
            if let file {
                let scoped = file.startAccessingSecurityScopedResource()
                defer { if scoped { file.stopAccessingSecurityScopedResource() } }
                let bytes = try DictionaryRelease.read(file)
                try fm.createDirectory(at: personal, withIntermediateDirectories: true)
                try bytes.write(to: target, options: .atomic)
                if !state.personal.contains(name) { state.personal.append(name) }
                state.personal.sort()
            } else {
                try fm.removeItem(at: target)
                state.personal.removeAll { $0 == name }
            }
        }

        var base: [String: Data] = [:]
        if state.source != .off {
            let cache = folder.appendingPathComponent(state.source.rawValue)
            let exists = fm.fileExists(atPath: cache.path)
            if update || (!exists && state.source == .alternative) {
                if exists { try fm.removeItem(at: cache) }
                try fm.createDirectory(at: cache, withIntermediateDirectories: true)
                try await DictionaryRelease.fetch(state.source, into: cache, get: get)
            }
            guard let source = fm.fileExists(atPath: cache.path) ? cache : bundle else {
                throw DictionaryFailure.storage
            }
            (state.revision, base) = try DictionaryRelease.load(state.source, at: source)
        }
        var context = Set<String>()
        state.volumes = Set(base.keys).union(state.personal).sorted()
        for name in state.volumes {
            let bytes: Data
            if !state.personal.contains(name), state.source == .community, let original = base[name] {
                bytes = original
            } else {
                var volume = DictionaryVolume()
                if let original = base[name] {
                    let data = state.source == .alternative ? DictionaryVolume.alternative(original) : original
                    try volume.add(data, name: name, personal: false, context: &context)
                }
                if state.personal.contains(name) {
                    let input = try DictionaryRelease.read(personal.appendingPathComponent(name))
                    try volume.add(input, name: name, personal: true, context: &context)
                }
                bytes = try volume.data()
            }
            try bytes.write(to: folder.appendingPathComponent(name))
        }
        let marker = "RELOQ-CONTEXT-1\nC=\(state.source == .off ? 0 : 1)\n" + context.sorted().joined()
        try Data(marker.utf8).write(to: folder.appendingPathComponent(".reloq-context-origin"))
        for (dialect, prefix) in DictionarySnapshot.prefixes where state.volumes.contains(where: { $0.hasPrefix(prefix) }) {
            guard let handle = eciNewEx(dialect) else { throw DictionaryFailure.load }
            defer { _ = eciDelete(handle) }
            guard folder.path.withCString({ eciSetDictionaryPath(handle, $0) }) != 0 else {
                throw DictionaryFailure.load
            }
        }
        try Task.checkCancellation()
        try JSONEncoder().encode(state).write(to: root.appendingPathComponent("current.json"), options: .atomic)
        published = true
        // Leave the previous directory available to readers crossing the switch.
        for entry in (try? fm.contentsOfDirectory(at: root, includingPropertiesForKeys: nil)) ?? [] {
            if let id = UUID(uuidString: entry.lastPathComponent), id != state.id && id != previous.id {
                try? fm.removeItem(at: entry)
            }
        }
        return state
    }
}
