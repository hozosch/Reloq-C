// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// A fixed settings slot in an unsigned ReLoq distribution. Only replace
/// its blank contents and the two ZIP checksums, never extract an archive
/// or modify an installed bundle. Signing always follows personalization.
enum ReLoqVoicePackage {
    static let resource = "ReLoqVoiceSettings.json"
    private static let path = Data(("Payload/ReLoq C.app/PlugIns/ReLoqVoices.appex/" + resource).utf8)
    private static let capacity = 65536
    enum Failure: Error { case invalidTemplate, tooLarge }

    private static func crc32(_ data: Data) -> UInt32 {
        var crc = UInt32.max
        for byte in data {
            crc ^= UInt32(byte)
            for _ in 0..<8 { crc = (crc >> 1) ^ ((crc & 1) == 1 ? 0xedb88320 : 0) }
        }
        return ~crc
    }

    static func personalized(_ input: Data, settings: ReLoqSettings) throws -> Data {
        guard input.count < 128 * 1024 * 1024, input.startIndex == 0 else { throw Failure.tooLarge }
        let trailer = input.count - 22
        let central = trailer - path.count - 46
        func field(_ index: Int, _ bytes: Int = 4) -> Int {
            var value = 0
            for i in 0..<bytes { value |= Int(input[index + i]) << (8 * i) }
            return value
        }
        // This is the exact layout produced by tools/apple/voice_template.py.
        guard central >= 0, field(trailer) == 0x06054b50, field(trailer + 20, 2) == 0,
              field(central) == 0x02014b50, field(central + 8) == 0,
              field(central + 20) == capacity, field(central + 24) == capacity,
              field(central + 28) == path.count, field(central + 32, 2) == 0,
              input[(central + 46)..<trailer] == path else { throw Failure.invalidTemplate }
        let local = field(central + 42)
        let start = local + 30 + path.count
        let end = start + capacity
        guard end <= central, end == field(trailer + 16), field(local) == 0x04034b50,
              field(local + 6) == 0, field(local + 18) == capacity, field(local + 22) == capacity,
              field(local + 26) == path.count, input[(local + 30)..<start] == path,
              input[start..<end].allSatisfy({ $0 == 32 }) else { throw Failure.invalidTemplate }
        var encoded = try JSONEncoder().encode(settings)
        guard encoded.count <= capacity else { throw Failure.tooLarge }
        encoded.append(Data(repeating: 32, count: capacity - encoded.count))
        let checksum = crc32(encoded)
        var output = input
        output.replaceSubrange(start..<end, with: encoded)
        for offset in [local + 14, central + 16] {
            for i in 0..<4 { output[offset + i] = UInt8(truncatingIfNeeded: checksum >> (8 * i)) }
        }
        return output
    }

    // Only the installed extension reads the bundled profile. Live shared
    // settings take precedence. Cache the immutable resource once per launch.
    static let bundled: ReLoqSettings? = {
        guard Bundle.main.bundleURL.pathExtension == "appex",
              let url = Bundle.main.url(forResource: resource, withExtension: nil),
              let data = try? Data(contentsOf: url), data.count == capacity, data.first == 123 else { return nil }
        return try? ReLoqSettings.imported(data)
    }()
}
