// SPDX-License-Identifier: GPL-3.0-or-later
#if os(iOS)
import SwiftUI
import UIKit
import UniformTypeIdentifiers

struct SettingsImportView: View {
    @ObservedObject var store: SettingsStore
    @Environment(\.scenePhase) private var phase
    @State private var browsing = false
    @State private var files: [URL] = []
    @State private var pending: ReLoqSettingsBackup?
    @State private var message = ""
    @AccessibilityFocusState private var restoreFocused: Bool

    var body: some View {
        List {
            if let backup = pending {
                Section {
                    Button("Restore settings from \(backup.name)") {
                        store.settings = backup.settings
                        pending = nil
                        message = "Settings imported."
                        announce(message)
                    }
                    .accessibilityFocused($restoreFocused)
                    Button("Cancel", role: .cancel) { pending = nil }
                } footer: {
                    Text("Restoring replaces your current ReLoq settings. Your shared folder stays selected.")
                }
            }
            if !message.isEmpty { Text(message) }
            Section {
                Button("Browse for a JSON file") {
                    pending = nil
                    message = ""
                    browsing = true
                }
            } footer: {
                Text("Activate a settings file once. Then choose Restore settings in ReLoq C.")
            }
            Section {
                ForEach(files, id: \.self) { url in
                    Button { select(url) } label: { Text(verbatim: url.lastPathComponent) }
                }
                Button("Refresh list") { refresh(report: true) }
            } header: {
                Text("Backups in ReLoq C")
            } footer: {
                Text("You can also use Files to copy a JSON backup into On My iPhone or On My iPad, ReLoq C. Choose its name here without opening the file picker.")
            }
        }
        .navigationTitle("Import settings")
        .onAppear { refresh() }
        .onChange(of: phase) { if $0 == .active { refresh() } }
        .onChange(of: pending?.name) { name in
            if name != nil && !browsing { restoreFocused = true }
        }
        .sheet(isPresented: $browsing, onDismiss: {
            if pending != nil { restoreFocused = true }
            else if !message.isEmpty { announce(message) }
        }) {
            SettingsFilePicker { url in
                if let url { select(url) }
                browsing = false
            }
        }
    }

    private func refresh(report: Bool = false) {
        do {
            let folder = try FileManager.default.url(for: .documentDirectory, in: .userDomainMask,
                                                     appropriateFor: nil, create: true)
            files = try ReLoqSettingsBackup.files(in: folder)
            if report {
                message = files.isEmpty ? "No JSON backups in ReLoq C." : "Found \(files.count) JSON files."
                announce(message)
            }
        } catch {
            files = []
            message = "Cannot open the ReLoq C folder in Files."
            if report { announce(message) }
        }
    }

    private func select(_ url: URL) {
        pending = nil
        message = ""
        do {
            pending = try ReLoqSettingsBackup(file: url)
        } catch ReLoqSettingsBackup.Failure.invalidFile {
            message = "Select a JSON file exported by ReLoq C."
        } catch is DecodingError {
            message = "This file doesn't contain ReLoq C settings."
        } catch ReLoqSettingsBackup.Failure.invalidSettings {
            message = "This file doesn't contain ReLoq C settings."
        } catch {
            message = "Cannot read this file. Copy it into the ReLoq C folder in Files and try again."
        }
        if !browsing && !message.isEmpty { announce(message) }
    }
}

/// Some file providers advertise exported JSON as generic data. Request
/// a local copy and validate its name and contents before offering Restore.
private struct SettingsFilePicker: UIViewControllerRepresentable {
    let finish: (URL?) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(finish) }

    func makeUIViewController(context: Context) -> UIDocumentPickerViewController {
        let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.data], asCopy: true)
        picker.allowsMultipleSelection = false
        picker.delegate = context.coordinator
        return picker
    }

    func updateUIViewController(_ controller: UIDocumentPickerViewController, context: Context) {}

    final class Coordinator: NSObject, UIDocumentPickerDelegate {
        let finish: (URL?) -> Void
        init(_ finish: @escaping (URL?) -> Void) { self.finish = finish }

        func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
            finish(urls.first)
        }

        func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
            finish(nil)
        }
    }
}
#endif
