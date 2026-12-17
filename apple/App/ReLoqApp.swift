// ReLoq C companion app for iOS and macOS: settings and a test reader.
// The voices themselves live in the speech synthesis extension.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import AVFoundation
import SwiftUI

@main
struct ReLoqApp: App {
    init() {
        // Ask the system to reload the extension's voice list.
        AVSpeechSynthesisProviderVoice.updateSpeechVoices()
    }

    var body: some Scene {
        WindowGroup {
            ContentView()
        }
        #if os(macOS)
        .defaultSize(width: 560, height: 720)
        #endif
    }
}
