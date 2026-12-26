// Export, import and reset of all settings.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import SwiftUI
import UniformTypeIdentifiers
#if os(iOS)
import UIKit
#endif

struct SettingsDocument: FileDocument {
    static var readableContentTypes: [UTType] { [.json] }
    var data: Data

    init(data: Data) { self.data = data }

    init(configuration: ReadConfiguration) throws {
        data = configuration.file.regularFileContents ?? Data()
    }

    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: data)
    }
}

struct BackupView: View {
    @ObservedObject var store: SettingsStore
    @State private var exporting = false
    @State private var importing = false
    @State private var confirmingReset = false
    @State private var document = SettingsDocument(data: Data())
    @State private var status = ""

    private func report(_ message: String) {
        status = message
        announce(message)
    }

    var body: some View {
        Form {
            #if os(iOS)
            Section("Live VoiceOver settings") {
                if store.shared {
                    Text("ReLoq saved your settings in shared storage. Choose the same voice and language in VoiceOver, then move focus to hear the next utterance.")
                } else {
                    Text(ReLoqSettings.appGroup == nil ? ReLoqAppGroups.installed.message
                         : "The shared folder is available but saving the settings failed.")
                }
                Text(ReLoqAppGroups.installed.details)
                Button("Copy sharing status") {
                    let result = ReLoqAppGroups.installed
                    let status = store.shared ? "Saved." : "Not saved to shared storage."
                    UIPasteboard.general.string = [result.message, result.details, status].joined(separator: " ")
                }
            }
            #endif
            Section {
                Button("Export settings") {
                    do {
                        document = SettingsDocument(data: try store.settings.exported())
                        exporting = true
                    } catch {
                        report("The settings could not be exported.")
                    }
                }
                Button("Import settings") { importing = true }
                #if os(iOS)
                NavigationLink("Save IPA with settings") { VoicePackageView(store: store) }
                #endif
                Button("Reset all settings", role: .destructive) { confirmingReset = true }
                if !status.isEmpty {
                    Text(status).font(.footnote)
                }
            } footer: {
                Text("Settings are saved as a JSON file that you can import on another iPhone, iPad or Mac.")
            }
        }
        .navigationTitle("Back up and restore")
        #if os(macOS)
        .formStyle(.grouped)
        #endif
        .fileExporter(isPresented: $exporting, document: document, contentType: .json,
                      defaultFilename: "ReLoq-settings.json") { result in
            switch result {
            case .success: report("Settings exported.")
            case .failure: report("The settings could not be exported.")
            }
        }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.json]) { result in
            guard case let .success(url) = result else {
                report("The settings could not be imported.")
                return
            }
            let access = url.startAccessingSecurityScopedResource()
            defer { if access { url.stopAccessingSecurityScopedResource() } }
            do {
                store.settings = try ReLoqSettings.imported(Data(contentsOf: url))
                report("Settings imported.")
            } catch {
                report("This file doesn't contain ReLoq C settings.")
            }
        }
        .confirmationDialog("Reset all ReLoq C settings to their defaults?",
                            isPresented: $confirmingReset, titleVisibility: .visible) {
            Button("Reset all settings", role: .destructive) {
                store.settings = ReLoqSettings()
                report("All settings were reset.")
            }
        }
    }
}
