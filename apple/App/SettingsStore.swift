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
    @Published var settings: ReLoqSettings {
        didSet {
            // Assigning inside didSet does not call the observer again.
            var clamped = settings
            clamped.clamp()
            if clamped != settings { settings = clamped }
            if settings != oldValue { settings.save() }
        }
    }

    init() {
        settings = ReLoqSettings.load()
    }

    /// Re-reads the settings, for example after the app returns to the foreground.
    func reload() {
        let stored = ReLoqSettings.load()
        if stored != settings { settings = stored }
    }
}
