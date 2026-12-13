// The ReLoq C speech synthesis provider for iOS and macOS.
//
// The system creates this Audio Unit when an app, VoiceOver or Spoken
// Content selects a ReLoq voice. Each request is synthesized on a
// background queue while the render block plays the audio produced so far.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import AVFoundation
import os

/// Float PCM shared between the synthesis queue and the render thread.
final class ReLoqPCMStream: @unchecked Sendable {
    private struct State {
        var samples: [Float] = []
        var readIndex = 0
        var generation = 0
        var finished = true
    }

    private let state = OSAllocatedUnfairLock(initialState: State())

    /// Discards queued audio and returns the token for a new request.
    func begin() -> Int {
        state.withLockUnchecked { state in
            state.generation &+= 1
            state.samples.removeAll(keepingCapacity: true)
            state.readIndex = 0
            state.finished = false
            return state.generation
        }
    }

    /// Discards queued audio and marks the stream finished.
    func cancel() {
        state.withLockUnchecked { state in
            state.generation &+= 1
            state.samples.removeAll(keepingCapacity: true)
            state.readIndex = 0
            state.finished = true
        }
    }

    func append(_ pcm: UnsafeBufferPointer<Int16>, token: Int) {
        state.withLockUnchecked { state in
            guard state.generation == token else { return }
            if state.readIndex > 65536, state.readIndex * 2 > state.samples.count {
                state.samples.removeFirst(state.readIndex)
                state.readIndex = 0
            }
            state.samples.reserveCapacity(state.samples.count + pcm.count)
            for sample in pcm {
                state.samples.append(Float(sample) / 32768)
            }
        }
    }

    func finish(token: Int) {
        state.withLockUnchecked { state in
            if state.generation == token {
                state.finished = true
            }
        }
    }

    /// Copies up to `count` frames. Returns the frames copied and whether
    /// the request is complete with nothing left to play.
    func read(into destination: UnsafeMutablePointer<Float>, count: Int) -> (frames: Int, complete: Bool) {
        state.withLockUnchecked { state in
            let available = state.samples.count - state.readIndex
            let frames = min(available, count)
            if frames > 0 {
                state.samples.withUnsafeBufferPointer { source in
                    destination.update(from: source.baseAddress! + state.readIndex, count: frames)
                }
                state.readIndex += frames
            }
            return (frames, state.finished && state.readIndex >= state.samples.count)
        }
    }
}

public final class ReLoqAudioUnit: AVSpeechSynthesisProviderAudioUnit {
    private let format: AVAudioFormat
    private let outputBus: AUAudioUnitBus
    private var busArray: AUAudioUnitBusArray!
    private let stream = ReLoqPCMStream()
    private let queue = DispatchQueue(label: "org.reloq.tts.synthesis", qos: .userInitiated)
    private let engine: ReLoqEngine

    public override init(componentDescription: AudioComponentDescription,
                         options: AudioComponentInstantiationOptions = []) throws {
        let rate = ReLoqCatalog.sampleRate(hertz: ReLoqSettings.load().sampleRateHertz)
        guard let format = AVAudioFormat(commonFormat: .pcmFormatFloat32,
                                         sampleRate: Double(rate.hertz),
                                         channels: 1, interleaved: false) else {
            throw NSError(domain: NSOSStatusErrorDomain, code: Int(kAudioUnitErr_FormatNotSupported))
        }
        self.format = format
        outputBus = try AUAudioUnitBus(format: format)
        engine = ReLoqEngine(sampleRate: rate)
        try super.init(componentDescription: componentDescription, options: options)
        busArray = AUAudioUnitBusArray(audioUnit: self, busType: .output, busses: [outputBus])
    }

    public override var outputBusses: AUAudioUnitBusArray { busArray }

    public override var speechVoices: [AVSpeechSynthesisProviderVoice] {
        get { Self.voices }
        set { }
    }

    static let voices: [AVSpeechSynthesisProviderVoice] = {
        var voices: [AVSpeechSynthesisProviderVoice] = []
        for language in ReLoqCatalog.languages {
            for preset in ReLoqCatalog.presets {
                let voice = AVSpeechSynthesisProviderVoice(
                    name: ReLoqCatalog.voiceName(language, preset),
                    identifier: ReLoqCatalog.voiceIdentifier(language, preset),
                    primaryLanguages: [language.locale],
                    supportedLanguages: [language.locale])
                voice.gender = preset.gender == 0 ? .male : .female
                voice.age = preset.name.hasPrefix("Grand") ? 70 : (preset.name == "Bobby" ? 10 : 35)
                voice.version = "2.4.1"
                voices.append(voice)
            }
        }
        return voices
    }()

    public override var internalRenderBlock: AUInternalRenderBlock {
        let stream = self.stream
        return { actionFlags, _, frameCount, _, outputData, _, _ in
            let buffers = UnsafeMutableAudioBufferListPointer(outputData)
            guard let first = buffers.first, let data = first.mData else {
                return kAudioUnitErr_InvalidParameter
            }
            let requested = Int(frameCount)
            let destination = data.assumingMemoryBound(to: Float.self)
            let (frames, complete) = stream.read(into: destination, count: requested)
            if complete {
                buffers[0].mDataByteSize = UInt32(frames * MemoryLayout<Float>.size)
                actionFlags.pointee = .offlineUnitRenderAction_Complete
            } else {
                // Still synthesizing: keep the host's timeline with silence.
                if frames < requested {
                    (destination + frames).update(repeating: 0, count: requested - frames)
                }
                buffers[0].mDataByteSize = UInt32(requested * MemoryLayout<Float>.size)
            }
            for index in 1..<max(buffers.count, 1) {
                if let other = buffers[index].mData {
                    other.copyMemory(from: data, byteCount: Int(buffers[0].mDataByteSize))
                    buffers[index].mDataByteSize = buffers[0].mDataByteSize
                }
            }
            return noErr
        }
    }

    public override func synthesizeSpeechRequest(_ speechRequest: AVSpeechSynthesisProviderRequest) {
        engine.cancel()
        let token = stream.begin()
        let ssml = speechRequest.ssmlRepresentation
        let voiceIdentifier = speechRequest.voice.identifier
        let engine = self.engine
        let stream = self.stream
        queue.async {
            let pieces = ReLoqSSMLReader.pieces(from: ssml)
            let (language, preset) = ReLoqCatalog.resolve(voiceIdentifier: voiceIdentifier)
            engine.speak(pieces, language: language, preset: preset,
                         settings: ReLoqSettings.load()) { pcm in
                stream.append(pcm, token: token)
            }
            stream.finish(token: token)
        }
    }

    public override func cancelSpeechRequest() {
        engine.cancel()
        stream.cancel()
    }
}
