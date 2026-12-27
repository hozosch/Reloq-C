// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// A selected backup stays separate from live settings until the user confirms.
struct ReLoqSettingsBackup {
    let name: String
    let settings: ReLoqSettings

    enum Failure: Error { case invalidFile, invalidSettings }

    private static let keys: Set<URLResourceKey> = [.isRegularFileKey, .isSymbolicLinkKey]

    private static func isBackupFile(_ url: URL) -> Bool {
        guard url.isFileURL, url.pathExtension.lowercased() == "json",
              let values = try? url.resourceValues(forKeys: keys) else { return false }
        return values.isRegularFile == true && values.isSymbolicLink != true
    }

    static func files(in folder: URL) throws -> [URL] {
        try FileManager.default.contentsOfDirectory(at: folder,
            includingPropertiesForKeys: Array(keys), options: .skipsHiddenFiles)
            .filter(isBackupFile)
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
    }

    init(file: URL) throws {
        guard Self.isBackupFile(file) else { throw Failure.invalidFile }
        let bytes = try Data(contentsOf: file, options: .mappedIfSafe)
        name = file.lastPathComponent
        settings = try ReLoqSettings.decodeBackup(bytes)
    }
}
