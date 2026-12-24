// Swift wrapper around the ReLoq C ECI core.
//
// A ReLoqEngine is not thread-safe: create and use it on one serial queue.
// Cancellation and requestGeneration are safe across queues.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Foundation

/// ECI message, return and parameter numbers from include/reloq_eci.h.
private enum ECI {
    static let waveformBuffer: Int32 = 0
    static let dataProcessed: Int32 = 1
    static let dataAbort: Int32 = 2

    static let sampleRate: Int32 = 5
    static let dictionary: Int32 = 3
    static let phrasePrediction: Int32 = 11
    static let voiceMode: Int32 = 0x1003
    static let voiceGeneric: Int32 = 1
    static let nativeSpeed: Int32 = 0x1007
    static let nativePitch: Int32 = 0x1008
    static let nativeInflection: Int32 = 0x1009
    static let nativeVolume: Int32 = 0x100a
    static let processTags: Int32 = 0x100b
    static let ignoreSSML: Int32 = 0x1037
    static let repeatCounts: Int32 = 0x1038
    static let numberReading: Int32 = 0x1039
    static let digitThreshold: Int32 = 0x103a
    static let readEmoji: Int32 = 0x103b
    static let punctuation: Int32 = 0x103d
    static let punctuationBase: Int32 = 0x1100
    static let pausePeriod: Int32 = 0x1040
    static let pauseMode: Int32 = 0x100c
    static let headSize: Int32 = 0x100d
    static let roughness: Int32 = 0x100e
    static let breathiness: Int32 = 0x100f
    static let gender: Int32 = 0x1010
    static let originalQuestions: Int32 = 0x1015
    static let mellowMode: Int32 = 0x1016
    static let acousticClock: Int32 = 0x101b
    static let wordSegmentation: Int32 = 0x101c
    static let camelCase: Int32 = 0x101d
    static let pitchDeclination: Int32 = 0x1036
    static let realWorldUnits: Int32 = 8
    static let nativeWpm: Int32 = 0x1017
    static let eqLow: Int32 = 0x1018
    static let eqMid: Int32 = 0x1019
    static let eqHigh: Int32 = 0x101a
    static let eqFilterBase: Int32 = 0x1020
    static let pitchBaseline: Int32 = 2
}

private let reloqCallback: @convention(c) (UnsafeMutableRawPointer?, Int32, Int32,
                                           UnsafeMutableRawPointer?) -> Int32 = { _, message, parameter, context in
    guard let context else { return ECI.dataProcessed }
    let engine = Unmanaged<ReLoqEngine>.fromOpaque(context).takeUnretainedValue()
    return engine.receive(message: message, count: parameter)
}

final class ReLoqEngine {
    static let bufferSamples = 2048

    private(set) var sampleRate: ReLoqSampleRate

    /// Called only between utterances on the serial synthesis queue.
    /// Keep the cancellation generation even if the native handles change.
    func useSampleRate(_ rate: ReLoqSampleRate) {
        guard rate != sampleRate else { return }
        for handle in handles.values { _ = eciDelete(handle) }
        handles.removeAll()
        applied.removeAll()
        sampleRate = rate
    }
    private let dictionaryRoot: URL?
    private var applied: [Int32: UUID] = [:]
    private var handles: [Int32: UnsafeMutableRawPointer] = [:]
    private let buffer: UnsafeMutablePointer<Int16>
    private let stateLock = NSLock()
    private var generation: UInt64 = 0
    private var activeGeneration: UInt64 = 0
    private var output: ((UnsafeBufferPointer<Int16>) -> Void)?

    init(sampleRate: ReLoqSampleRate, dictionaryRoot: URL? = DictionarySnapshot.sharedRoot) {
        self.dictionaryRoot = dictionaryRoot
        self.sampleRate = sampleRate
        buffer = .allocate(capacity: Self.bufferSamples)
        buffer.initialize(repeating: 0, count: Self.bufferSamples)
    }

    deinit {
        for handle in handles.values {
            _ = eciDelete(handle)
        }
        buffer.deallocate()
    }

    /// Stops the current `speak` call at its next audio buffer.
    @discardableResult
    func cancel() -> UInt64 {
        stateLock.withLock {
            generation &+= 1
            return generation
        }
    }

    var requestGeneration: UInt64 { stateLock.withLock { generation } }
    var isCancelled: Bool { stateLock.withLock { activeGeneration != generation } }

    /// Synthesizes `pieces` and passes 16-bit mono PCM to `output` as it is
    /// produced. Returns false if the engine failed or the call was cancelled.
    @discardableResult
    func speak(_ pieces: [ReLoqSpeechPiece], language: ReLoqLanguage, preset: ReLoqPreset,
               settings: ReLoqSettings, request: UInt64? = nil,
               output: @escaping (UnsafeBufferPointer<Int16>) -> Void) -> Bool {
        // A request can be cancelled while it is still waiting on the
        // serial queue. Starting that request must never clear a later cancel.
        let current = stateLock.withLock {
            activeGeneration = request ?? generation
            return activeGeneration == generation
        }
        guard current else { return false }
        guard let handle = handle(for: language) else { return false }
        refreshDictionaries(handle, language.dialect)
        configure(handle, language: language, settings: settings)
        var limiter = settings.volumeGainDb > 0
            ? ReLoqVolumeGain(decibels: settings.volumeGainDb, sampleRate: sampleRate.hertz) : nil
        if limiter != nil {
            self.output = { pcm in
                let boosted = limiter!.process(pcm)
                boosted.withUnsafeBufferPointer { output($0) }
            }
        } else {
            self.output = output
        }
        defer { self.output = nil }
        let voice = settings.voice(preset)

        var pendingProsody: ReLoqProsody?
        var ok = true
        for piece in pieces {
            if isCancelled { ok = false; break }
            switch piece {
            case let .text(text, characters, prosody):
                if text.allSatisfy(\.isWhitespace) && !characters { continue }
                if let pending = pendingProsody, pending != prosody {
                    ok = synthesize(handle)
                    pendingProsody = nil
                    if !ok { break }
                }
                if pendingProsody == nil {
                    applyVoice(handle, voice: voice, settings: settings, prosody: prosody)
                    pendingProsody = prosody
                }
                let utf8 = Array(text.utf8)
                if utf8.isEmpty { continue }
                let added = utf8.withUnsafeBytes { bytes in
                    eciAddTextUtf8(handle, bytes.baseAddress, bytes.count, characters ? 1 : 0)
                }
                if added == 0 { ok = false }
            case let .pause(seconds):
                if pendingProsody != nil {
                    ok = synthesize(handle)
                    pendingProsody = nil
                    if !ok { break }
                }
                emitSilence(seconds: seconds)
            }
            if !ok { break }
        }
        if ok, pendingProsody != nil {
            ok = synthesize(handle)
        }
        if !ok {
            _ = eciClearInput(handle)
        }
        if ok, !isCancelled, limiter != nil {
            let tail = limiter!.finish()
            tail.withUnsafeBufferPointer { output($0) }
        }
        return ok && !isCancelled
    }

    // MARK: Callback

    fileprivate func receive(message: Int32, count: Int32) -> Int32 {
        if isCancelled { return ECI.dataAbort }
        if message == ECI.waveformBuffer, count > 0, count <= Self.bufferSamples {
            output?(UnsafeBufferPointer(start: buffer, count: Int(count)))
        }
        return isCancelled ? ECI.dataAbort : ECI.dataProcessed
    }

    // MARK: Engine handles

    private func handle(for language: ReLoqLanguage) -> UnsafeMutableRawPointer? {
        if let handle = handles[language.dialect] { return handle }
        guard let handle = eciNewEx(language.dialect) else { return nil }
        eciRegisterCallback(handle, reloqCallback, Unmanaged.passUnretained(self).toOpaque())
        guard eciSetOutputBuffer(handle, Int32(Self.bufferSamples), buffer) > 0,
              eciSetParam(handle, ECI.voiceMode, ECI.voiceGeneric) >= 0,
              eciSetParam(handle, ECI.sampleRate, sampleRate.code) >= 0 else {
            _ = eciDelete(handle)
            return nil
        }
        handles[language.dialect] = handle
        return handle
    }

    // Never download or merge on the synthesis queue. A failed atomic
    // native load keeps the previous worker and will be retried next time.
    private func refreshDictionaries(_ handle: UnsafeMutableRawPointer, _ dialect: Int32) {
        guard let root = dictionaryRoot, let prefix = DictionarySnapshot.prefixes[dialect],
              let snapshot = try? DictionarySnapshot.read(root) else { return }
        let needed = snapshot.volumes.filter { $0.hasPrefix(prefix) }
        if needed.isEmpty {
            if applied[dialect] != nil && eciSetDictionaryPath(handle, nil) != 0 {
                applied[dialect] = nil
            }
        } else if applied[dialect] != snapshot.id {
            let folder = snapshot.directory(root)
            guard needed.allSatisfy({ FileManager.default.isReadableFile(atPath: folder.appendingPathComponent($0).path) }) else { return }
            if folder.path.withCString({ eciSetDictionaryPath(handle, $0) }) != 0 {
                applied[dialect] = snapshot.id
            }
        }
    }

    private func configure(_ handle: UnsafeMutableRawPointer, language: ReLoqLanguage,
                           settings: ReLoqSettings) {
        // A refusal keeps the engine default for that feature.
        _ = eciSetParam(handle, ECI.pauseMode, Int32(settings.pauseMode))
        if settings.pauseMode == 3 {
            for (offset, value) in settings.pauseMilliseconds.enumerated() {
                _ = eciSetParam(handle, ECI.pausePeriod + Int32(offset), Int32(value))
            }
        }
        _ = eciSetParam(handle, ECI.punctuation, settings.punctuationMode)
        if settings.punctuationMode == 5 {
            var index: Int32 = 0
            for mark in settings.customPunctuation.unicodeScalars.prefix(128) where mark.value > 32 {
                _ = eciSetParam(handle, ECI.punctuationBase + index, Int32(mark.value))
                index += 1
            }
            if index < 128 { _ = eciSetParam(handle, ECI.punctuationBase + index, 0) }
        }
        _ = eciSetParam(handle, ECI.readEmoji, settings.readEmoji ? 1 : 0)
        _ = eciSetParam(handle, ECI.processTags, settings.processTags ? 1 : 0)
        _ = eciSetParam(handle, ECI.ignoreSSML, settings.ignoreSSML ? 1 : 0)
        _ = eciSetParam(handle, ECI.repeatCounts, settings.repeatCounts)
        _ = eciSetParam(handle, ECI.numberReading, Int32(settings.numberMode))
        _ = eciSetParam(handle, ECI.digitThreshold, Int32(settings.digitThreshold))
        _ = eciSetParam(handle, ECI.dictionary, settings.abbreviations ? 0 : 1)
        _ = eciSetParam(handle, ECI.phrasePrediction, settings.phrasePrediction ? 1 : 0)
        _ = eciSetParam(handle, ECI.originalQuestions, settings.originalQuestions ? 1 : 0)
        _ = eciSetParam(handle, ECI.mellowMode, settings.mellowMode ? 1 : 0)
        let bands = settings.equalizerBands
        _ = eciSetParam(handle, ECI.eqLow, Int32(bands.low + 12))
        _ = eciSetParam(handle, ECI.eqMid, Int32(bands.mid + 12))
        _ = eciSetParam(handle, ECI.eqHigh, Int32(bands.high + 12))
        for (index, filter) in settings.filters.prefix(5).enumerated() {
            let base = ECI.eqFilterBase + Int32(index * 4)
            _ = eciSetParam(handle, base, settings.equalizerEnabled && filter.enabled ? 1 : 0)
            _ = eciSetParam(handle, base + 1, Int32(filter.frequency))
            _ = eciSetParam(handle, base + 2, Int32(filter.gain + 12))
            _ = eciSetParam(handle, base + 3, Int32(filter.width))
        }
        _ = eciSetParam(handle, ECI.acousticClock, settings.usesOriginalClock(language) ? 1 : 0)
        _ = eciSetParam(handle, ECI.wordSegmentation, settings.wordSegmentation ? 1 : 0)
        _ = eciSetParam(handle, ECI.camelCase, settings.camelCase ? 1 : 0)
        _ = eciSetParam(handle, ECI.pitchDeclination, Int32(settings.pitchDeclination))
    }

    private func applyVoice(_ handle: UnsafeMutableRawPointer, voice: ReLoqVoiceSettings,
                            settings: ReLoqSettings, prosody: ReLoqProsody) {
        func clamp(_ value: Double, _ lower: Int32, _ upper: Int32) -> Int32 {
            guard value.isFinite else { return lower }
            return Int32(min(max(value.rounded(), Double(lower)), Double(upper)))
        }
        _ = eciSetParam(handle, ECI.gender, Int32(voice.gender))
        _ = eciSetParam(handle, ECI.headSize, Int32(voice.headSize))
        let pitchFactor = settings.systemPitch ? prosody.pitch : 1
        var pitchSet = false
        if voice.pitchHertzMode {
            // Hertz travel through the standard voice parameter in real-world units.
            let hertz = clamp(Double(voice.pitchHertz) * pitchFactor, 1, 24000)
            if eciSetParam(handle, ECI.realWorldUnits, 1) >= 0 {
                pitchSet = eciSetVoiceParam(handle, 0, ECI.pitchBaseline, hertz) >= 0
                _ = eciSetParam(handle, ECI.realWorldUnits, 0)
            }
        }
        if !pitchSet {
            #if os(iOS)
            let pitch = ReLoqVoiceMath.mobilePitch(voice.pitch, factor: pitchFactor)
            #else
            let pitch = ReLoqVoiceMath.scaledPitch(voice.pitch, factor: pitchFactor)
            #endif
            _ = eciSetParam(handle, ECI.nativePitch, Int32(pitch))
        }
        _ = eciSetParam(handle, ECI.nativeInflection, Int32(voice.inflection))
        _ = eciSetParam(handle, ECI.roughness, Int32(voice.roughness))
        _ = eciSetParam(handle, ECI.breathiness, Int32(voice.breathiness))
        let volumeFactor = settings.systemVolume ? prosody.volume : 1
        _ = eciSetParam(handle, ECI.nativeVolume, clamp(Double(voice.volume) * volumeFactor, 0, 100))
        let speed: Int
        if settings.systemRate {
            speed = ReLoqVoiceMath.targetSpeed(prosody.rate * (settings.rateBoost ? 1.6 : 1))
        } else {
            speed = settings.manualSpeed
        }
        _ = eciSetParam(handle, ECI.nativeSpeed, Int32(speed))
        let wpm = !settings.systemRate && settings.speedWpmMode ? settings.manualWpm : 0
        _ = eciSetParam(handle, ECI.nativeWpm, Int32(wpm))
    }

    private func synthesize(_ handle: UnsafeMutableRawPointer) -> Bool {
        if isCancelled { return false }
        return eciSynthesize(handle) != 0 && !isCancelled
    }

    private func emitSilence(seconds: Double) {
        guard let output else { return }
        var remaining = Int(seconds * Double(sampleRate.hertz))
        let zeros = [Int16](repeating: 0, count: Self.bufferSamples)
        zeros.withUnsafeBufferPointer { silence in
            while remaining > 0, !isCancelled {
                let count = min(remaining, silence.count)
                output(UnsafeBufferPointer(rebasing: silence[0..<count]))
                remaining -= count
            }
        }
    }
}
