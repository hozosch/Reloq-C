// Observable settings for the app's screens; every change is saved at once
// so the speech extension uses it for the next utterance.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Combine
import Foundation

@MainActor
final class SettingsStore: ObservableObject {
    @Published private(set) var shared = false
    @Published var settings: ReLoqSettings {
        didSet {
            // Assigning inside didSet does not call the observer again.
            var clamped = settings
            clamped.clamp()
            if clamped != settings { settings = clamped }
            if settings != oldValue { shared = settings.save() }
        }
    }

    init() {
        settings = ReLoqSettings.load()
        // Publish old suite-only settings the first time this version opens.
        shared = settings.save()
    }

    /// Re-reads the settings, for example after the app returns to the foreground.
    func reload() {
        guard shared else {
            shared = settings.save()
            return
        }
        let stored = ReLoqSettings.load()
        if stored != settings { settings = stored }
    }

    #if os(iOS)
    var liveFolders: [ReLoqLiveFolder] {
        let result = ReLoqAppGroups.installed
        return result.selection == nil ? result.alternatives : []
    }

    var selectedFolder: String? {
        ReLoqLiveFolder.selected(in: liveFolders, defaults: .standard)?.id
    }

    func chooseFolder(_ id: String?) throws {
        do {
            try ReLoqLiveFolder.choose(id, in: liveFolders, settings: settings, defaults: .standard)
            shared = id != nil
        } catch {
            shared = settings.save()
            throw error
        }
    }

    var liveStatus: String {
        if shared {
            return selectedFolder == nil ? "Shared folder found." : "Saved in the selected folder."
        }
        if selectedFolder != nil || ReLoqSettings.appGroup != nil {
            return "The shared folder is available but saving the settings failed."
        }
        return ReLoqAppGroups.installed.message
    }
    #endif
}
