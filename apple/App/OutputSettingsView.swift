// Sample rate, pauses, acoustic timing and text analysis options.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import SwiftUI

struct OutputSettingsView: View {
    @ObservedObject var store: SettingsStore
    @AppStorage("testLanguage") private var languageID = ReLoqCatalog.defaultLanguage.id

    private func pauseValue(_ index: Int) -> Binding<Int> {
        let language = ReLoqCatalog.languages.first { $0.id == languageID } ?? ReLoqCatalog.defaultLanguage
        return Binding(get: { store.settings.pauseValue(index, dialect: language.dialect) },
                       set: { store.settings.setPauseValue($0, index: index, dialect: language.dialect) })
    }

    private func originalClock(_ language: ReLoqLanguage) -> Binding<Bool> {
        Binding(get: { store.settings.originalClockLocales.contains(language.locale) },
                set: { enabled in
                    if enabled {
                        store.settings.originalClockLocales.insert(language.locale)
                    } else {
                        store.settings.originalClockLocales.remove(language.locale)
                    }
                })
    }

    var body: some View {
        Form {
            Section {
                Picker("Sample rate", selection: $store.settings.sampleRateHertz) {
                    ForEach(ReLoqCatalog.sampleRates) { rate in
                        Text(rate.hertz % 1000 == 0 ? "\(rate.hertz / 1000) kHz"
                             : String(format: "%.3g kHz", Double(rate.hertz) / 1000)).tag(rate.hertz)
                    }
                }
                Toggle("Mellow mode (16 kHz and above)", isOn: $store.settings.mellowMode)
                Picker("Shorten pauses", selection: $store.settings.pauseMode) {
                    Text("Never").tag(0)
                    Text("Only at text end").tag(1)
                    Text("Always").tag(2)
                    Text("Custom").tag(3)
                }
                if store.settings.pauseMode == 3 {
                    Text("Enter 0 to 5000 ms at ECI speed 50. Pauses follow the speech rate.")
                        .font(.footnote)
                    let labels = ["Period", "Colon", "Exclamation mark", "Question mark",
                                  "Comma", "Semicolon", "Opening parenthesis", "Closing parenthesis",
                                  "Dash", "Other pauses"]
                    ForEach(labels.indices, id: \.self) { i in
                        IntegerField(title: labels[i] + " (ms)", value: pauseValue(i),
                                     range: 0...5000)
                    }
                }
            } header: {
                Text("Output")
            } footer: {
                Text("The voice uses the selected synthesis rate for the next speech request.")
            }

            Section("Reading") {
                Picker("Number reading", selection: $store.settings.numberMode) {
                    Text("Value").tag(0)
                    Text("Digits").tag(1)
                    Text("Automatic").tag(2)
                }
                if store.settings.numberMode == 1 {
                    Stepper("Read individual digits from \(store.settings.digitThreshold) digits",
                            value: $store.settings.digitThreshold, in: 1...20)
                }
                Toggle("Use abbreviation dictionary", isOn: $store.settings.abbreviations)
                Toggle("Phrase prediction", isOn: $store.settings.phrasePrediction)
                    .accessibilityHint("Can add pauses between words even without punctuation.")
                Toggle("Use original question intonation", isOn: $store.settings.originalQuestions)
                Toggle("Split unfamiliar English words", isOn: $store.settings.wordSegmentation)
                Toggle("Split camel-case words (all languages)", isOn: $store.settings.camelCase)
                Toggle("Process ECI tags", isOn: $store.settings.processTags)
                Toggle("Ignore SSML tags in text", isOn: $store.settings.ignoreSSML)
                Toggle("Read punctuation", isOn: $store.settings.readPunctuation)
                if store.settings.readPunctuation {
                    Picker("Punctuation level", selection: $store.settings.punctuationLevel) {
                        Text("None").tag(0)
                        Text("Some").tag(1)
                        Text("Most").tag(2)
                        Text("All").tag(3)
                        Text("Custom").tag(4)
                    }
                    if store.settings.punctuationLevel == 4 {
                        TextField("Characters to read", text: $store.settings.customPunctuation)
                            .autocorrectionDisabled()
                            .accessibilityLabel("Characters to read")
                    }
                }
            }

            Section {
                Toggle("Summarize repeated symbols", isOn: $store.settings.smartSymbols)
                Toggle("Read emoji", isOn: $store.settings.readEmoji)
                Toggle("Summarize repeated emoji", isOn: $store.settings.smartEmoji)
                    .disabled(!store.settings.readEmoji)
            }

            Section {
                ForEach(ReLoqCatalog.languages) { language in
                    Toggle(language.name, isOn: originalClock(language))
                }
            } header: {
                Text("Original Eloquence acoustic timing (5 ms)")
            } footer: {
                Text("Selected languages use the original 5 ms acoustic clock; the others use 1 ms controls.")
            }
        }
        .navigationTitle("Output and reading")
        #if os(macOS)
        .formStyle(.grouped)
        #endif
    }
}
