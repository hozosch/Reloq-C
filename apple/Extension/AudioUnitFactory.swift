// Principal class of the speech synthesis Audio Unit extension.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import AVFoundation
import CoreAudioKit

#if os(macOS)
import AppKit
private typealias PlatformView = NSView
#else
import UIKit
private typealias PlatformView = UIView
#endif

public final class AudioUnitFactory: AUViewController, AUAudioUnitFactory {
    private var audioUnit: AUAudioUnit?

    public override func loadView() {
        view = PlatformView()
    }

    public func createAudioUnit(with componentDescription: AudioComponentDescription) throws -> AUAudioUnit {
        let unit = try ReLoqAudioUnit(componentDescription: componentDescription, options: [])
        audioUnit = unit
        return unit
    }
}
