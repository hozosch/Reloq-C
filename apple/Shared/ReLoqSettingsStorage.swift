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

    static func candidates(configured: String?, appIdentifier: String?) -> [String] {
        var ids = [String]()
        if let configured = configured, !configured.isEmpty, !configured.contains("$(") {
            ids.append(configured)
        }
        // Some signing tools replace the bundle identifiers but leave the
        // custom Info.plist value unchanged. Only use an authorized container.
        if let id = appIdentifier, !id.isEmpty, !id.contains("$("), !ids.contains("group." + id) {
            ids.append("group." + id)
        }
        return ids
    }

    static func live() -> Self {
        #if os(macOS) || os(iOS)
        let configured = Bundle.main.object(forInfoDictionaryKey: "ReLoqAppGroup") as? String
        var appID: String?
        #if os(iOS)
        let url = Bundle.main.bundleURL
        appID = url.pathExtension == "appex"
            ? Bundle(url: url.deletingLastPathComponent().deletingLastPathComponent())?.bundleIdentifier
            : Bundle.main.bundleIdentifier
        #endif
        for id in candidates(configured: configured, appIdentifier: appID) {
            if let container = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: id) {
                let root = container.appendingPathComponent("Library/Application Support/ReLoq", isDirectory: true)
                return Self(group: id, root: root, defaults: UserDefaults(suiteName: id) ?? .standard)
            }
        }
        #endif
        return Self(group: nil, root: nil, defaults: .standard)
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
