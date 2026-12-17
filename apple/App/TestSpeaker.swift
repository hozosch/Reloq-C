// Plays test text with the linked ReLoq C engine, independent of whether
// the system has registered the extension's voices yet.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import AVFoundation
import Combine

@MainActor
final class TestSpeaker: ObservableObject {
    @Published private(set) var speaking = false
    @Published private(set) var failed = false

    private let queue = DispatchQueue(label: "org.reloq.tts.test", qos: .userInitiated)
    private let audio = AVAudioEngine()
    private let player = AVAudioPlayerNode()
    private var engine: ReLoqEngine?
    private var format: AVAudioFormat?
    private var request = 0

    init() {
        audio.attach(player)
    }

    func speak(_ text: String, language: ReLoqLanguage, preset: ReLoqPreset, settings: ReLoqSettings) {
        stop()
        let rate = ReLoqCatalog.sampleRate(hertz: settings.sampleRateHertz)
        if engine?.sampleRate != rate {
            engine = ReLoqEngine(sampleRate: rate)
        }
        guard let engine,
              let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(rate.hertz),
                                         channels: 1, interleaved: false) else { return }
        if self.format != format {
            audio.stop()
            audio.disconnectNodeOutput(player)
            audio.connect(player, to: audio.mainMixerNode, format: format)
            self.format = format
        }
        #if os(iOS)
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio)
        try? AVAudioSession.sharedInstance().setActive(true)
        #endif
        do {
            if !audio.isRunning { try audio.start() }
        } catch {
            failed = true
            return
        }
        player.play()
        request += 1
        let token = request
        speaking = true
        failed = false
        let generation = engine.requestGeneration
        let player = self.player
        queue.async { [weak self] in
            let pieces: [ReLoqSpeechPiece] = [.text(text, characters: false, prosody: ReLoqProsody())]
            let ok = engine.speak(pieces, language: language, preset: preset, settings: settings, request: generation) { pcm in
                guard let buffer = AVAudioPCMBuffer(pcmFormat: format,
                                                    frameCapacity: AVAudioFrameCount(pcm.count)),
                      let channel = buffer.floatChannelData?[0] else { return }
                for (index, sample) in pcm.enumerated() {
                    channel[index] = Float(sample) / 32768
                }
                buffer.frameLength = AVAudioFrameCount(pcm.count)
                player.scheduleBuffer(buffer)
            }
            guard generation == engine.requestGeneration else { return }
            let cancelled = engine.isCancelled
            // A final silent frame reports when playback has drained.
            if let marker = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 1) {
                marker.floatChannelData?[0][0] = 0
                marker.frameLength = 1
                player.scheduleBuffer(marker, completionCallbackType: .dataPlayedBack) { _ in
                    Task { @MainActor in self?.finished(token) }
                }
            }
            Task { @MainActor in
                guard let self, self.request == token else { return }
                self.failed = !ok && !cancelled
            }
        }
    }

    func stop() {
        request += 1
        engine?.cancel()
        player.stop()
        speaking = false
    }

    private func finished(_ token: Int) {
        if request == token {
            speaking = false
        }
    }
}
