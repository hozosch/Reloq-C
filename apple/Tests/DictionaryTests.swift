// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit

@main
struct DictionaryTests {
    static func main() async throws {
        let bundle = URL(fileURLWithPath: "data/community", isDirectory: true)
        let fm = FileManager.default
        let root = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? fm.removeItem(at: root) }
        let store = DictionaryStore(root: root, bundle: bundle)
        let initial = try await store.current()
        precondition(initial.source == .off)
        precondition(DictionarySnapshot.prefixes.count == ReLoqCatalog.languages.count)
        let engine = ReLoqEngine(sampleRate: ReLoqCatalog.sampleRate(hertz: 22050), dictionaryRoot: root)
        func pcm(_ text: String) -> [Int16] {
            var samples: [Int16] = []
            let ok = engine.speak([.text(text, characters: false, prosody: ReLoqProsody())],
                                  language: ReLoqCatalog.languages[0], preset: ReLoqCatalog.presets[0],
                                  settings: ReLoqSettings()) { samples.append(contentsOf: $0) }
            precondition(ok && !samples.isEmpty)
            return samples
        }
        let original = pcm("Zorvex")
        let enabled = try await store.apply(source: .community)
        precondition(enabled.volumes.count == 6 && enabled.revision.count == 40)
        let file = root.appendingPathComponent("mine.dic")
        try Data("Zorvex\t`[.1tEst]\nMA\t`[.1tEst]\n".utf8).write(to: file)
        let imported = try await store.apply(personalName: "ENUmain.dic", file: file)
        let context = try String(contentsOf: imported.directory(root).appendingPathComponent(".reloq-context-origin"),
                                 encoding: .utf8)
        precondition(context.contains("C=1\nP=ENU:MA\n"))
        let personal = pcm("Zorvex")
        precondition(personal != original)
        try Data("no tab".utf8).write(to: file)
        do {
            _ = try await store.apply(personalName: "ENUmain.dic", file: file)
            fatalError("invalid import accepted")
        } catch DictionaryFailure.invalid {}
        let afterError = try await store.current()
        precondition(afterError == imported)

        // Replay the complete GitHub protocol offline, including corrupted bytes.
        let manifest = try JSONDecoder().decode(DictionaryRelease.self,
            from: Data(contentsOf: bundle.appendingPathComponent("manifest.json")))
        let sha = String(repeating: "b", count: 40)
        let rows: [[String: Any]] = manifest.files.map { name, item in
            ["path": name, "type": "blob", "size": item.size, "sha": item.sha]
        }
        let tree = try JSONSerialization.data(withJSONObject: ["tree": rows, "truncated": false])
        let fetch: DictionaryRelease.Fetch = { address, _ in
            if address.hasSuffix("/branches/master") {
                return Data("{\"commit\":{\"sha\":\"\(sha)\"}}".utf8)
            }
            if address.hasSuffix("/git/trees/" + sha) { return tree }
            precondition(address.contains("/" + sha + "/"))
            return try Data(contentsOf: bundle.appendingPathComponent(URL(string: address)!.lastPathComponent))
        }
        let updated = try await store.apply(update: true, get: fetch)
        precondition(updated.revision == sha && pcm("Zorvex") == personal)
        do {
            _ = try await store.apply(update: true) { url, limit in
                var bytes = try await fetch(url, limit)
                if url.hasSuffix("/DEUmain.dic") { bytes[0] ^= 1 }
                return bytes
            }
            fatalError("bad blob accepted")
        } catch DictionaryFailure.verification {}
        let unchanged = try await store.current()
        precondition(unchanged == updated && pcm("Zorvex") == personal)
        _ = try await store.apply(source: .off)
        precondition(pcm("Zorvex") == personal)
        let removed = try await store.apply(personalName: "ENUmain.dic")
        precondition(removed.volumes.isEmpty && pcm("Zorvex") == original)
        let cached = try await store.apply(source: .community)
        precondition(cached.revision == sha)
        let alternative = Data("Zorvex\t`[.1tEst]\n".utf8)
        let hash = Insecure.SHA1.hash(data: Data("blob \(alternative.count)\0".utf8) + alternative)
            .map { String(format: "%02x", $0) }.joined()
        let names = ["enumain.dic", "enuroot.dic", "espmain.dic"]
        let otherRows: [[String: Any]] = names.map { name in
            ["path": name, "type": "blob", "size": alternative.count, "sha": hash]
        }
        let otherTree = try JSONSerialization.data(withJSONObject: ["tree": otherRows, "truncated": false])
        let switched = try await store.apply(source: .alternative) { url, limit in
            precondition(url.contains("Mohamed00/AltIBMTTSDictionaries/"))
            if url.hasSuffix("/branches/master") { return try await fetch(url, limit) }
            if url.hasSuffix("/git/trees/" + sha) { return otherTree }
            precondition(names.contains(URL(string: url)!.lastPathComponent))
            return alternative
        }
        precondition(switched.volumes == ["ENURoot.dic", "ENUmain.dic", "ESPmain.dic"])
        precondition(pcm("Zorvex") == personal)
        do {
            _ = try await store.apply(update: true) { _, _ in throw URLError(.notConnectedToInternet) }
            fatalError("offline update succeeded")
        } catch let error as URLError { precondition(error.code == .notConnectedToInternet) }
        let offline = try await store.current()
        precondition(offline == switched)
        let converted = DictionaryVolume.alternative(Data("café\tcoffee\n".utf8))
        precondition(converted.contains(0xe9))
        print("Offline bundle, live ECI reload, user priority, update, rollback, encoding and disable passed")
    }
}
