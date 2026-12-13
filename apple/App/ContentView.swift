// Settings and test screen of the ReLoq C app.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import AVFoundation
import SwiftUI

struct ContentView: View {
    @State private var settings = ReLoqSettings.load()
    @State private var languageID = ReLoqCatalog.languages[0].id
    @State private var presetID = ReLoqCatalog.presets[0].id
    @State private var text = "Hello, this is ReLoq C speaking."
    @StateObject private var speaker = TestSpeaker()

    private var language: ReLoqLanguage {
        ReLoqCatalog.languages.first { $0.id == languageID } ?? ReLoqCatalog.languages[0]
    }

    private var preset: ReLoqPreset {
        ReLoqCatalog.presets.first { $0.id == presetID } ?? ReLoqCatalog.presets[0]
    }

    var body: some View {
        #if os(iOS)
        NavigationStack {
            form.navigationTitle("ReLoq C")
        }
        #else
        form.formStyle(.grouped)
        #endif
    }

    private var form: some View {
        Form {
            Section("Try a voice") {
                Picker("Language", selection: $languageID) {
                    ForEach(ReLoqCatalog.languages) { Text($0.name).tag($0.id) }
                }
                Picker("Voice", selection: $presetID) {
                    ForEach(ReLoqCatalog.presets) { Text($0.name).tag($0.id) }
                }
                TextField("Test text", text: $text, axis: .vertical)
                    .lineLimit(2...6)
                HStack {
                    Button(speaker.speaking ? "Stop" : "Read test text") {
                        if speaker.speaking {
                            speaker.stop()
                        } else {
                            speaker.speak(text, language: language, preset: preset, settings: settings)
                        }
                    }
                    if speaker.failed {
                        Text("Speech failed").foregroundStyle(.red)
                    }
                }
            }

            Section {
                LabeledContent("Speed") {
                    Stepper("\(settings.speed)", value: $settings.speed, in: 0...250, step: 5)
                }
                LabeledContent("Pitch offset") {
                    Stepper("\(settings.pitchOffset)", value: $settings.pitchOffset, in: -50...50, step: 2)
                }
                LabeledContent("Volume") {
                    Stepper("\(settings.volume)", value: $settings.volume, in: 0...100, step: 5)
                }
                Picker("Sample rate", selection: $settings.sampleRateHertz) {
                    ForEach(ReLoqCatalog.sampleRates) { Text("\($0.hertz) Hz").tag($0.hertz) }
                }
            } header: {
                Text("Voice")
            } footer: {
                Text("Speed is the native ECI speed (0–250) used at the screen reader's normal rate; "
                     + "VoiceOver and apps scale it. A new sample rate applies once the system reloads "
                     + "the voice, for example after switching voices or restarting VoiceOver.")
            }

            Section("Reading") {
                Toggle("Abbreviation dictionary", isOn: $settings.abbreviations)
                Toggle("Phrase prediction", isOn: $settings.phrasePrediction)
                Toggle("Split compound words", isOn: $settings.wordSegmentation)
                Toggle("Split CamelCase words", isOn: $settings.camelCase)
                Toggle("Native question melody", isOn: $settings.originalQuestions)
                Picker("Shorten pauses", selection: $settings.pauseMode) {
                    Text("Never").tag(0)
                    Text("At the end only").tag(1)
                    Text("Always").tag(2)
                }
                LabeledContent("Pitch decline") {
                    Stepper("\(settings.pitchDeclination)", value: $settings.pitchDeclination, in: 0...100, step: 4)
                }
            }

            Section("Use ReLoq C as a system voice") {
                Text(Self.instructions)
                Button("Refresh system voice list") {
                    AVSpeechSynthesisProviderVoice.updateSpeechVoices()
                }
            }
        }
        .onChange(of: settings) { newValue in
            newValue.save()
        }
    }

    #if os(macOS)
    private static let instructions = """
        Open System Settings, Accessibility, Spoken Content. Choose System voice, then Manage Voices, \
        and select a ReLoq voice under its language. For VoiceOver, open VoiceOver Utility, Speech, \
        and choose a ReLoq voice there.
        """
    #else
    private static let instructions = """
        Open Settings, Accessibility, VoiceOver (or Spoken Content), Speech, Voice. Choose a language \
        and select a ReLoq voice. You can also add ReLoq voices to the VoiceOver rotor under Languages.
        """
    #endif
}
