// The ReLoq C speech synthesis provider for iOS and macOS.
//
// The system creates this Audio Unit when an app, VoiceOver or Spoken
// Content selects a ReLoq voice. Each request is synthesized on a
// background queue while the render block hands over audio as it's produced.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import AVFoundation

/// Float PCM shared between the synthesis queue and the render thread.
///
/// The system pulls a speech provider's audio faster than real time and
/// queues it for playback, so any silence the render block made up while
/// waiting for synthesis would be played: as gaps, or as delay before the
/// first word. The render block therefore waits for real audio instead. The
/// engine runs about a hundred times faster than real time, so the wait is a
/// millisecond or two.
final class ReLoqPCMStream: @unchecked Sendable {
    /// Longest wait for synthesis before the render block gives up and
    /// returns silence, so a stalled engine can't hang the host.
    static let maximumWait: TimeInterval = 2

    private let condition = NSCondition()
    private var samples: [Float] = []
    private var readIndex = 0
    private var generation = 0
    private var finished = true

    /// Discards queued audio and returns the token for a new request.
    func begin() -> Int {
        condition.lock()
        defer { condition.unlock() }
        generation &+= 1
        samples.removeAll(keepingCapacity: true)
        readIndex = 0
        finished = false
        condition.broadcast()
        return generation
    }

    /// Discards queued audio and marks the stream finished.
    func cancel() {
        condition.lock()
        defer { condition.unlock() }
        generation &+= 1
        samples.removeAll(keepingCapacity: true)
        readIndex = 0
        finished = true
        condition.broadcast()
    }

    func append(_ pcm: UnsafeBufferPointer<Int16>, token: Int) {
        condition.lock()
        defer { condition.unlock() }
        guard generation == token else { return }
        if readIndex > 65536, readIndex * 2 > samples.count {
            samples.removeFirst(readIndex)
            readIndex = 0
        }
        samples.reserveCapacity(samples.count + pcm.count)
        for sample in pcm {
            samples.append(Float(sample) / 32768)
        }
        condition.broadcast()
    }

    func finish(token: Int) {
        condition.lock()
        defer { condition.unlock() }
        if generation == token {
            finished = true
        }
        condition.broadcast()
    }

    /// Copies `count` frames, waiting for synthesis to produce them. Fewer
    /// frames are returned only at the end of a request, or if synthesis
    /// stalls past `maximumWait`. Also returns whether the request is
    /// complete with nothing left to play.
    func read(into destination: UnsafeMutablePointer<Float>, count: Int) -> (frames: Int, complete: Bool) {
        condition.lock()
        defer { condition.unlock() }
        let deadline = Date(timeIntervalSinceNow: Self.maximumWait)
        while samples.count - readIndex < count, !finished {
            if !condition.wait(until: deadline) { break }
        }
        let frames = min(samples.count - readIndex, count)
        if frames > 0 {
            samples.withUnsafeBufferPointer { source in
                destination.update(from: source.baseAddress! + readIndex, count: frames)
            }
            readIndex += frames
        }
        return (frames, finished && readIndex >= samples.count)
    }
}

public final class ReLoqAudioUnit: AVSpeechSynthesisProviderAudioUnit {
    private let format: AVAudioFormat
    private let outputBus: AUAudioUnitBus
    private var busArray: AUAudioUnitBusArray!
    private let stream = ReLoqPCMStream()
    private let queue = DispatchQueue(label: "org.reloq.tts.synthesis", qos: .userInteractive)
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
                voice.version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "2.6.2"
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
                // Synthesis stalled past the maximum wait: keep the host
                // going with silence rather than hang it.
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
        let request = engine.cancel()
        let token = stream.begin()
        let ssml = speechRequest.ssmlRepresentation
        let voiceIdentifier = speechRequest.voice.identifier
        let engine = self.engine
        let stream = self.stream
        let hostRate = Int(format.sampleRate)
        queue.async {
            guard request == engine.requestGeneration else { return }
            let pieces = ReLoqSSMLReader.pieces(from: ssml)
            let (language, preset) = ReLoqCatalog.resolve(voiceIdentifier: voiceIdentifier)
            defer { stream.finish(token: token) }
            let settings = ReLoqSettings.load()
            let rate = ReLoqCatalog.sampleRate(hertz: settings.sampleRateHertz)
            let converter = ReLoqRateConverter(source: rate.hertz, target: hostRate)
            engine.useSampleRate(converter == nil
                ? ReLoqCatalog.sampleRate(hertz: hostRate) : rate)
            let append: (UnsafeBufferPointer<Int16>) -> Void = { pcm in
                stream.append(pcm, token: token)
            }
            let complete = engine.speak(pieces, language: language, preset: preset,
                                        settings: settings, request: request) { pcm in
                if let converter = converter { converter.push(pcm, output: append) }
                else { append(pcm) }
            }
            if complete { converter?.finish(output: append) }
        }
    }

    public override func cancelSpeechRequest() {
        engine.cancel()
        stream.cancel()
    }
}
