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
    #if os(macOS)
    @State private var importing = false
    #endif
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
                    Text(store.liveStatus)
                }
                if !store.liveFolders.isEmpty {
                    NavigationLink("Choose a shared folder") { LiveFolderView(store: store) }
                }
                Text(ReLoqAppGroups.installed.details)
                Button("Copy sharing status") {
                    let status = store.shared ? "Saved." : "Not saved to shared storage."
                    UIPasteboard.general.string = [store.liveStatus, ReLoqAppGroups.installed.details, status]
                        .joined(separator: " ")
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
                #if os(macOS)
                Button("Import settings") { importing = true }
                #else
                NavigationLink("Import settings") { SettingsImportView(store: store) }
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
        #if os(macOS)
        .fileImporter(isPresented: $importing, allowedContentTypes: [.json]) { result in
            guard case let .success(url) = result else {
                report("The settings could not be imported.")
                return
            }
            let access = url.startAccessingSecurityScopedResource()
            defer { if access { url.stopAccessingSecurityScopedResource() } }
            do {
                store.settings = try ReLoqSettings.decodeBackup(Data(contentsOf: url))
                report("Settings imported.")
            } catch {
                report("This file doesn't contain ReLoq C settings.")
            }
        }
        #endif
        .confirmationDialog("Reset all ReLoq C settings to their defaults?",
                            isPresented: $confirmingReset, titleVisibility: .visible) {
            Button("Reset all settings", role: .destructive) {
                store.settings = ReLoqSettings()
                report("All settings were reset.")
            }
        }
    }
}

#if os(iOS)
struct LiveFolderView: View {
    @ObservedObject var store: SettingsStore
    @State private var status = ""

    var body: some View {
        List {
            Section {
                Text("Choose one App Group that you trust. Apps with access to that folder can read and change your voice settings. Your personal dictionaries stay out of this folder.")
                Text("Start with folder 1 if you trust it. After saving, change Head size and move VoiceOver focus. If the voice stays the same, try another folder. You can return here under Back up and restore settings.")
            }
            Section("Shared folders") {
                ForEach(Array(store.liveFolders.enumerated()), id: \.element.id) { index, folder in
                    Button {
                        select(folder.id, number: index + 1)
                    } label: {
                        VStack(alignment: .leading) {
                            Text("Folder \(index + 1) of \(store.liveFolders.count)")
                            Text(verbatim: folder.id).font(.footnote)
                        }
                    }
                    .accessibilityAddTraits(store.selectedFolder == folder.id ? .isSelected : [])
                }
                if store.selectedFolder != nil {
                    Button("Stop sharing settings") { select(nil, number: 0) }
                }
                if !status.isEmpty { Text(status) }
            }
        }
        .navigationTitle("Live VoiceOver settings")
    }

    private func select(_ id: String?, number: Int) {
        do {
            try store.chooseFolder(id)
            status = id == nil ? "Settings are now saved only in this app."
                : "Saved to folder \(number). Change Head size to test the VoiceOver voice."
        } catch {
            status = "Could not switch folders. Check the selection or choose another folder."
        }
        announce(status)
    }
}
#endif
