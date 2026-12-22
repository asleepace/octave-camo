import Foundation
import XCTest
@testable import OctaveCamoKit

/// The cloak's noise must not be predictable from the cloaked file (docs/EXPERIMENTS.md, "The fill's
/// noise was predictable"): the generator, its streams, and the attack itself on a cloaked clip.
final class NoiseStreamTests: XCTestCase {
    /// RFC 8439 §2.3.2's block (its 32-bit counter and 96-bit nonce laid over the original's words).
    func testIsChaCha20() {
        let key: [UInt32] = [0x0302_0100, 0x0706_0504, 0x0b0a_0908, 0x0f0e_0d0c, 0x1312_1110, 0x1716_1514, 0x1b1a_1918, 0x1f1e_1d1c]
        var g = NoiseRNG(key: key, nonce: 0x0000_0000_4a00_0000, counter: 0x0900_0000 << 32 | 1)
        let want: [UInt32] = [0xe4e7_f110, 0x1559_3bd1, 0x1fdd_0f50, 0xc471_20a3, 0xc7f4_d1c7, 0x0368_c033, 0x9aaa_2204, 0x4e6c_d4c3,
                              0x4664_82d2, 0x09aa_9f07, 0x05d7_c214, 0xa202_8bd9, 0xd19c_12b5, 0xb94e_16de, 0xe883_d0cb, 0x4e3c_50a2]
        var got: [UInt32] = []
        for _ in 0..<8 { let v = g.next(); got += [UInt32(truncatingIfNeeded: v), UInt32(truncatingIfNeeded: v >> 32)] }
        XCTAssertEqual(got, want)
        XCTAssertNotEqual(UInt32(truncatingIfNeeded: g.next()), want[0], "the counter should advance")
    }

    /// One key, every stream: no two alike, repeatable, and secret keys differ.
    func testStreamsAreSeparateAndRepeatable() {
        let key: NoiseKey = 42
        func head(_ use: NoiseKey.Stream, _ context: UInt64 = 0) -> [UInt64] { var g = key.stream(use, context: context); return (0..<64).map { _ in g.next() } }
        var seen = Set<UInt64>()
        for use in NoiseKey.Stream.allCases { for c in [0, 1] as [UInt64] { seen.formUnion(head(use, c)) } }
        XCTAssertEqual(seen.count, NoiseKey.Stream.allCases.count * 2 * 64)
        XCTAssertEqual(head(.lowband), head(.lowband))
        XCTAssertNotEqual(NoiseKey.random(), NoiseKey.random())
        XCTAssertNotEqual(ScrubPipeline().tracks.seed, ScrubPipeline().tracks.seed)
    }

    /// The attack: read the low band's noise back out of a cloaked clip (its spectrum, frame by frame in
    /// the order it was drawn), and look for the same numbers in what `tracks` filled along the
    /// curve. With one generator for every stage they were the same numbers (correlation about 0.2–0.4 at the
    /// low band's draw offset); from separate streams there's nothing at any offset.
    func testTheLowBandDoesntForetellTheFill() {
        let rate = TrackFillTests.rate, seconds = 60
        let x = DetectionScenes.white(rate * seconds, seed: 4)
        var p = ScrubPipeline()
        p.steps = [.mono, .lowband]
        p.seed = 7                               // worst case: one key for every stage
        let quiet = p.run(Audio(sampleRate: rate, channels: [x])).audio.mono
        p.tracks.expected = [TrackFillTests.expected()]
        p.tracks.forcedRests = [1_200]
        let filled = p.run(Audio(sampleRate: rate, channels: [x])).audio.mono

        // The low band as drawn: frames, then bins, real then imaginary, each bin at unit level.
        let stage = p.lowband, size = stage.fftSize, top = stage.cutoff * (1 + stage.crossover)
        let bins = Int((top / (Double(rate) / Double(size))).rounded(.up))
        let low = LowBandSTFT(quiet, size: size, hop: size / 4, bins: bins)
        var drawn = [Double](repeating: 0, count: 2 * low.frames * bins)
        for k in 0..<bins {
            var power = 0.0
            for m in 0..<low.frames {
                let re = low.re[m * bins + k], im = low.im[m * bins + k]
                power += re * re + im * im
            }
            let scale: Double = 1 / (power / Double(low.frames) + 1e-30).squareRoot()
            for m in 0..<low.frames {
                let i = m * bins + k
                drawn[2 * i] = low.re[i] * scale
                drawn[2 * i + 1] = low.im[i] * scale
            }
        }
        // What the fill put in, cell by cell in its own draw order.
        guard let line = p.tracks.track(TrackFill.Tone(pass: 0, rest: 1_200, offset: 0, z: 0, effect: 0), sampleRate: rate, count: x.count) else { return XCTFail("no track") }
        var fill = LineFill()
        fill.marginHz = p.tracks.marginHz
        fill.relativeMargin = p.tracks.relativeMargin
        guard let st = fill.strip(line, sampleRate: rate, count: x.count) else { return XCTFail("no strip") }
        let band = BandSTFT(filled[st.a..<st.b], size: st.size, hop: st.size / 4, lo: st.lo, hi: st.hi)
        var put: [Double] = []
        for m in 0..<band.frames {
            let t: Double = Double(st.a + band.center(of: m)) / st.sr
            guard t >= st.t0, t <= st.t1 else { continue }
            let c: Double = LineFill.interpolate(line, at: t) / st.binHz - Double(st.lo)
            let reach = Double(st.half) + 1
            let from = Int((c - reach).rounded(.down)), to = Int((c + reach).rounded(.up))
            for k in from...to where abs(Double(k) - c) < reach {
                put.append(band.re[m * band.width + k])
                put.append(band.im[m * band.width + k])
            }
        }
        // Over the first stretch (the draw count can slip by a cell at a frame's edge later on).
        let n = min(3_000, put.count, drawn.count - 400)
        XCTAssertGreaterThan(n, 2_000)
        func correlation(_ lag: Int) -> Double {
            var ab = 0.0, aa = 0.0, bb = 0.0
            for i in 400..<n { let a = put[i], b = drawn[i - lag]; ab += a * b; aa += a * a; bb += b * b }
            return ab / (aa * bb).squareRoot()
        }
        let strongest = (-200...200).map { abs(correlation($0)) }.max() ?? 1
        XCTAssertLessThan(strongest, 5 / Double(n - 400).squareRoot(), "the fill follows the low band's noise")
    }
}
