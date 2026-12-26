// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// A suite object can be created even without permission to share its data.
/// Resolve a real container first. Never assume a successful suite initializer
/// proves that another process can read it.
struct ReLoqSettingsStorage {
    let group: String?
    let root: URL?
    let defaults: UserDefaults
    private let key = "settings.v1"

    static func live() -> Self {
        #if os(iOS)
        if let (group, url) = ReLoqAppGroups.resolve(bundle: Bundle.main.bundleURL, container: {
            FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: $0)
        }) {
            return shared(group, container: url)
        }
        #elseif os(macOS)
        if let id = Bundle.main.object(forInfoDictionaryKey: "ReLoqAppGroup") as? String,
           !id.isEmpty, !id.contains("$("),
           let url = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: id) {
            return shared(id, container: url)
        }
        #endif
        return Self(group: nil, root: nil, defaults: .standard)
    }

    private static func shared(_ group: String, container: URL) -> Self {
        let root = container.appendingPathComponent("Library/Application Support/ReLoq", isDirectory: true)
        return Self(group: group, root: root, defaults: UserDefaults(suiteName: group) ?? .standard)
    }

    private var file: URL? { root?.appendingPathComponent("settings.v1.json") }

    func load(embedded: () -> ReLoqSettings? = { ReLoqVoicePackage.bundled }) -> ReLoqSettings {
        if let file = file, let bytes = try? Data(contentsOf: file),
           let value = try? ReLoqSettings.imported(bytes) { return value }
        if let snapshot = embedded() { return snapshot }
        // Upgrade from 2.6.0 and recover from a missing or invalid file.
        guard let bytes = defaults.data(forKey: key) ?? UserDefaults.standard.data(forKey: key),
              let value = try? ReLoqSettings.imported(bytes) else { return ReLoqSettings() }
        return value
    }

    @discardableResult
    func save(_ value: ReLoqSettings) -> Bool {
        guard let bytes = try? JSONEncoder().encode(value) else { return false }
        defaults.set(bytes, forKey: key)
        guard let root = root, let file = file else { return false }
        do {
            try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
            try bytes.write(to: file, options: .atomic)
            return true
        } catch {
            return false
        }
    }
}
