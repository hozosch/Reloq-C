// SPDX-License-Identifier: GPL-3.0-or-later
import SwiftUI
import UniformTypeIdentifiers

struct DictionaryView: View {
    @State private var active = DictionarySnapshot()
    @State private var language = ReLoqCatalog.defaultLanguage
    @State private var volume = "main"
    @State private var busy = false
    @State private var importing = false
    @State private var replacing = false
    @State private var removing: String?
    @State private var status = ""

    private var name: String {
        (DictionarySnapshot.prefixes[language.dialect] ?? "") + volume + ".dic"
    }

    private func report(_ message: String) {
        status = message
        announce(message)
    }

    private func change(source: DictionarySnapshot.Source? = nil, update: Bool = false,
                        personal: String? = nil, file: URL? = nil) {
        guard !busy else { return }
        busy = true
        status = update ? "Checking for updates…" : "Preparing dictionaries…"
        Task { @MainActor in
            defer { busy = false }
            do {
                let previous = active
                active = try await DictionaryStore.shared.apply(source: source, update: update,
                                                                 personalName: personal, file: file)
                if update && active.revision == previous.revision {
                    report("Dictionaries are up to date.")
                } else {
                    report("Dictionaries saved. Changes apply to the next utterance.")
                }
            } catch {
                report(error.localizedDescription + " The previous dictionaries are unchanged.")
            }
        }
    }

    var body: some View {
        Form {
            Section {
                Picker("Dictionary source", selection: Binding(
                    get: { active.source }, set: { change(source: $0) })) {
                    Text("Off").tag(DictionarySnapshot.Source.off)
                    Text("Community, German and US English").tag(DictionarySnapshot.Source.community)
                    Text("Alternative, US English and Spanish (Spain)").tag(DictionarySnapshot.Source.alternative)
                }
                if active.source != .off {
                    Text("Installed revision: " + String(active.revision.prefix(10)))
                    Button("Check for updates and install") { change(update: true) }
                }
            } header: {
                Text("Shared dictionaries")
            } footer: {
                Text("Community dictionaries are included. Selecting the alternative source for the first time downloads it from GitHub. Updates are manual. No speech text is sent.")
            }
            Section {
                Picker("Language", selection: $language) {
                    ForEach(ReLoqCatalog.languages) { Text($0.name).tag($0) }
                }
                Picker("Dictionary type", selection: $volume) {
                    Text("Main").tag("main")
                    Text("Root").tag("Root")
                    Text("Abbreviations").tag("abbr")
                }
                Button("Import ECI dictionary…") {
                    if active.personal.contains(name) { replacing = true } else { importing = true }
                }
                ForEach(active.personal, id: \.self) { item in
                    Button("Remove " + item, role: .destructive) { removing = item }
                }
            } header: {
                Text("Personal dictionaries")
            } footer: {
                Text("Import a native .dic file with a tab between each word and its pronunciation. ReLoq keeps one copy per language and type. Personal entries take priority and remain active when shared dictionaries are off.")
            }
            if busy { ProgressView() }
            if !status.isEmpty { Text(status) }
        }
        .disabled(busy)
        .navigationTitle("Pronunciation dictionaries")
        #if os(macOS)
        .formStyle(.grouped)
        #endif
        .task {
            do { active = try await DictionaryStore.shared.current() }
            catch { report(error.localizedDescription) }
        }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.data]) { result in
            switch result {
            case .success(let url): change(personal: name, file: url)
            case .failure(let error): report(error.localizedDescription)
            }
        }
        .confirmationDialog("Replace the personal copy of " + name + "?", isPresented: $replacing,
                            titleVisibility: .visible) {
            Button("Choose replacement…", role: .destructive) { importing = true }
        }
        .confirmationDialog("Remove this personal dictionary?", isPresented: Binding(
            get: { removing != nil }, set: { if !$0 { removing = nil } }),
            titleVisibility: .visible, presenting: removing) { item in
                Button("Remove " + item, role: .destructive) { change(personal: item) }
        }
    }
}
