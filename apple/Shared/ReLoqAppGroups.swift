// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// Signing tools can rename an App Group without rewriting ReLoqAppGroup.
/// The two targets read the same installed bundle pair in the same order.
/// These are name hints only. iOS decides whether the container is accessible.
enum ReLoqAppGroups {
    private static let entitlement = "com.apple.security.application-groups"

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

    // Some installers leave no ALTAppGroups. Look for an XML property list
    // inside this installation's own profile. The format is not guaranteed,
    // so an absent or unreadable profile must not break normal signing.
    static func profileGroups(_ data: Data) -> [String] {
        guard let start = data.range(of: Data("<plist".utf8)),
              let end = data.range(of: Data("</plist>".utf8), in: start.upperBound..<data.endIndex),
              let root = plist(data.subdata(in: start.lowerBound..<end.upperBound)),
              let entitlements = root["Entitlements"] as? [String: Any],
              let groups = entitlements[entitlement] as? [String] else { return [] }
        return groups.filter(valid)
    }

    private struct Target {
        let info: [String: Any]
        let profile: Set<String>

        init(_ url: URL) {
            let metadata = try? Data(contentsOf: url.appendingPathComponent("Info.plist"))
            info = metadata.flatMap(ReLoqAppGroups.plist) ?? [:]
            let file = url.appendingPathComponent("embedded.mobileprovision")
            let bytes = try? Data(contentsOf: file, options: .mappedIfSafe)
            profile = Set(bytes.map(ReLoqAppGroups.profileGroups) ?? [])
        }

        var alternate: Set<String> {
            Set((info["ALTAppGroups"] as? [String] ?? []).filter(ReLoqAppGroups.valid))
        }

        var configured: String? { info["ReLoqAppGroup"] as? String }
    }

    static func candidates(bundle: URL) -> [String] {
        let isVoice = bundle.pathExtension == "appex"
        let app = isVoice ? bundle.deletingLastPathComponent().deletingLastPathComponent() : bundle
        let voice = isVoice ? bundle : app.appendingPathComponent("PlugIns/ReLoqVoices.appex")
        guard FileManager.default.fileExists(atPath: voice.path) else { return [] }

        let host = Target(app), provider = Target(voice)
        let appID = host.info["CFBundleIdentifier"] as? String
        let names = [host.configured, provider.configured, appID.map { "group." + $0 }]
            .compactMap { $0 }.filter(valid)
        let alternate = host.alternate.union(provider.alternate)
        let common: Set<String>
        if !host.profile.isEmpty && !provider.profile.isEmpty {
            common = host.profile.intersection(provider.profile)
            // App-only storage can be writable but never reach VoiceOver.
            guard !common.isEmpty else { return [] }
        } else {
            common = host.profile.union(provider.profile)
        }

        var result = [String]()
        func append(_ id: String) {
            if !result.contains(id) { result.append(id) }
        }
        let renamed = alternate.union(common)
        // Prefer a renamed ReLoq group identified by the installer. Preserve
        // the existing configured group for ordinary Xcode installations.
        for base in names {
            for id in alternate.sorted() where id == base || id.hasPrefix(base + ".") {
                append(id)
            }
        }
        for id in names { append(id) }
        for base in names {
            for id in renamed.sorted() where id.hasPrefix(base + ".") { append(id) }
        }
        let both = host.alternate.intersection(provider.alternate)
        if both.count == 1, let id = both.first { append(id) }
        if alternate.count == 1, let id = alternate.first { append(id) }
        // Never pick an arbitrary unrelated group from a multi-group profile.
        if common.count == 1, let id = common.first { append(id) }
        return common.isEmpty ? result : result.filter { common.contains($0) }
    }

    /// The extension only needs to read. Requiring a test write here would
    /// turn a usable read-only container into a false negative.
    static func resolve(bundle: URL, container: (String) -> URL?) -> (String, URL)? {
        for id in candidates(bundle: bundle) {
            if let url = container(id) { return (id, url) }
        }
        return nil
    }
}
