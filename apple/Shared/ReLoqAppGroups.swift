// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// Both processes inspect the same installed pair. Installer metadata and
/// profile allowlists only suggest names. iOS controls access to the folder.
enum ReLoqAppGroups {
    private static let entitlement = "com.apple.security.application-groups"

    struct Resolution {
        let selection: (String, URL)?
        let message: String
        let details: String
        // Only the app can opt into a fallback. The extension gets the
        // same candidate paths, possibly in a different order or subset.
        var alternatives: [ReLoqLiveFolder] = []
    }

    #if os(iOS)
    static let installed = resolve(bundle: Bundle.main.bundleURL) {
        FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: $0)
    }
    #endif

    private static func plist(_ bytes: Data) -> [String: Any]? {
        (try? PropertyListSerialization.propertyList(from: bytes, options: [], format: nil))
            as? [String: Any]
    }

    private static func valid(_ name: String) -> Bool {
        guard name.hasPrefix("group."), name.utf8.count <= 255,
              !name.hasSuffix("."), !name.contains("..") else { return false }
        return name.utf8.allSatisfy {
            (65...90).contains($0) || (97...122).contains($0) ||
            (48...57).contains($0) || $0 == 45 || $0 == 46
        }
    }

    private static func names(_ value: Any?) -> Set<String> {
        if let one = value as? String { return valid(one) ? [one] : [] }
        return Set((value as? [String] ?? []).filter(valid))
    }

    // Only keep the group names. An unavailable or unreadable profile is
    // different from a readable one with no explicit group identifiers.
    private static func profileGroups(_ data: Data) -> Set<String>? {
        guard let start = data.range(of: Data("<plist".utf8)),
              let end = data.range(of: Data("</plist>".utf8), in: start.upperBound..<data.endIndex),
              let root = plist(data.subdata(in: start.lowerBound..<end.upperBound)),
              let entitlements = root["Entitlements"] as? [String: Any] else { return nil }
        return names(entitlements[entitlement])
    }

    private static func info(_ url: URL) -> [String: Any] {
        let bytes = try? Data(contentsOf: url.appendingPathComponent("Info.plist"))
        return bytes.flatMap(plist) ?? [:]
    }

    private struct Target {
        let configured: String?
        let alternate: Set<String>
        let profile: Set<String>?

        init(_ url: URL, metadata: [String: Any]) {
            configured = metadata["ReLoqAppGroup"] as? String
            alternate = ReLoqAppGroups.names(metadata["ALTAppGroups"])
            let file = url.appendingPathComponent("embedded.mobileprovision")
            let bytes = try? Data(contentsOf: file, options: .mappedIfSafe)
            profile = bytes.flatMap(ReLoqAppGroups.profileGroups)
        }

        var count: String { profile.map { String($0.count) } ?? "unknown" }
    }

    // A re-signer can rename the directory. Ignore unrelated plug-ins, even
    // if their profiles happen to contain more groups than the voice does.
    private static func voiceBundle(in app: URL) -> URL? {
        let plugins = app.appendingPathComponent("PlugIns", isDirectory: true)
        let usual = plugins.appendingPathComponent("ReLoqVoices.appex", isDirectory: true)
        if FileManager.default.fileExists(atPath: usual.path) { return usual }
        let items = try? FileManager.default.contentsOfDirectory(at: plugins, includingPropertiesForKeys: nil)
        let matches = (items ?? []).filter { url in
            guard url.pathExtension == "appex",
                  let ext = info(url)["NSExtension"] as? [String: Any],
                  ext["NSExtensionPointIdentifier"] as? String == "com.apple.AudioUnit",
                  let attrs = ext["NSExtensionAttributes"] as? [String: Any],
                  let components = attrs["AudioComponents"] as? [[String: Any]] else { return false }
            return components.contains {
                $0["manufacturer"] as? String == "Rloq" && $0["subtype"] as? String == "rlqc"
            }
        }
        return matches.count == 1 ? matches.first : nil
    }

    /// The provider only needs read access. Never test a write in the
    /// extension, or open any settings files while comparing candidates.
    static func resolve(bundle: URL, container: (String) -> URL?) -> Resolution {
        let isVoice = bundle.pathExtension == "appex"
        let app = isVoice ? bundle.deletingLastPathComponent().deletingLastPathComponent() : bundle
        guard let voice = isVoice ? bundle : voiceBundle(in: app) else {
            return Resolution(selection: nil,
                message: "ReLoq cannot find its voice extension. Keep ReLoqVoices enabled when signing.",
                details: "Voice extension missing or ambiguous. No folders checked.")
        }
        let metadata = info(app)
        let host = Target(app, metadata: metadata), provider = Target(voice, metadata: info(voice))
        let appID = metadata["CFBundleIdentifier"] as? String
        let bases = [host.configured, provider.configured, appID.map { "group." + $0 }]
            .compactMap { $0 }.filter(valid)
        let alternate = host.alternate.union(provider.alternate)
        let left = host.profile ?? [], right = provider.profile ?? []
        let both = !left.isEmpty && !right.isEmpty
        let common = both ? left.intersection(right) : left.union(right)
        let counts = "Voice extension found. Profile groups in app \(host.count), in extension \(provider.count). "
            + "Installer groups \(alternate.count)."
        if both && common.isEmpty {
            return Resolution(selection: nil,
                message: "The two signing profiles list different App Groups. Sign both with a group they share.",
                details: counts + " No groups in common.")
        }

        var preferred = [String]()
        func append(_ id: String) {
            guard common.isEmpty || common.contains(id) else { return }
            if !preferred.contains(id) { preferred.append(id) }
        }
        // Keep established installations on their original folder.
        for base in bases {
            for id in alternate.sorted() where id == base || id.hasPrefix(base + ".") { append(id) }
        }
        for id in bases { append(id) }
        for base in bases {
            for id in common.sorted() where id.hasPrefix(base + ".") { append(id) }
        }
        let shared = host.alternate.intersection(provider.alternate)
        if shared.count == 1, let id = shared.first { append(id) }
        if alternate.count == 1, let id = alternate.first { append(id) }

        var checked = 0
        func probe(_ id: String) -> (String, URL)? {
            checked += 1
            return container(id).map { (id, $0) }
        }
        for id in preferred {
            if let pair = probe(id) {
                return Resolution(selection: pair, message: "Shared folder found.",
                                  details: counts + " Preferred folder available.")
            }
        }
        // A profile may allow many groups while iOS grants this installation
        // just one. Try the remaining names before reporting no shared folder.
        // Never choose between unrelated accessible groups by alphabetical order.
        let pool = common.isEmpty ? alternate : common
        let remaining = pool.subtracting(preferred).sorted().compactMap(probe)
        let details = counts + " Folders checked \(checked), available \(remaining.count)."
        // An installer can grant the app five groups and the voice just
        // one. Include that one in the reader's search as well. Never use
        // an untrusted bundle identifier as a path component.
        var folders = [ReLoqLiveFolder]()
        if let appID, valid("group." + appID) {
            folders = remaining.map { ReLoqLiveFolder(id: $0.0, container: $0.1, appID: appID) }
        }
        if remaining.count == 1 {
            return Resolution(selection: remaining.first, message: "Shared folder found.",
                              details: details, alternatives: folders)
        }
        let message = remaining.isEmpty
            ? "iOS did not open a shared folder. Check that the signed app and voice extension both request the same authorized App Group."
            : "Several folders are available. Choose one for live VoiceOver settings."
        return Resolution(selection: nil, message: message, details: details, alternatives: folders)
    }
}
