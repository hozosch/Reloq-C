// Principal class of the speech synthesis Audio Unit extension.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import AVFoundation

/// The extension has no user interface, so it registers on the plain
/// com.apple.AudioUnit extension point, which speech synthesis providers use.
public final class AudioUnitFactory: NSObject, AUAudioUnitFactory {
    private var audioUnit: AUAudioUnit?

    public func beginRequest(with context: NSExtensionContext) {}

    @objc public func createAudioUnit(with componentDescription: AudioComponentDescription) throws -> AUAudioUnit {
        let unit = try ReLoqAudioUnit(componentDescription: componentDescription, options: [])
        audioUnit = unit
        return unit
    }
}
