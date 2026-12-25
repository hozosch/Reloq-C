// SPDX-License-Identifier: GPL-3.0-or-later
#if os(iOS)
import SwiftUI
import UniformTypeIdentifiers

struct VoicePackageView: View {
    @ObservedObject var store: SettingsStore
    @Environment(\.scenePhase) private var phase
    @State private var choosing = false
    @State private var busy = false
    @State private var sources: [URL] = []
    @State private var saved: URL?
    @State private var status = ""

    private func report(_ message: String) {
        status = message
        announce(message)
    }

    private func documents() throws -> URL {
        try FileManager.default.url(for: .documentDirectory, in: .userDomainMask,
                                    appropriateFor: nil, create: true)
    }

    private func refresh(speak: Bool = false) {
        do {
            sources = try ReLoqVoicePackage.templates(in: documents())
            if speak {
                report(sources.isEmpty ? "No IPA found. Copy the original unsigned IPA into the ReLoq C folder in Files."
                                       : "Found \(sources.count) IPA files. Choose one below.")
            }
        } catch {
            sources = []
            report("Cannot open the ReLoq C folder in Files.")
        }
    }

    private func createCopy(from url: URL) {
        guard !busy else { return }
        busy = true
        saved = nil
        status = ""
        let settings = store.settings
        Task { @MainActor in
            defer { busy = false }
            do {
                let folder = try documents()
                let result = try await Task.detached(priority: .userInitiated) {
                    let access = url.startAccessingSecurityScopedResource()
                    defer { if access { url.stopAccessingSecurityScopedResource() } }
                    var error: NSError?
                    var copy: Result<URL, Error>?
                    NSFileCoordinator(filePresenter: nil).coordinate(readingItemAt: url, options: [], error: &error) { file in
                        copy = Result { try ReLoqVoicePackage.saveCopy(of: file, in: folder, settings: settings) }
                    }
                    if let error = error { throw error }
                    guard let copy = copy else { throw ReLoqVoicePackage.Failure.invalidTemplate }
                    return try copy.get()
                }.value
                saved = result
                report("Saved \(result.lastPathComponent) in ReLoq C, Exports. Sign and install this copy with its voice extension.")
            } catch ReLoqVoicePackage.Failure.cannotSave {
                report("Cannot save the IPA. Check free space and the Exports folder, then try again.")
            } catch ReLoqVoicePackage.Failure.invalidTemplate {
                report("Use a fresh unsigned ReLoq IPA from this release. Extract the IPA from any download ZIP first. Signed or customized copies cannot be used.")
            } catch ReLoqVoicePackage.Failure.tooLarge {
                report("The IPA or voice settings are too large.")
            } catch {
                report("Cannot read the IPA. Copy it into the ReLoq C folder in Files, then refresh the list.")
            }
        }
    }

    var body: some View {
        Form {
            Section("Use your settings without an App Group") {
                Text("Use the original unsigned ReLoq IPA from this release. The new copy contains your current voice settings. Keep it private.")
                Text("ReLoq saves the copy in Files, under ReLoq C, Exports. Later changes require a new copy and installation. Live shared settings take priority when available.")
            }
            Section("Create a copy without the file picker") {
                Text("In Files, copy the unsigned IPA to On My iPhone or On My iPad, ReLoq C. Return here and choose the file below.")
                Button("Refresh IPA list") { refresh(speak: true) }
                ForEach(sources, id: \.self) { source in
                    Button("Create copy from \(source.lastPathComponent)") { createCopy(from: source) }
                }
            }
            Section("Or choose an IPA elsewhere") {
                Text("Select the original IPA to create the copy. If you only hear Cancel, go back and use the ReLoq C folder instead.")
                Button("Choose original unsigned IPA") { choosing = true }
            }
            Section("Export status") {
                if busy { ProgressView("Creating IPA with settings") }
                if !status.isEmpty { Text(status) }
                if let saved = saved {
                    ShareLink(item: saved) { Text("Share \(saved.lastPathComponent)") }
                }
            }
        }
        .disabled(busy)
        .navigationTitle("Save IPA with settings")
        .onAppear { refresh() }
        .onChange(of: phase) { if $0 == .active { refresh() } }
        .fileImporter(isPresented: $choosing, allowedContentTypes: [.item]) { result in
            switch result {
            case .success(let url): createCopy(from: url)
            case .failure: report("Cannot select the IPA. Use the ReLoq C folder in Files instead.")
            }
        }
    }
}
#endif
