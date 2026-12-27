// Main screen of the ReLoq C app: speech test and the settings pages.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import AVFoundation
import SwiftUI

struct ContentView: View {
    @StateObject private var store = SettingsStore()
    @StateObject private var speaker = TestSpeaker()
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage("testLanguage") private var languageID = ReLoqCatalog.defaultLanguage.id
    @AppStorage("testPreset") private var presetID = ReLoqCatalog.presets[0].id
    @State private var text = ReLoqCatalog.defaultLanguage.sample

    private var language: ReLoqLanguage {
        ReLoqCatalog.languages.first { $0.id == languageID } ?? ReLoqCatalog.languages[0]
    }

    private var preset: ReLoqPreset {
        ReLoqCatalog.presets.first { $0.id == presetID } ?? ReLoqCatalog.presets[0]
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Text("ReLoq C speaks offline with the classic Eloquence character. Choose it as a "
                         + "system voice for VoiceOver and Spoken Content.")
                }

                if !store.shared {
                    Section("Live VoiceOver settings unavailable") {
                        #if os(iOS)
                        Text(store.liveStatus)
                        if !store.liveFolders.isEmpty {
                            NavigationLink("Choose a shared folder") { LiveFolderView(store: store) }
                        } else {
                            Text("If your installer cannot provide a shared group, you can export a fixed copy of your settings.")
                            NavigationLink("Save IPA with settings") { VoicePackageView(store: store) }
                        }
                        #else
                        if ReLoqSettings.appGroup == nil {
                            Text("ReLoq cannot find a shared settings folder. Include the ReLoqVoices extension and sign both targets with the same App Group.")
                        } else {
                            Text("ReLoq cannot write to the shared settings folder. Only the preview reflects your changes.")
                        }
                        #endif
                    }
                }

                Section("Speech test") {
                    Picker("Language", selection: $languageID) {
                        ForEach(ReLoqCatalog.languages) { Text($0.name).tag($0.id) }
                    }
                    Picker("Voice", selection: $presetID) {
                        ForEach(ReLoqCatalog.presets) { Text($0.name).tag($0.id) }
                    }
                    TextField("Sample text", text: $text, axis: .vertical)
                        .lineLimit(2...8)
                    Button(speaker.speaking ? "Stop" : "Read test text") {
                        if speaker.speaking {
                            speaker.stop()
                        } else {
                            speaker.speak(text, language: language, preset: preset, settings: store.settings)
                        }
                    }
                    if speaker.failed {
                        Text("Speech failed.").foregroundStyle(.red)
                    }
                }

                Section("Settings") {
                    NavigationLink("Voice settings") { VoiceSettingsView(store: store) }
                    NavigationLink("Output and reading") { OutputSettingsView(store: store) }
                    NavigationLink("Pronunciation dictionaries") { DictionaryView() }
                    NavigationLink("Equalizer") { EqualizerView(store: store) }
                    NavigationLink("Back up and restore settings") { BackupView(store: store) }
                }

                Section("Use ReLoq C as a system voice") {
                    Text(Self.instructions)
                    Button("Refresh system voice list") {
                        AVSpeechSynthesisProviderVoice.updateSpeechVoices()
                    }
                }
            }
            .navigationTitle("ReLoq C")
            #if os(macOS)
            .formStyle(.grouped)
            #endif
        }
        .onChange(of: languageID) { _ in text = language.sample }
        .onChange(of: scenePhase) { phase in
            if phase == .active { store.reload() }
        }
    }

    #if os(macOS)
    private static let instructions = """
        Open System Settings, Accessibility, Spoken Content. Choose System voice, then Manage Voices, \
        and select a ReLoq voice under its language. For VoiceOver, open VoiceOver Utility, Speech, \
        and choose a ReLoq voice there. Changes apply to the next speech request.
        """
    #else
    private static let instructions = """
        Open Settings, Accessibility, VoiceOver (or Spoken Content), Speech, Voice. Choose a language \
        and select a ReLoq voice. You can add ReLoq voices to the VoiceOver rotor under Languages. \
        Changes apply to the next speech request.
        """
    #endif
}
