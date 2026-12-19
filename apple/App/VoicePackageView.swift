// SPDX-License-Identifier: GPL-3.0-or-later
#if os(iOS)
import SwiftUI
import UniformTypeIdentifiers

private struct VoicePackageDocument: FileDocument {
    static let type = UTType(filenameExtension: "ipa") ?? .data
    static var readableContentTypes: [UTType] { [type] }
    let data: Data
    init(_ data: Data) { self.data = data }
    init(configuration: ReadConfiguration) throws {
        throw CocoaError(.fileReadUnsupportedScheme)
    }
    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: data)
    }
}

struct VoicePackageView: View {
    @ObservedObject var store: SettingsStore
    @State private var choosing = false
    @State private var saving = false
    @State private var document: VoicePackageDocument?
    @State private var status = ""

    private func report(_ message: String) {
        status = message
        announce(message)
    }

    var body: some View {
        Form {
            Section("Use your settings without an App Group") {
                Text("Choose the original unsigned ReLoq IPA from this release in Files. Save a new copy, then sign and install that copy with its ReLoqVoices extension.")
                Text("The copy contains your current voice settings. Keep it private. Later changes require a new copy and installation. Live shared settings take priority when available.")
                Button("Choose original unsigned IPA") { choosing = true }
                if !status.isEmpty { Text(status) }
            }
        }
        .navigationTitle("Save IPA with settings")
        .fileImporter(isPresented: $choosing, allowedContentTypes: [.data]) { result in
            guard case .success(let url) = result else { return }
            let access = url.startAccessingSecurityScopedResource()
            defer { if access { url.stopAccessingSecurityScopedResource() } }
            do {
                guard url.pathExtension.lowercased() == "ipa",
                      let size = try url.resourceValues(forKeys: [.fileSizeKey]).fileSize,
                      size < 128 * 1024 * 1024 else { throw ReLoqVoicePackage.Failure.invalidTemplate }
                let input = try Data(contentsOf: url, options: .mappedIfSafe)
                document = VoicePackageDocument(try ReLoqVoicePackage.personalized(input, settings: store.settings))
                saving = true
            } catch {
                report("Choose a fresh unsigned ReLoq IPA from this release. Signed or previously customized copies cannot be used.")
            }
        }
        .fileExporter(isPresented: $saving, document: document, contentType: VoicePackageDocument.type,
                      defaultFilename: "ReLoq-my-settings.ipa") { result in
            document = nil
            switch result {
            case .success: report("Copy saved. Sign and install the new IPA with its voice extension.")
            case .failure: report("The IPA could not be saved.")
            }
        }
    }
}
#endif
