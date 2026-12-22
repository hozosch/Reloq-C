// Rate and pitch mapping shared with the Android app
// (android/java/org/reloq/tts/VoiceSettings.java) and its volume limiter
// (VolumeGain.java).
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Foundation

enum ReLoqVoiceMath {
    /// Duration scale per native speed, from `time_scale` in
    /// src/reloq_voice_controls.c.
    private static let speeds: [Int] = [40, 50, 64, 69, 87, 98, 105, 110, 127, 143, 156, 175, 203, 225, 250]
    private static let times: [Double] = [
        24431.0 / 20042.0, 1.0, 15213.0 / 20042.0, 14025.0 / 20042.0, 9845.0 / 20042.0,
        7645.0 / 20042.0, 6809.0 / 20042.0, 6061.0 / 20042.0, 4455.0 / 20042.0,
        3289.0 / 20042.0, 2563.0 / 20042.0, 1837.0 / 20042.0, 1320.0 / 20042.0,
        1056.0 / 20042.0, 979.0 / 20042.0,
    ]

    /// Native speed used at the client's normal rate.
    static let normalSpeed = 55

    static func timeScale(_ speed: Int) -> Double {
        let speed = min(max(speed, 40), 250)
        for index in 1..<speeds.count where speed <= speeds[index] {
            let t = Double(speed - speeds[index - 1]) / Double(speeds[index] - speeds[index - 1])
            return exp(log(times[index - 1]) * (1 - t) + log(times[index]) * t)
        }
        return times[times.count - 1]
    }

    /// Native speed (40...250) that speaks `ratio` times as fast as normal.
    static func targetSpeed(_ ratio: Double) -> Int {
        guard ratio.isFinite, ratio > 0 else { return normalSpeed }
        let wanted = timeScale(normalSpeed) / ratio
        var low = 40, high = 250
        while low < high {
            let mid = (low + high) / 2
            if timeScale(mid) > wanted { low = mid + 1 } else { high = mid }
        }
        if low > 40, abs(log(timeScale(low - 1) / wanted)) < abs(log(timeScale(low) / wanted)) {
            low -= 1
        }
        return low
    }

    static func pitchHertz(native value: Int) -> Double {
        35.11023877 + 4.889761232 * pow(2, 0.06306456 * Double(value))
    }

    /// Same feedback levels as Android. At Reed's baseline of 65,
    /// stronger lowering, links, ordinary speech and raised feedback
    /// correspond to 58, 60, 65 and 78 on the ECI scale.
    static func mobilePitch(_ base: Int, factor: Double) -> Int {
        let percent = factor * 100
        guard percent > 50, percent < 200 else { return scaledPitch(base, factor: factor) }
        if percent == 100 { return base }
        func interpolate(_ a: Int, _ b: Int, from: Double, to: Double) -> Int {
            a + Int((Double(b - a) * (percent - from) / (to - from)).rounded())
        }
        if percent < 100 {
            let low = max(0, base - 7), link = max(0, base - 5)
            if percent < 80 {
                return interpolate(scaledPitch(base, factor: 0.5), low, from: 50, to: 80)
            }
            if percent <= 95 { return interpolate(low, link, from: 80, to: 95) }
            return interpolate(link, base, from: 95, to: 100)
        }
        let raised = min(100, base + 13)
        if percent <= 120 { return interpolate(base, raised, from: 100, to: 120) }
        return interpolate(raised, scaledPitch(base, factor: 2), from: 120, to: 200)
    }

    /// Native pitch (0...100) whose fundamental is `factor` times that of `base`.
    static func scaledPitch(_ base: Int, factor: Double) -> Int {
        guard factor.isFinite, factor > 0 else { return base }
        let desired = pitchHertz(native: base) * factor
        if desired <= pitchHertz(native: 0) { return 0 }
        let value = log((desired - 35.11023877) / 4.889761232) / log(2) / 0.06306456
        return min(max(Int(value.rounded()), 0), 100)
    }
}

/// Streaming sample-peak limiter: 2 ms lookahead and 120 ms release.
struct ReLoqVolumeGain {
    private let gain: Double
    private let release: Double
    private let lookahead: Int
    private let ceiling: Int
    private let capacity: Int
    private var pending: [Int16]
    private var peakIndices: [Int]
    private var peakValues: [Int]
    private var pendingHead = 0, pendingCount = 0, peakHead = 0, peakCount = 0
    private var index = 0, firstIndex = 0
    private var level = 1.0

    init(decibels: Int, sampleRate: Int) {
        gain = pow(10, Double(decibels) / 20)
        lookahead = max(1, sampleRate * 2 / 1000)
        release = exp(-1 / (0.120 * Double(sampleRate)))
        ceiling = Int(Double(Int16.max) * pow(10, -1.0 / 20))
        capacity = lookahead + 2
        pending = [Int16](repeating: 0, count: capacity)
        peakIndices = [Int](repeating: 0, count: capacity)
        peakValues = [Int](repeating: 0, count: capacity)
    }

    private mutating func emit(into out: inout [Int16]) {
        let sample = pending[pendingHead]
        pendingHead = (pendingHead + 1) % capacity
        pendingCount -= 1
        let current = firstIndex
        firstIndex += 1
        let peak = Double(peakValues[peakHead]) * gain
        let target = peak > Double(ceiling) ? Double(ceiling) / peak : 1
        if target < level {
            level = max(target, level - (1 - target) / Double(lookahead))
        } else {
            level = min(target, 1 - (1 - level) * release)
        }
        let magnitude = Double(abs(Int(sample))) * gain
        if magnitude * level > Double(ceiling) { level = Double(ceiling) / magnitude }
        let value = Int((Double(sample) * gain * level).rounded())
        out.append(Int16(min(max(value, -ceiling), ceiling)))
        if peakIndices[peakHead] == current {
            peakHead = (peakHead + 1) % capacity
            peakCount -= 1
        }
    }

    mutating func process(_ block: UnsafeBufferPointer<Int16>) -> [Int16] {
        var out: [Int16] = []
        out.reserveCapacity(block.count)
        for sample in block {
            let magnitude = abs(Int(sample))
            while peakCount > 0, peakValues[(peakHead + peakCount - 1) % capacity] <= magnitude {
                peakCount -= 1
            }
            let tail = (peakHead + peakCount) % capacity
            peakIndices[tail] = index
            index += 1
            peakValues[tail] = magnitude
            peakCount += 1
            pending[(pendingHead + pendingCount) % capacity] = sample
            pendingCount += 1
            if pendingCount > lookahead { emit(into: &out) }
        }
        return out
    }

    mutating func finish() -> [Int16] {
        var out: [Int16] = []
        while pendingCount > 0 { emit(into: &out) }
        return out
    }
}
