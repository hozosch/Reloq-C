// Swift wrapper around the ReLoq C ECI core.
//
// A ReLoqEngine is not thread-safe: create and use it on one serial queue.
// Only `cancel()` may be called from any thread.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Foundation
import os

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
}

private let reloqCallback: @convention(c) (UnsafeMutableRawPointer?, Int32, Int32,
                                           UnsafeMutableRawPointer?) -> Int32 = { _, message, parameter, context in
    guard let context else { return ECI.dataProcessed }
    let engine = Unmanaged<ReLoqEngine>.fromOpaque(context).takeUnretainedValue()
    return engine.receive(message: message, count: parameter)
}

final class ReLoqEngine {
    static let bufferSamples = 2048

    let sampleRate: ReLoqSampleRate
    private var handles: [Int32: UnsafeMutableRawPointer] = [:]
    private let buffer: UnsafeMutablePointer<Int16>
    private let cancelled = OSAllocatedUnfairLock(initialState: false)
    private var output: ((UnsafeBufferPointer<Int16>) -> Void)?

    init(sampleRate: ReLoqSampleRate) {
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
    func cancel() {
        cancelled.withLock { $0 = true }
    }

    var isCancelled: Bool { cancelled.withLock { $0 } }

    /// Synthesizes `pieces` and passes 16-bit mono PCM to `output` as it is
    /// produced. Returns false if the engine failed or the call was cancelled.
    @discardableResult
    func speak(_ pieces: [ReLoqSpeechPiece], language: ReLoqLanguage, preset: ReLoqPreset,
               settings: ReLoqSettings, output: @escaping (UnsafeBufferPointer<Int16>) -> Void) -> Bool {
        cancelled.withLock { $0 = false }
        guard let handle = handle(for: language) else { return false }
        configure(handle, settings: settings)
        self.output = output
        defer { self.output = nil }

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
                    applyVoice(handle, preset: preset, settings: settings, prosody: prosody)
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
              eciSetParam(handle, ECI.sampleRate, sampleRate.code) >= 0,
              eciSetParam(handle, ECI.processTags, 0) >= 0 else {
            _ = eciDelete(handle)
            return nil
        }
        handles[language.dialect] = handle
        return handle
    }

    private func configure(_ handle: UnsafeMutableRawPointer, settings: ReLoqSettings) {
        // Optional features: a refusal keeps the engine default.
        _ = eciSetParam(handle, ECI.dictionary, settings.abbreviations ? 0 : 1)
        _ = eciSetParam(handle, ECI.phrasePrediction, settings.phrasePrediction ? 1 : 0)
        _ = eciSetParam(handle, ECI.originalQuestions, settings.originalQuestions ? 1 : 0)
        _ = eciSetParam(handle, ECI.pitchDeclination, Int32(settings.pitchDeclination))
        _ = eciSetParam(handle, ECI.mellowMode, 0)
        _ = eciSetParam(handle, ECI.pauseMode, Int32(settings.pauseMode))
        _ = eciSetParam(handle, ECI.acousticClock, 2)
        _ = eciSetParam(handle, ECI.wordSegmentation, settings.wordSegmentation ? 1 : 0)
        _ = eciSetParam(handle, ECI.camelCase, settings.camelCase ? 1 : 0)
    }

    private func applyVoice(_ handle: UnsafeMutableRawPointer, preset: ReLoqPreset,
                            settings: ReLoqSettings, prosody: ReLoqProsody) {
        func clamp(_ value: Double, _ upper: Int32) -> Int32 {
            guard value.isFinite else { return 0 }
            return Int32(min(max(value.rounded(), 0), Double(upper)))
        }
        let pitch = Double(preset.pitch + Int32(settings.pitchOffset)) * prosody.pitch
        let volume = Double(settings.volume) * Double(preset.volume) / 100 * prosody.volume
        let speed = Double(settings.speed) * prosody.rate
        _ = eciSetParam(handle, ECI.gender, preset.gender)
        _ = eciSetParam(handle, ECI.headSize, preset.headSize)
        _ = eciSetParam(handle, ECI.roughness, preset.roughness)
        _ = eciSetParam(handle, ECI.breathiness, preset.breathiness)
        _ = eciSetParam(handle, ECI.nativePitch, clamp(pitch, 100))
        _ = eciSetParam(handle, ECI.nativeInflection, preset.inflection)
        _ = eciSetParam(handle, ECI.nativeVolume, clamp(volume, 100))
        _ = eciSetParam(handle, ECI.nativeSpeed, clamp(speed, 250))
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
