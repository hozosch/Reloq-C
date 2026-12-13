// Three-band equalizer with presets and five advanced peaking filters.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import SwiftUI

struct EqualizerView: View {
    @ObservedObject var store: SettingsStore

    /// Shows the preset's bands; changing one switches to the custom preset.
    private func band(_ keyPath: WritableKeyPath<ReLoqSettings, Int>,
                      _ value: @escaping ((low: Int, mid: Int, high: Int)) -> Int) -> Binding<Int> {
        Binding(get: {
            let settings = store.settings
            return value(settings.equalizerPreset.bands
                ?? (low: settings.customLow, mid: settings.customMid, high: settings.customHigh))
        }, set: { newValue in
            var settings = store.settings
            if let bands = settings.equalizerPreset.bands {
                settings.customLow = bands.low
                settings.customMid = bands.mid
                settings.customHigh = bands.high
            }
            settings[keyPath: keyPath] = newValue
            settings.equalizerPreset = .custom
            store.settings = settings
        })
    }

    private var isDefault: Bool {
        let settings = store.settings
        return !settings.equalizerEnabled && settings.equalizerPreset == .balanced
            && settings.customLow == 0 && settings.customMid == 0 && settings.customHigh == 0
            && settings.filters == ReLoqSettings.defaultFilters
    }

    var body: some View {
        Form {
            Section {
                Toggle("Enable equalizer", isOn: $store.settings.equalizerEnabled)
            }

            Section("Tone") {
                Picker("Preset", selection: $store.settings.equalizerPreset) {
                    ForEach(ReLoqEqualizerPreset.allCases) { Text($0.name).tag($0) }
                }
                NumberSetting(title: "Bass", value: band(\.customLow) { $0.low }, range: -12...12, unit: "dB")
                NumberSetting(title: "Midrange", value: band(\.customMid) { $0.mid }, range: -12...12, unit: "dB")
                NumberSetting(title: "Treble", value: band(\.customHigh) { $0.high }, range: -12...12, unit: "dB")
            }
            .disabled(!store.settings.equalizerEnabled)

            ForEach(store.settings.filters.indices, id: \.self) { index in
                Section {
                    Toggle("Enable filter \(index + 1)", isOn: $store.settings.filters[index].enabled)
                    IntegerField(title: "Frequency (Hz)", value: $store.settings.filters[index].frequency,
                                 range: 1...24000)
                    NumberSetting(title: "Gain", value: $store.settings.filters[index].gain,
                                  range: -12...12, unit: "dB")
                    NumberSetting(title: "Width", value: $store.settings.filters[index].width,
                                  range: 10...400, step: 5, unit: "% of an octave")
                } header: {
                    Text("Advanced filter \(index + 1)")
                } footer: {
                    if index == store.settings.filters.count - 1 {
                        Text("Filters above half the sample rate have no effect.")
                    }
                }
                .disabled(!store.settings.equalizerEnabled)
            }

            Section {
                Button("Reset equalizer") {
                    if isDefault {
                        announce("The equalizer already uses its defaults.")
                        return
                    }
                    var settings = store.settings
                    settings.equalizerEnabled = false
                    settings.equalizerPreset = .balanced
                    settings.customLow = 0
                    settings.customMid = 0
                    settings.customHigh = 0
                    settings.filters = ReLoqSettings.defaultFilters
                    store.settings = settings
                    announce("The equalizer was reset.")
                }
            }
        }
        .navigationTitle("Equalizer")
        #if os(macOS)
        .formStyle(.grouped)
        #endif
    }
}
