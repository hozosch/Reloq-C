// SPDX-License-Identifier: GPL-3.0-or-later
#if canImport(AVFoundation)
import AVFoundation

/// The host negotiates one bus format when it creates the audio unit.
/// Convert on the synthesis queue only when a later request uses a new
/// engine rate. No conversion state survives cancellation or end of speech.
final class ReLoqRateConverter {
    private let converter: AVAudioConverter
    private let input: AVAudioPCMBuffer
    private let result: AVAudioPCMBuffer

    init?(source: Int, target: Int) {
        guard source != target,
              let from = AVAudioFormat(commonFormat: .pcmFormatInt16,
                  sampleRate: Double(source), channels: 1, interleaved: false),
              let to = AVAudioFormat(commonFormat: .pcmFormatInt16,
                  sampleRate: Double(target), channels: 1, interleaved: false),
              let converter = AVAudioConverter(from: from, to: to),
              let input = AVAudioPCMBuffer(pcmFormat: from, frameCapacity: 2048),
              let result = AVAudioPCMBuffer(pcmFormat: to, frameCapacity: 4096) else { return nil }
        self.converter = converter
        self.input = input
        self.result = result
    }

    func push(_ pcm: UnsafeBufferPointer<Int16>, output: (UnsafeBufferPointer<Int16>) -> Void) {
        if !pcm.isEmpty { convert(pcm, output: output) }
    }

    func finish(output: (UnsafeBufferPointer<Int16>) -> Void) {
        convert(nil, output: output)
    }

    private func convert(_ pcm: UnsafeBufferPointer<Int16>?,
                         output: (UnsafeBufferPointer<Int16>) -> Void) {
        var offset = 0
        let input = self.input
        while true {
            result.frameLength = 0
            var error: NSError?
            let status = converter.convert(to: result, error: &error) { requested, state in
                guard let pcm = pcm else {
                    state.pointee = .endOfStream
                    return nil
                }
                let n = min(pcm.count - offset, Int(requested), Int(input.frameCapacity))
                guard n > 0 else {
                    state.pointee = .noDataNow
                    return nil
                }
                input.frameLength = AVAudioFrameCount(n)
                input.int16ChannelData![0].update(from: pcm.baseAddress! + offset, count: n)
                offset += n
                state.pointee = .haveData
                return input
            }
            guard status != .error, result.frameLength > 0 else { return }
            output(UnsafeBufferPointer(start: result.int16ChannelData![0], count: Int(result.frameLength)))
            if status != .haveData { return }
        }
    }
}
#endif
