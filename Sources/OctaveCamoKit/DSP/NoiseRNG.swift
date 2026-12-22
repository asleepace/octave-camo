/// The cloak's noise is a secret. The attacker has this code and hears the regenerated low band,
/// which is the generator's output almost as drawn. If that says anything about the noise another
/// stage fills with, the attacker can predict the fill along each candidate flight's curve and look
/// for it, and the fill then points at the curve it was meant to hide (docs/EXPERIMENTS.md, "The
/// fill's noise was predictable"). So:
///
/// - the generator is one-way (ChaCha20): its output says nothing about its key or its other output;
/// - the key is 256 bits from the system's generator, so it can't be searched for;
/// - every stage, and every purpose within a stage, draws from a stream of its own (`Stream`).
///
/// `SeededRNG` (SplitMix64) is none of those. It's for synthetic scenes and tests, never for noise
/// that goes into a cloaked file.
public struct NoiseKey: Equatable, Sendable, ExpressibleByIntegerLiteral {
    /// Eight little-endian key words, as ChaCha20 takes them.
    let words: [UInt32]

    /// A fresh secret key: what every posted file must be cloaked with.
    public static func random() -> NoiseKey {
        var system = SystemRandomNumberGenerator()
        return NoiseKey(words: (0..<8).map { _ in UInt32.random(in: .min ... .max, using: &system) })
    }

    /// A reproducible key for tests and experiments. At most 64 bits, and whoever knows the seed can
    /// regenerate the noise: never for a file that will be posted.
    public init(_ seed: UInt64) {
        var expand = SeededRNG(seed: seed)
        words = (0..<4).flatMap { _ -> [UInt32] in
            let v = expand.next()
            return [UInt32(truncatingIfNeeded: v), UInt32(truncatingIfNeeded: v >> 32)]
        }
    }

    public init(integerLiteral seed: UInt64) { self.init(seed) }

    init(words: [UInt32]) {
        precondition(words.count == 8, "a key is eight words")
        self.words = words
    }

    /// What a stream is for. No two uses share one: add a case rather than reuse one, and never
    /// renumber (a seed's recorded outputs depend on them).
    enum Stream: UInt8, CaseIterable {
        case hum = 1, lowband, wobble, lines, tracks, trackTargets, trackDecoys, rankTargets, rankDecoys
    }

    /// The generator for one use. `context` tells apart uses of the same kind (one per pass, say);
    /// its low 56 bits count.
    func stream(_ use: Stream, context: UInt64 = 0) -> NoiseRNG {
        NoiseRNG(key: words, nonce: UInt64(use.rawValue) << 56 | context & 0x00FF_FFFF_FFFF_FFFF)
    }
}

/// ChaCha20 (Bernstein's original layout: a 64-bit block counter and a 64-bit nonce) as a random
/// number generator.
struct NoiseRNG: RandomNumberGenerator {
    private var state: [UInt32]
    private var block = [UInt32](repeating: 0, count: 16)
    private var at = 16

    init(key: [UInt32], nonce: UInt64, counter: UInt64 = 0) {
        state = [0x6170_7865, 0x3320_646e, 0x7962_2d32, 0x6b20_6574] + key
            + [UInt32(truncatingIfNeeded: counter), UInt32(truncatingIfNeeded: counter >> 32),
               UInt32(truncatingIfNeeded: nonce), UInt32(truncatingIfNeeded: nonce >> 32)]
    }

    mutating func next() -> UInt64 {
        if at == 16 { refill() }
        let v = UInt64(block[at]) | UInt64(block[at + 1]) << 32
        at += 2
        return v
    }

    private mutating func refill() {
        state.withUnsafeBufferPointer { s in
            block.withUnsafeMutableBufferPointer { b in
                for i in 0..<16 { b[i] = s[i] }
                @inline(__always) func quarter(_ i: Int, _ j: Int, _ k: Int, _ l: Int) {
                    b[i] = b[i] &+ b[j]; b[l] ^= b[i]; b[l] = b[l] << 16 | b[l] >> 16
                    b[k] = b[k] &+ b[l]; b[j] ^= b[k]; b[j] = b[j] << 12 | b[j] >> 20
                    b[i] = b[i] &+ b[j]; b[l] ^= b[i]; b[l] = b[l] << 8 | b[l] >> 24
                    b[k] = b[k] &+ b[l]; b[j] ^= b[k]; b[j] = b[j] << 7 | b[j] >> 25
                }
                for _ in 0..<10 {
                    quarter(0, 4, 8, 12); quarter(1, 5, 9, 13); quarter(2, 6, 10, 14); quarter(3, 7, 11, 15)
                    quarter(0, 5, 10, 15); quarter(1, 6, 11, 12); quarter(2, 7, 8, 13); quarter(3, 4, 9, 14)
                }
                for i in 0..<16 { b[i] = b[i] &+ s[i] }
            }
        }
        state[12] = state[12] &+ 1
        if state[12] == 0 { state[13] = state[13] &+ 1 }
        at = 0
    }
}
