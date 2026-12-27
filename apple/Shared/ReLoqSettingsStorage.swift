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
        let result = ReLoqAppGroups.installed
        return resolve(result, voice: Bundle.main.bundleURL.pathExtension == "appex", defaults: .standard)
        #elseif os(macOS)
        if let id = Bundle.main.object(forInfoDictionaryKey: "ReLoqAppGroup") as? String,
           !id.isEmpty, !id.contains("$("),
           let url = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: id) {
            return shared(id, container: url)
        }
        return Self(group: nil, root: nil, defaults: .standard)
        #else
        return Self(group: nil, root: nil, defaults: .standard)
        #endif
    }

    static func resolve(_ result: ReLoqAppGroups.Resolution, voice: Bool,
                        defaults: UserDefaults) -> Self {
        // A running provider may predate the app's first save. Only the
        // candidate list is immutable. Recheck the selection on each request.
        let folders = result.alternatives
        if voice && !folders.isEmpty {
            let published = folders.filter { $0.isPublished }
            if published.count == 1, let folder = published.first {
                return folder.storage(defaults: defaults)
            }
        } else if !voice && result.selection == nil,
                  let folder = ReLoqLiveFolder.selected(in: folders, defaults: defaults) {
            return folder.storage(defaults: defaults)
        }
        if let (group, url) = result.selection {
            return shared(group, container: url)
        }
        return Self(group: nil, root: nil, defaults: defaults)
    }

    private static func shared(_ group: String, container: URL) -> Self {
        let root = container.appendingPathComponent("Library/Application Support/ReLoq", isDirectory: true)
        return Self(group: group, root: root, defaults: UserDefaults(suiteName: group) ?? .standard)
    }

    fileprivate var file: URL? { root?.appendingPathComponent("settings.v1.json") }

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

/// Re-signed iOS builds can expose several unrelated App Groups. Only
/// publish after an explicit choice, to one app-specific file. The file
/// itself is the signal to the read-only voice extension. Neither suite
/// defaults nor personal pronunciation dictionaries go into this fallback.
struct ReLoqLiveFolder: Identifiable {
    let id: String
    let container: URL
    let appID: String
    private static let preference = "reloq.liveSettingsFolder.v1"

    private var root: URL {
        container.appendingPathComponent("Library/Application Support/ReLoq/Live", isDirectory: true)
            .appendingPathComponent(appID, isDirectory: true)
    }

    func storage(defaults: UserDefaults) -> ReLoqSettingsStorage {
        ReLoqSettingsStorage(group: nil, root: root, defaults: defaults)
    }

    var isPublished: Bool {
        FileManager.default.isReadableFile(atPath: root.appendingPathComponent("settings.v1.json").path)
    }

    static func selected(in folders: [Self], defaults: UserDefaults) -> Self? {
        let id = defaults.string(forKey: preference)
        return folders.first { $0.id == id }
    }

    // Only the host calls this. Remove our previous publication before
    // switching so that a reader never has to guess between two files.
    static func choose(_ id: String?, in folders: [Self], settings: ReLoqSettings,
                       defaults: UserDefaults) throws {
        let next = folders.first { $0.id == id }
        guard id == nil || next != nil else { throw CocoaError(.fileNoSuchFile) }
        if let old = selected(in: folders, defaults: defaults), old.id != id,
           let file = old.storage(defaults: defaults).file {
            do { try FileManager.default.removeItem(at: file) }
            catch CocoaError.fileNoSuchFile { }
            defaults.removeObject(forKey: preference)
        }
        if let next {
            guard next.storage(defaults: defaults).save(settings) else {
                throw CocoaError(.fileWriteUnknown)
            }
            defaults.set(next.id, forKey: preference)
        } else {
            defaults.removeObject(forKey: preference)
        }
    }
}
