// Speed, pitch, volume and the editable voice presets.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import SwiftUI

struct VoiceSettingsView: View {
    @ObservedObject var store: SettingsStore
    @State private var presetID = ReLoqCatalog.presets[0].id
    @State private var resetMessage = ""

    private var preset: ReLoqPreset {
        ReLoqCatalog.presets.first { $0.id == presetID } ?? ReLoqCatalog.presets[0]
    }

    /// The selected preset's editable values.
    private var voice: Binding<ReLoqVoiceSettings> {
        Binding(get: { store.settings.voice(preset) },
                set: { store.settings.setVoice($0, for: preset) })
    }

    var body: some View {
        Form {
            Section {
                Toggle("Control speed through VoiceOver and apps", isOn: $store.settings.systemRate)
                if store.settings.systemRate {
                    Toggle("Rate boost", isOn: $store.settings.rateBoost)
                } else {
                    Picker("Speed scale", selection: $store.settings.speedWpmMode) {
                        Text("ECI speed (0–250)").tag(false)
                        Text("Words per minute (1–6000)").tag(true)
                    }
                    if store.settings.speedWpmMode {
                        IntegerField(title: "Words per minute", value: $store.settings.manualWpm, range: 1...6000)
                    } else {
                        NumberSetting(title: "ECI speed", value: $store.settings.manualSpeed, range: 0...250)
                    }
                }
            } header: {
                Text("Speed")
            } footer: {
                Text("When speed follows VoiceOver and apps, their normal rate is native speed 55 and twice "
                     + "the rate is about twice as fast. Rate boost multiplies the requested rate by 1.6. "
                     + "Words per minute are approximate and depend on the language, word lengths and pauses.")
            }

            Section("Pitch and volume") {
                Toggle("Control pitch through VoiceOver and apps", isOn: $store.settings.systemPitch)
                Toggle("Control volume through VoiceOver and apps", isOn: $store.settings.systemVolume)
                Picker("Volume boost", selection: $store.settings.volumeGainDb) {
                    Text("Off").tag(0)
                    ForEach(ReLoqSettings.volumeBoostSteps, id: \.self) { Text("+\($0) dB").tag($0) }
                }
                NumberSetting(title: "Pitch decline", value: $store.settings.pitchDeclination, range: 0...100, unit: "%")
            }

            Section {
                Picker("Voice to edit", selection: $presetID) {
                    ForEach(ReLoqCatalog.presets) { Text($0.name).tag($0.id) }
                }
                Picker("Pitch scale", selection: voice.pitchHertzMode) {
                    Text("Native (0–100)").tag(false)
                    Text("Hertz").tag(true)
                }
                if voice.wrappedValue.pitchHertzMode {
                    IntegerField(title: "Base pitch in hertz", value: voice.pitchHertz, range: 1...24000)
                } else {
                    NumberSetting(title: "Pitch", value: voice.pitch, range: 0...100)
                }
                NumberSetting(title: "Inflection", value: voice.inflection, range: 0...100)
                NumberSetting(title: "Volume", value: voice.volume, range: 0...100)
                Picker("Voice model", selection: voice.gender) {
                    Text("Male").tag(0)
                    Text("Female").tag(1)
                }
                NumberSetting(title: "Head size", value: voice.headSize, range: 0...100)
                NumberSetting(title: "Roughness", value: voice.roughness, range: 0...100)
                NumberSetting(title: "Breathiness", value: voice.breathiness, range: 0...100)
                Button("Reset \(preset.name) to its defaults") {
                    if voice.wrappedValue == ReLoqVoiceSettings(preset) {
                        resetMessage = "\(preset.name) already uses its defaults."
                    } else {
                        voice.wrappedValue = ReLoqVoiceSettings(preset)
                        resetMessage = "\(preset.name) was reset."
                    }
                    announce(resetMessage)
                }
                if !resetMessage.isEmpty {
                    Text(resetMessage).font(.footnote)
                }
            } header: {
                Text("Voices")
            } footer: {
                Text("Each ReLoq voice, such as ReLoq \(preset.name), uses its own values in every language.")
            }
        }
        .navigationTitle("Voice settings")
        #if os(macOS)
        .formStyle(.grouped)
        #endif
        .onChange(of: presetID) { _ in resetMessage = "" }
    }
}
