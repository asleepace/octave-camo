#if canImport(Darwin)
import Darwin
#elseif canImport(Glibc)
import Glibc
#elseif canImport(Musl)
import Musl
#elseif canImport(WASILibc)
import WASILibc
#endif

/// Removes what the check finds. Every long tone the attacker's tracker or the line integrator
/// reports, at any frequency the check looks at (40 Hz–8 kHz), is replaced along its path by noise
/// at the level of the spectrum just beside it; then the check looks again, up to `passes` times.
///
/// The other stages each remove what their own detector sees (tone subtraction below 1 kHz, the
/// flyby search below ~600 Hz base frequency). Real recordings carry lines they
/// miss: faint car tones the subtraction's tracker never targets, an electrical whine at 5 kHz, an
/// engine's fan tone at 1–2 kHz sweeping with a climbing jet. This stage is driven by the check itself, so what the
/// page counts is what gets removed.
///
/// Noise fill can't be undone (the tone's samples are gone, not masked), and a strip a few bins
/// wide is little of the sound. It does remove held musical notes and other tones the check finds
/// alike (see docs/PLAN.md: the music policy).
public struct LineFill: ScrubStage {
    var step: ScrubStep { .lines }

    /// Rounds of check → fill.
    public var passes = 2
    /// Extra half-width of the strip beyond the window's main lobe, Hz, plus `relativeMargin` of
    /// the frequency: room for the path's tracking error.
    public var marginHz = 2.0
    public var relativeMargin = 0.002
    /// The attacker model that decides what to fill (the same check the page counts with).
    public var check = FlybyAnalyzer()
    /// Leave lines that are a voice's harmonics (see `voiceTest`). A voice's harmonics read as long tones when the
    /// same pitch recurs, but they aren't a location clue, and filling them dulls speech; the pitch
    /// tracker already rejects steady engine tones and long glides.
    public var keepVoice = true
    public var voiceToleranceHz = 9.0
    public var pitch = PitchTracker()
    /// Secret unless set (`NoiseKey`); set it only to reproduce a run.
    public var seed = NoiseKey.random()
    /// How the fill's level is read. Experimental: none is shown better than `.median` on
    /// plane-free real audio yet (OPEN_QUESTIONS.md, "Is the fill neutral on real backgrounds?").
    /// `.median`: the bins 2–4 half-widths beside the strip, their median power over ln 2 (right
    /// for noise whose power is exponential). `.logMean`: their mean log power, so the fill's
    /// expected log power (what the attacker averages, in dB) equals theirs whatever their
    /// distribution. `.binTime`: each filled bin takes the power of the same bin at another moment
    /// (within `binTimeSeconds`, outside the strip, at most 10× that bin's median, so a loud line
    /// crossing it later isn't copied in), at a random phase; the attacker scales each bin by its own
    /// median over time, so a bin's own over-time distribution is what it reads as neutral. The cap
    /// drops 0.1 % of plain noise's draws (negligible), and lets through lines under 10 dB.
    /// `.shift`: each filled cell takes the same bin's complex value from another moment (about
    /// `binTimeSeconds` away, outside the strip, under the same cap), so neighbouring filled cells
    /// keep real noise's correlations. Cells drawn independently (the other levels) read spikier
    /// than real noise to an attacker with its own STFT: same median, a fatter upper tail (white
    /// noise, filled cells: 99.9th percentile of the whitened excess 10.0 → 10.4 dB).
    public enum Level: String { case median, logMean, binTime, shift }
    public var binTimeSeconds = 7.5
    public var level = Level.median

    public init() {}

    /// FFT size: the power of two at least 0.15 s long (8192 at 48 kHz, 4096 at 16 kHz).
    static func fftSize(sampleRate: Int) -> Int {
        var size = 256
        while Double(size) < 0.15 * Double(sampleRate) { size *= 2 }
        return size
    }

    public func process(_ x: [Double], sampleRate: Int) -> (output: [Double], summary: String) {
        var y = x, rng = seed.stream(.lines)
        var found: [Int] = [], filled = 0, voiced = 0
        for _ in 0..<max(passes, 0) {
            let lines = check.lines(in: Audio(sampleRate: sampleRate, channels: [y]))
            var all = lines.tracked + lines.integrated
            if keepVoice && !all.isEmpty {
                let isVoice = voiceTest(y, sampleRate: sampleRate)
                let before = all.count
                all.removeAll(where: isVoice)
                voiced += before - all.count
            }
            found.append(all.count)
            if all.isEmpty { break }
            for line in all where fill(&y, line, sampleRate: sampleRate, rng: &rng) { filled += 1 }
        }
        let rounds = found.map(String.init).joined(separator: " → ")
        let voice = voiced > 0 ? "; kept \(voiced) that follow a voice" : ""
        return (y, "lines: filled \(filled) line(s) the check found (\(rounds) per pass)\(voice)")
    }

    /// A test for "this line is a voice's": the pitch is tracked every 20 ms over the clip. Over the
    /// line's span, at least a quarter of the frames must be voiced, and in at least a fifth of those
    /// one of the pitch's first four harmonics must sit on the line (within `voiceToleranceHz` or 2 %).
    /// Span-wide, not point by point: a line the integrator finds in speech is a pitch the voice
    /// keeps returning to, not one it holds. Four harmonics at most, so a plane tone that happens to
    /// cross a voice's dense upper harmonics isn't excused.
    func voiceTest(_ y: [Double], sampleRate: Int) -> (Track) -> Bool {
        let step = 0.02, duration = Double(y.count) / Double(sampleRate)
        let times = Array(stride(from: 0.0, to: duration, by: step))
        let f0 = pitch.track(y, sampleRate: sampleRate, at: times)
        let tolerance = voiceToleranceHz
        return { line in
            guard let t0 = line.times.first, let t1 = line.times.last, !f0.isEmpty else { return false }
            let i0 = max(0, Int((t0 / step).rounded(.down))), i1 = min(f0.count - 1, Int((t1 / step).rounded(.up)))
            guard i1 >= i0 else { return false }
            var voiced = 0, on = 0
            for i in i0...i1 where f0[i] > 0 {
                voiced += 1
                let f = Self.interpolate(line, at: min(max(Double(i) * step, t0), t1))
                if (1...4).contains(where: { abs(f - Double($0) * f0[i]) <= max(tolerance, 0.02 * f) }) { on += 1 }
            }
            return 4 * voiced >= (i1 - i0 + 1) && 5 * on >= voiced && voiced > 0
        }
    }

    /// Replaces one line's strip with matched noise. Returns false when there was nothing to fill.
    func fill(_ y: inout [Double], _ line: Track, sampleRate: Int, rng: inout some RandomNumberGenerator) -> Bool {
        guard let st = strip(line, sampleRate: sampleRate, count: y.count) else { return false }
        let (t0, t1, sr, binHz, frameSeconds, half, side, a, lo) = (st.t0, st.t1, st.sr, st.binHz, st.frameSeconds, st.half, st.side, st.a, st.lo)
        let band = BandSTFT(y[st.a..<st.b], size: st.size, hop: st.size / 4, lo: st.lo, hi: st.hi)
        let W = band.width, F = band.frames
        var power = [Double](repeating: 0, count: F * W)
        for i in 0..<(F * W) { power[i] = band.re[i] * band.re[i] + band.im[i] * band.im[i] }
        var outRe = band.re, outIm = band.im
        let gain = (band.overlapPower / band.windowPower).squareRoot()
        let fade = 0.5 * frameSeconds
        var changed = false
        var sideBins: [Double] = []
        sideBins.reserveCapacity(5 * 4 * side)

        // For `.binTime`: where the strip is in each frame, and each bin's median outside it.
        var centre = [Double](repeating: .nan, count: F), binMedian = [Double](repeating: 0, count: W)
        let reachFrames = Int((binTimeSeconds * sr / Double(st.size / 4)).rounded())
        if level == .binTime || level == .shift {
            for m in 0..<F {
                let t = (Double(a) + Double(band.center(of: m))) / sr
                if max(t0 - t, t - t1, 0) < fade { centre[m] = Self.interpolate(line, at: min(max(t, t0), t1)) / binHz - Double(lo) }
            }
            var col: [Double] = []
            col.reserveCapacity(F)
            for k in 0..<W {
                col.removeAll(keepingCapacity: true)
                for m in 0..<F where !(abs(Double(k) - centre[m]) <= Double(half + 1)) { col.append(power[m * W + k]) }
                binMedian[k] = col.isEmpty ? 0 : DSP.median(col[...])
            }
        }

        // For `.shift`: the strip's time offsets to copy from, tried in turn per cell.
        // (Drawn only for `.shift`, so the other levels keep their outputs.)
        let lag = level == .shift ? max(1, Int((Double(reachFrames) * (0.5 + 0.5 * rng.uniform(0...1))).rounded())) : 0
        let lags = [lag, -lag, 2 * lag, -2 * lag, lag / 2, -(lag / 2)].filter { $0 != 0 }
        for m in 0..<F {
            let t = (Double(a) + Double(band.center(of: m))) / sr
            // Weight in time: 1 along the line, a raised cosine to 0 over half a frame beyond its ends.
            let beyond = max(t0 - t, t - t1, 0)
            if beyond >= fade { continue }
            let wt = beyond == 0 ? 1 : 0.5 + 0.5 * cos(Double.pi * beyond / fade)
            let f = Self.interpolate(line, at: min(max(t, t0), t1))
            let c = f / binHz - Double(lo)
            guard c >= Double(side), c < Double(W - side) else { continue }   // the side bins reach c ± side

            // The local floor: bins 2–4 half-widths beside the strip, over ±2 frames.
            sideBins.removeAll(keepingCapacity: true)
            for mm in max(0, m - 2)...min(F - 1, m + 2) {
                for k in 0..<W {
                    let d = abs(Double(k) - c)
                    if d >= Double(2 * half + 1) && d <= Double(side) { sideBins.append(power[mm * W + k]) }
                }
            }
            guard !sideBins.isEmpty else { continue }
            let meanPower: Double
            switch level {
            case .median:
                // Hann-windowed noise: the median of an exponential (|X|²) is ln 2 of its mean.
                meanPower = DSP.median(sideBins[...]) / log(2.0)
            case .logMean:
                // An exponential's mean log is ln(mean) − γ: the noise whose log power averages theirs.
                var sum = 0.0, n = 0
                for v in sideBins where v > 0 { sum += log(v); n += 1 }
                guard n > 0 else { continue }
                meanPower = exp(sum / Double(n) + 0.5772156649015329)
            case .binTime, .shift:
                meanPower = DSP.median(sideBins[...]) / log(2.0)   // fallback only
            }
            let amp = (meanPower / 2).squareRoot() * gain

            let kLo = max(0, Int((c - Double(half) - 1).rounded(.down))), kHi = min(W - 1, Int((c + Double(half) + 1).rounded(.up)))
            for k in kLo...kHi {
                let d = abs(Double(k) - c)
                let wk = d <= Double(half) ? 1.0 : max(0, 1 - (d - Double(half)))
                let w = wt * wk
                if w <= 0 { continue }
                let i = m * W + k
                let keep = (1 - w).squareRoot(), use = w.squareRoot()
                if level == .shift, let src = lags.lazy.map({ m + $0 }).first(where: { mm in
                    mm >= 0 && mm < F && !(abs(Double(k) - centre[mm]) <= Double(half + 1))
                        && power[mm * W + k] <= 10 * binMedian[k] }) {
                    outRe[i] = keep * band.re[i] + use * band.re[src * W + k]
                    outIm[i] = keep * band.im[i] + use * band.im[src * W + k]
                } else if level == .binTime, let p = Self.sameBin(k, m, power: power, W: W, F: F, centre: centre, half: half,
                                                            median: binMedian[k], reach: reachFrames, rng: &rng) {
                    let mag = p.squareRoot() * gain, phase = 2 * Double.pi * rng.uniform(0...1)
                    outRe[i] = keep * band.re[i] + use * mag * cos(phase)
                    outIm[i] = keep * band.im[i] + use * mag * sin(phase)
                } else {
                    outRe[i] = keep * band.re[i] + use * amp * rng.normal()
                    outIm[i] = keep * band.im[i] + use * amp * rng.normal()
                }
                changed = true
            }
        }
        guard changed else { return false }
        let delta = band.change(re: outRe, im: outIm)
        for i in 0..<delta.count { y[a + i] += delta[i] }
        return true
    }

    /// The power of bin k at a random other frame within `reach`, outside the strip and at most
    /// `cap`× the bin's median (nil after a dozen misses).
    static func sameBin(_ k: Int, _ m: Int, power: [Double], W: Int, F: Int, centre: [Double], half: Int,
                        median: Double, reach: Int, cap: Double = 10, rng: inout some RandomNumberGenerator) -> Double? {
        guard reach > 0, median > 0 else { return nil }
        for _ in 0..<12 {
            let mm = m + Int((rng.uniform(0...1) * Double(2 * reach + 1)).rounded(.down)) - reach
            guard mm >= 0, mm < F, mm != m else { continue }
            if abs(Double(k) - centre[mm]) <= Double(half + 1) { continue }
            let p = power[mm * W + k]
            if p <= cap * median { return p }
        }
        return nil
    }

    /// Where a line's strip lies: the STFT size, the strip's half-width and the side band (bins),
    /// the stretch of samples [a, b) and the bins [lo, hi) it reaches.
    struct Strip { let t0, t1, sr, binHz, frameSeconds: Double; let size, half, side, a, b, lo, hi: Int }

    func strip(_ line: Track, sampleRate: Int, count: Int) -> Strip? {
        guard let t0 = line.times.first, let t1 = line.times.last, !line.frequencies.isEmpty else { return nil }
        let sr = Double(sampleRate), size = Self.fftSize(sampleRate: sampleRate)
        let binHz = sr / Double(size), frameSeconds = Double(size) / sr

        // How wide: the Hann main lobe (±2 bins), the tracking margin, and the sweep within a frame.
        var slope = 0.0
        for i in 1..<max(line.times.count, 1) where line.times[i] > line.times[i - 1] {
            slope = max(slope, abs(line.frequencies[i] - line.frequencies[i - 1]) / (line.times[i] - line.times[i - 1]))
        }
        let top = line.maxFrequency
        let half = 2 + Int(((marginHz + relativeMargin * top + 0.5 * slope * frameSeconds) / binHz).rounded(.up))
        let side = 4 * half + 3

        // The stretch: the line plus a frame and a half either side (the fill fades in and out over half a frame).
        let a = max(0, Int(((t0 - 1.5 * frameSeconds) * sr).rounded(.down)))
        let b = min(count, Int(((t1 + 1.5 * frameSeconds) * sr).rounded(.up)))
        guard b - a > size / 2 else { return nil }
        let lo = max(1, Int((line.minFrequency / binHz).rounded(.down)) - side)
        let hi = min(size / 2, Int((line.maxFrequency / binHz).rounded(.up)) + side + 1)
        guard hi - lo > 2 * side else { return nil }
        return Strip(t0: t0, t1: t1, sr: sr, binHz: binHz, frameSeconds: frameSeconds, size: size, half: half, side: side, a: a, b: b, lo: lo, hi: hi)
    }

    /// Raises one line's strip by `gainDB`: the sound already there, louder (no new tone), over the
    /// same strip a fill would replace, faded in the same way. Returns false when there was nothing.
    func amplify(_ y: inout [Double], _ line: Track, gainDB: Double, sampleRate: Int) -> Bool {
        guard gainDB > 0, let st = strip(line, sampleRate: sampleRate, count: y.count) else { return false }
        let band = BandSTFT(y[st.a..<st.b], size: st.size, hop: st.size / 4, lo: st.lo, hi: st.hi)
        let W = band.width, F = band.frames, g = pow(10, gainDB / 20) - 1, fade = 0.5 * st.frameSeconds
        var outRe = band.re, outIm = band.im, changed = false
        for m in 0..<F {
            let t = (Double(st.a) + Double(band.center(of: m))) / st.sr
            let beyond = max(st.t0 - t, t - st.t1, 0)
            if beyond >= fade { continue }
            let wt = beyond == 0 ? 1 : 0.5 + 0.5 * cos(Double.pi * beyond / fade)
            let c = Self.interpolate(line, at: min(max(t, st.t0), st.t1)) / st.binHz - Double(st.lo)
            guard c >= Double(st.side), c < Double(W - st.side) else { continue }
            let kLo = max(0, Int((c - Double(st.half) - 1).rounded(.down))), kHi = min(W - 1, Int((c + Double(st.half) + 1).rounded(.up)))
            for k in kLo...kHi {
                let d = abs(Double(k) - c)
                let w = wt * (d <= Double(st.half) ? 1.0 : max(0, 1 - (d - Double(st.half))))
                if w <= 0 { continue }
                let i = m * W + k, scale = 1 + w * g
                outRe[i] = band.re[i] * scale
                outIm[i] = band.im[i] * scale
                changed = true
            }
        }
        guard changed else { return false }
        let delta = band.change(re: outRe, im: outIm)
        for i in 0..<delta.count { y[st.a + i] += delta[i] }
        return true
    }

    /// The line's frequency at time t (linear between its frames; t inside its span).
    static func interpolate(_ line: Track, at t: Double) -> Double {
        let ts = line.times, fs = line.frequencies
        guard ts.count > 1 else { return fs[0] }
        var j = 1
        while j < ts.count - 1 && ts[j] < t { j += 1 }
        let span = ts[j] - ts[j - 1]
        if span <= 0 { return fs[j] }
        let u = min(max((t - ts[j - 1]) / span, 0), 1)
        return fs[j - 1] + u * (fs[j] - fs[j - 1])
    }
}
