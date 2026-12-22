# Experiments

A lab notebook for the check (the attacker model the page counts with): what we measured, what it
means, and what to try next. The detector's design is in [ACOUSTICS.md](ACOUSTICS.md), the order
of work in [PLAN.md](PLAN.md), related work in [RESEARCH.md](RESEARCH.md). Real recordings are described here only by what they contain; they
never go into the repo.

**Catching up?** The settled results, one short section each, are in [FINDINGS.md](FINDINGS.md).
This notebook stays the complete record.

## The problem

A jet's fan tone on a real indoor phone recording (a climbing airliner about 3 km away, heard
through a closed room) swept from 1.75 to 1.0 kHz in about 25 s, up to ~55 Hz/s. A flyby fit from
the sound alone put its closest approach in the same second as the ADS-B track. The check didn't
see it: modelled, it follows a sweep like this only up to ~1.15 kHz even at 30–40 dB, and only
below 1 kHz at 20 dB. So the page could say "nothing left" with a Doppler clue in the file, and the
`lines` stage, which removes what the check finds, couldn't touch it.

## First principles

- **Coherent gain.** A steady tone gains 3 dB every time the window doubles: its energy piles into
  one bin while noise spreads.
- **Smear.** A tone sweeping s Hz/s moves s·T Hz within a window of length T; a bin is 1/T wide.
  Once s·T > 1/T the tone smears over s·T² bins and the per-bin level falls instead. The best
  plain window is T* ≈ 1/√s: 0.16 s at 40 Hz/s. The check's 1 s window is far past that.
- **Dechirping** (multiplying the frame by the conjugate chirp before the FFT, radio SETI's
  "de-Doppler") would recover the full long-window gain for a tone that stays coherent.
- **Incoherent integration.** Summing energy along a path over n frames raises a detection
  statistic by about 5·log₁₀(n) dB without needing phase coherence (radar's track-before-detect).
- **Per-frame thresholds can't see faint moving tones.** The high band needs 15 dB in one frame.

## E0 — window length, plain and dechirped (done)

Visibility of the tone along its (fitted) path: power on the path's bin over the median of bins
40–150 Hz away, median over 60–82 s. Script: scratch `e0_window.py`.

| window | modelled tone (20 dB/Hz), plain | dechirped | real recording, plain | dechirped |
| ---: | ---: | ---: | ---: | ---: |
| 0.064 s | 7.4 | 7.4 | 5.7 | 5.6 |
| 0.128 s | 9.9 | 9.9 | 6.9 | 6.9 |
| 0.256 s | 12.2 | 12.5 | **8.1** | 7.8 |
| 0.512 s | 12.7 | 15.4 | 6.9 | 7.6 |
| 1.024 s | 11.1 | 18.7 | 5.8 | 7.9 |
| 2.048 s | 9.3 | 21.3 | 6.8 | 9.4 |

The model behaves as the theory says: plain peaks near 0.25–0.5 s, dechirped keeps gaining ~3 dB
per doubling. **The real tone doesn't:** dechirping barely helps, and the best plain window is
0.25 s. The real tone isn't coherent over long windows (turbulence, reflections in the room, the
engine's own wobble), so long coherent windows can't add it up. E3 measures that directly.

## E1 — integrating along the path (done)

Whitened STFT (each bin over its own median in time), log-power summed along the true path over
58–84 s, against the same path shifted ±15–45 s (the null). Script: scratch `e1_pathsum.py`.

| window | per-frame excess | path-sum z | null max z |
| ---: | ---: | ---: | ---: |
| 0.064 s | 6.0 dB | 7.1 | 1.1 |
| 0.128 s | 7.0 dB | **9.5** | 1.4 |
| 0.256 s | 7.9 dB | **9.5** | 1.3 |
| 0.512 s | 7.8 dB | 7.3 | 1.7 |
| 1.024 s | 6.9 dB | 5.5 | 1.8 |

- Per frame the tone is only 6–8 dB up at any window: a frame-by-frame detector with a 15 dB bar
  can't see it, however its window is tuned. It has to be integrated.
- Along its path it's unmistakable, best with 0.13–0.26 s windows.

## E2 — blind path search (done, first pass)

No flight data. 0.17 s windows, hop 43 ms; each bin whitened; in every 10 s window (every 2.5 s) a
Viterbi search for the best path through the 0.6–2.5 kHz band; scored as z against white noise
through the same pipeline. Scripts: scratch `e2_viterbi.py`, `e2b_falling.py`, `e2c_smooth.py`.
Run on all six recorder sessions (quiet bedrooms, a departure heard indoors, TV with construction
outside, and the bathroom pass).

1. **Any path, whitened against each bin's median over the clip (E2a).** It finds the fan tone
   blind and traces it to within 5–17 Hz of the true curve from 60 to 83 s (z 35–49). But real
   rooms aren't white noise: windows with no plane score z 20–40, a TV clip has a median of 25,
   and a steady 1,008 Hz room line scores 60. Raw z against noise is no threshold.
2. **Only falling paths (E2b).** Physics: a straight pass is always heard with falling pitch,
   while voices wander and hums stay flat. Requiring a ≥ 2 % fall within the window helps (TV
   median 25 → 17), but paths cheat: they ride a steady hum and drop at the end, or hop between
   unrelated features.
3. **Smooth, falling, against a running median (E2c).** Two more physics priors: whiten each bin
   against its own running median over ±7.5 s, so a steady hum *is* the reference and vanishes
   (hums are the integrator's job) while a moving tone never sits in one bin long enough to become
   it; and track slope as well as frequency, paying for each change of slope, so a path has to
   bend gently like a real Doppler curve. With the recorder's own calibration chirps excluded:

   | recording | typical z | max z |
   | --- | ---: | ---: |
   | quiet bedrooms, indoor departure, spatial test | ~0 | 1.2–1.8 |
   | bedroom at night | 0.4 | 6 |
   | TV + construction (the hardest background) | 4.6 | 7.4 |
   | **bathroom with the plane pass** | 3.8 | **13.5** (the pass, 58–68 s) |

   A blind detector that ranks the plane first in its recording, about 6 z above the busiest
   background we have, from three pieces of physics: tones move, they fall, and they bend gently.

Open: the threshold needs far more backgrounds (music, singing, speech up close, traffic, wind,
outdoors); the two fainter passes in other sessions (an arrival 3.6 km away, a departure 4 km
away) weren't found in this band, which may be right (no audible tone) or not; harmonics (E5)
could add more; the cost in Swift should be small (a few bins of state per frame).

## E2, round two — broadband awareness, sensitivity, and the shape test (done)

Scripts: scratch `scenes.py` (synthetic scenes at 48 kHz over pink-ish room noise), `e2d.py`,
`e2e_shape.py`. Null now calibrated on that room noise (z scales differ from round one).

**A broadband-aware statistic** (SOAP's "line-aware" idea, turned around): subtract each frame's
median excess across the band before the search, so a bang or a door, which raises every bin of
its frame, can't feed a path, while a tone, which raises a few, still does. On the recordings:

| recording | plain (E2c) max z | broadband-aware max z |
| --- | ---: | ---: |
| quiet rooms (four sessions) | ≤ 1.5 | ≤ 2.5 |
| TV + construction | 6.0 | 9.5 |
| **bathroom plane pass** | 11.0 | **19.4** |

The plane's margin over the busiest room doubles (about 5 → 10).

**Sensitivity, blind against known path** (modelled fan tone, 1.23 kHz, 141 m/s, 2 km, in room
noise; windows over its 1.0–1.7 kHz sweep):

| tone, dB per Hz | blind max z | known-path z | blind path error |
| ---: | ---: | ---: | ---: |
| 10 | 0.2 | 6.2 | (wrong path) |
| 12 | 1.7 | 9.3 | 4 Hz |
| 14 | 6.6 | 13.8 | 3 Hz |
| 16 | 13.4 | 19.6 | 2 Hz |
| 20 | 31.0 | 33.4 | 2 Hz |

Blind search finds it from ~14–16 dB/Hz; knowing the path, from ~10 dB/Hz: the look-elsewhere
price is about 4 dB. The current check needs ~30 dB and still loses the part above 1.15 kHz: a
gain of about 15 dB.

**But music looks like planes to a path search.** Synthetic singing (held notes, vibrato,
portamento) scored z 36.7, a siren 21.0, a melody 20.2, speech 13.6, against 31.0 for the fan tone
at 20 dB. They're smooth and they fall too. Their paths give them away, though: 1,477 → 604 Hz in
10 s (singing), 1,869 → 604 (siren), 1,799 → 873 (music), while the real pass fell 1,688 → 1,324.

**The shape test** (the attacker's own move): fit a straight flyby, f(t) = f0 / (1 + v·x/(c·r)), to
each window's best path, multi-start; it passes when the rms is under 0.5 % of f0 (the check's
existing bar) with 20–300 m/s and at least 50 m (since capped at 30 km: see the tooling review below).

| scene | max z | windows passing |
| --- | ---: | ---: |
| singing, music, siren, speech, descending scales | 8.5–36.7 | **0** |
| room noise, construction bangs | ~5 | 0 |
| all five recordings without a plane pass (TV + construction too) | ≤ 9.5 | 0 |
| modelled fan tone, 20 dB/Hz | 31.0 | 13 / 20 (fit: 142 m/s, 1.84 km; truth 141, 2.0) |
| modelled fan tone, 14 dB/Hz | 6.6 | 3 / 20 |
| **bathroom plane pass** | **19.4** | **4** (the pass, 58–68 s) |

Perfect separation on everything we have. Caveat: on the real pass the fitted geometry is off
(85 m/s, 566 m against ADS-B's 141 m/s, 3.1 km): ten seconds of a climbing plane's falling half
can't pin it. Fine for deciding *that* it's a flyby, not for saying where it was; longer spans or
joining windows would help, and a turning or climbing aircraft may fit worse than this one did.

**So the detector design is:** 0.17 s windows → each bin over its running median (±7.5 s) → minus
each frame's broadband median → clipped → Viterbi over smooth falling paths (slope state, penalty
per slope change, ≥ 2 % fall per 10 s) → flyby shape test. Open: more backgrounds (real music and
singing, traffic, outdoors, wind), the band to 8 kHz, harmonics, joining windows into whole passes,
and the cost in Swift.

## E4, first result — the real engine on the real pass (done)

With Swift building locally, the lab cloaks recordings with the exact wasm the site serves
(`python3 -m lab cloak`, byte-identical to CI's build) and scores them (`python3 -m lab e2 files`).
The bathroom pass, blind detector + shape test:

| version | max z | windows passing the shape test |
| --- | ---: | ---: |
| original | 19.4 | 4 |
| **Full** | 19.4 | 4 |
| **Experimental** | 13.9 | 1 (z 12.8, 65 s, 1,559 → 1,125 Hz) |

Full leaves the fan tone untouched; Experimental's `lines` stage removes part of it, but the pass
is still detectable, because `lines` only removes what the check sees, and the check can't follow
this sweep. Exactly the gap PLAN.md's next step closes: once the path search is part of the check,
`lines` will remove what it finds.

**Second session, outdoors on a residential street (schema 2.0 with markers; its context label
said "freeway" by mistake):** in 0.6–2.5 kHz nothing passes the shape test, before or after
cloaking. Up to 8 kHz one window passes: a tone falling 3.6 → 2.8 kHz at 28–38 s, near a "plane"
mark at 31 s. It isn't an aircraft (every aircraft in the ADS-B log was already receding, falling
3–7 % in those 10 s, not 30 %), and it can't be a car's Doppler shift either (30 % in 10 s needs
~45 m/s on a residential street): most likely a vehicle slowing down, its engine or whine pitch
falling with its revs. **So the shape test can be fooled by a source that changes its own pitch**
(a deceleration, a gear change), not only by geometry; the fit put it at 89 m/s and 805 m, a
plausible aircraft. Joining windows into whole passes (a real flyby rises in level and then falls,
and its frequency flattens out at both ends) and checking the level against the pitch should tell
them apart. The tone survives Full and Experimental untouched (the check doesn't see it). The 737
that passed 3.1 km away was closest at ~14 s; the person recording marked it at 31 and 40 s, after
closest approach, as a departure's aft-radiated roar would be (the third session consistent with
the directivity pattern). Oddity: after cloaking, an unrelated non-flyby path at 0–10 s scores
higher (z 8.5 → 16.4); probably an edge effect at the clip start, to check.

**Third session, indoors with the TV and a fan on, window open (the nearest aircraft 5 km away,
a climbing 737-800; there's no trackable tone from it: the known-path attacker, searching its real
track with the rest frequency free and ±6 s of timing, scores z 1.4, and the 30–150 Hz level only
loosely follows the predicted loudness of the three nearest aircraft, r ≈ 0.4–0.5, not
attributable to one):** in 0.6–2.5 kHz nothing passes the shape test, before or after
cloaking (max z 11.8, TV speech). Up to 8 kHz, **seven windows pass, all false**: gentle falls of
10–15 % through the fan's hiss at 4.8–8 kHz, z 5.6–8.6, with implausible fits (24–79 m/s at
61–779 m; the aircraft were 5–14 km away), one riding the band's top edge. A flyby fits almost any
gentle smooth fall, so the shape test only discriminates when the path bends. What the data says
so far: every false pass in either band has z ≤ 8.6 (this hiss; the street's decelerating
vehicle at 6.2), the real pass z 19.4. **A decision threshold of z ≈ 10 plus the shape test**
would separate everything we have, at the cost of the faintest modelled passes (14 dB/Hz, z 6.6).
Also worth adding: an edge guard (no path within a few bins of the band's edges; several of this session's strongest main-band paths start at its 2,500 Hz top edge too), and joining
windows (a real pass bends over 20–30 s; a gentle drift through hiss doesn't).

**The known-path attacker needs geometry tolerance** (later corrected: it didn't; see the next
section). Taking the ADS-B track as given, it barely saw this pass (z ~2), and the sweep seemed
about twice as steep as the geometry predicts. That track came from the session's own polls,
which start with the recording: the plane's track began mid-clip, and a velocity smoothed over
20 s is poor at a track's ends. With the positions from before the first poll (backfill, once its
bad rows were dropped) the same attacker scores z 9.8 at zero time offset (z 11.1 with the
first version of its null; see "The known-path attacker's null" below).

## E2 in the check — the path search ships (done)

`PathSearch` (Swift) is E2 round two inside the check: 0.17 s windows over 500 Hz–4 kHz, each bin
over its running median (median of 1 s block medians over ±7.5 s), minus each frame's median,
clipped to −3…12 dB; smooth falling Viterbi paths (0–2 bins a frame, 2 dB per slope change) in
10 s spans every 2.5 s, at least 2 % of fall, clear of the band's edges by 3 bins; z ≥ 10 against
the same search on 60 s of white noise. Spans are joined where their paths agree, each frame takes
the median bin, the ends are trimmed while the excess along the path (over ±0.5 s) is under what
the search collects per frame from noise plus 2 dB, and the pass must last 12 s (longer than one
span). The check then keeps it only if its flyby fit passes; `lines` fills what it keeps.

**Synthetic.** The modelled fan tone (1,234 Hz, 141 m/s, 2 km): found from 14 dB/Hz at 16 kHz and
16 dB/Hz at 48 kHz (as in the lab), and the fit recovers it (1,234.6 Hz, 140.6 m/s, 1.98 km). The
frame tracker alone never sees it above 1.1 kHz. Speech, singing, whistling, birdsong, held notes,
steady tones, hum and white or pink noise give no pass; a descending scale and a siren are found
and rejected by the fit. The detection baseline's drifting 1.2 kHz pass is now covered whole at
20 dB (was 14–17 %).

**The recorder sessions, through the real wasm** (`python3 -m lab check`): the bathroom pass is
the only pass the path search reports on any of the eight sessions, original audio. A first
version without the duration rule also reported two single-span falls, 2.7–3.9 kHz: one through
the TV session's sound, one created at the end of the bathroom clip by Experimental's fill. Both
fit a flyby (rms under 0.5 % of f0) but lasted one span.

| bathroom session | check: flyby passes | lab blind detector: max z, windows passing | known-path attacker (B38M, real track) |
| --- | --- | --- | ---: |
| original | 57–83 s, 1,770 → 984 Hz | 19.4, 4 | z 9.8 (+0.74 dB) |
| Full | the same | 19.4, 4 | z 10.1 (+0.74 dB) |
| **Experimental** | **none** | **12.5, 0** | **z −0.8** (−0.07 dB) |

So the page now tells the truth about this clip under Full (one flyby left), and Experimental
removes it for every detector we have, including the attacker who knows where the plane was. The
TV and street sessions report no pass before or after cloaking. Cost: on the 108 s, 48 kHz clip the
check takes 12 s instead of 8 s.

**Its z is not the lab's.** Real rooms score far above white noise: on the bathroom clip,
plane-free spans reach z 30 (a broadband transient makes a steep "path"), the pass 62. The lab's
z (null on synthetic room noise, 600–2,500 Hz) put the same pass at 19.4. So the threshold mostly
sets the sensitivity on clean backgrounds; on real ones the duration rule and the fit decide.
Calibrating against the clip's own span scores is an option if false passes show up.

**Lab fixes found on the way.** The whitened-spectrogram cache was keyed by file name, so a
re-cloaked file was scored from its old spectrogram (E4's Experimental row was computed before any
re-cloak, so it stands). And the adsb.lol 10 s archive has rows that aren't positions (latitudes
far outside ±90°); about 15 % of the backfilled rows in the first six sessions were such rows, and
one of them in a track turned its smoothed velocity, and so its Doppler curve, into NaN. Both are
fixed (the cache key includes the audio; rows are range-checked when fetched and when indexed).

## The place search (first result)

`python3 -m lab locate`, after the video in SOURCES.md: a 500 m grid over 16 × 16 km around the
true position (1,089 points), then 100 m grids around the best point and the truth. At each point,
each aircraft's Doppler curve is predicted from its real track (sound travel included), scored
along the whitened spectrogram with the rest frequency free and against the same curve at six
wrong times; aircraft beyond 10 km of a point count 0; all aircraft are summed on one timeline. The
recording time is given exactly (a stronger attacker than one who knows the post time). Silence
isn't modelled yet. Distances only.

| bathroom session | true point's rank | best guess off by | area within 3 of the best |
| --- | ---: | ---: | ---: |
| original | 22 of 1,089 (top 2 %) | 8.5 km | 2.0 km² |
| Full | 26 (top 2.3 %) | 2.5 km | 0.25 km² |
| **Experimental** | **888** (bottom 19 %) | 8.2 km | 0.75 km² |

One plane in 108 s narrows the place to the top few percent of the box but doesn't pin it:
another aircraft's chance match elsewhere beats it, and a single pass only fixes a band at the
right distance from the track. A clip with two or more passes is where the video's locked scoring
would pin it. Full leaves the evidence (the B38M's z at the true point stays 6.9); Experimental
removes it (−2.1).

**A ninth session, indoors with the window open and the TV on**, an aircraft climbing out 3.9 km
away: the blind check sees only three 5 s pieces (550–620 Hz) and no pass; the known-path attacker
scores it z 7.1 (712 Hz, +1.0 dB) on the original, **6.2 after Full and 5.6 after Experimental**
(+0.64 and +0.57 dB). A faint
pass under 1 kHz that no blind detector finds survives both presets, because removal is driven
by what the blind check sees. The attacker with the tracks will always see more than a blind
check, which argues for removal that uses the same tracks (see PLAN.md).

## The place search on every session (the location re-run)

The independent review's first point: per-flight z says whether one curve fits better at the
right time than at wrong ones; the attacker's question is where the clip was recorded. So the
place search ran on all 21 sessions, then on fresh copies (today's engine: Full with gentle
flattening, Experimental with strong, and Full with removal from the flight archive, the page's
path) of the seven where the original gives the place away. Scoring now runs on a log-frequency
axis (4× faster, unbiased against the direct search). The number is the true point's rank on the
1,089-point grid and **rank bits**, log2((N + 1) / 2 / rank): 0 is a blind guess, 9.1 the truth
ranked first. On the sessions that hear no usable aircraft the truth ranks 42–72 % (one 5 %), so
about ±1 bit is noise. A likelihood-model posterior was tried and dropped: one point's large z
dominates it (values to −28,000 bits).

**Originals:** 14 of 21 give the tone place search nothing (rank near or below a blind guess). Seven
narrow it:

| session | original | Full | Experimental | Full + archive tracks |
| --- | ---: | ---: | ---: | ---: |
| bathroom (efb8f8) | 4.8 (rank 20) | 4.5 (25) | −0.6 | −0.7 |
| 37a954 | 4.9 (18) | **9.1 (1st, 0 m off)** | **9.1 (1st)** | −0.9 |
| 94d99a | 5.0 (17) | 3.8 (40) | 0.3 | 3.8 (nothing filled) |
| af39e1 | 2.3 | 0.4 | 0.9 | −0.7 |
| a2f229 | 2.1 | 2.4 | **7.1 (4th)** | 2.4 (nothing filled) |
| e9a1c3 | 2.1 | 0.0 | 0.0 | 0.0 |
| f8b75a | 1.7 | 1.5 | 1.3 | 0.0 |
| **mean** | **3.3** | **3.1** | **2.5** | **0.6** |

- **Full alone barely moves the place** (3.3 → 3.1 bits). The z work on the blind presets isn't
  moving the number that matters; removal from the flight archive is (0.6, at or below noise on
  five of seven).
- **The presets can make it worse.** On 37a954 a faint 699 Hz pass survives Full, and Full cleans
  everything around it: the excess along the true curve falls (1.05 → 0.74 above the wrong-time
  mean) but the wrong-time spread more than halves (0.14 → 0.06), so the truth goes from 18th to
  first. The review predicted this from the 534 Hz case; here it is in the place, not just in z.
- **a2f229, Experimental: seed luck, not a leak.** The truth's 4th place came from a feature at a
  ~352 Hz rest (curves through 300–400 Hz) that the original doesn't have. Stage by stage (CLI,
  same seed), its excess along the true curve is 0.07 in the original, 0.35 after `hum`, 0.51
  after `lowband` (any flattening) and 0.88 after `lines`; but it's there at wrong times too.
  Over eight seeds the true point's z for that aircraft is −0.5, 0.3, −0.5, −0.3, 0.7, 1.4, 4.0
  (the copy scored above) and −0.4: the original's was 1.2. The cloak puts a steady excess just
  above the regenerated band's 300 Hz edge that every curve dipping there picks up, and on one
  draw it lined up with the truth. Harmless on average, but it means **a cloaked copy's place
  score is one draw: score several seeds** (the page draws a fresh one each run).
- **37a954 is systematic.** Over four seeds Full gives z 12.0–12.2 (original 7.5), and it comes
  from `subtract`: it cancels the room's steady tones, which the wrong-time curves were crossing,
  and only trims the faint moving 699 Hz tone (excess 1.79 → 1.38), so the truth stands out.
- **Where archive removal did nothing** (94d99a, a2f229) every aircraft's z was below TrackFill's
  stopping statistic (2.5), so nothing was filled, but faint evidence summed over the grid still
  ranks the truth in the top 4–10 %. Stopping on per-flight z doesn't bound the place.
- **The search is tone-only.** On 6b838f the 767 that the loudness attacker scores z 5.5 isn't
  found (rank 924): a broadband jet needs the envelope term in the place search too.

## The public corpus: 35 held-out passes (tone removal)

Data: Pathak, P. (2026). *Aeroplane data full analysis and raw files.* Zenodo, record 23424278.
CC BY 4.0. Forty smartphone recordings of aircraft passing one place (May 2026, many light aircraft,
some jets), each with a hand-traced curve of one engine harmonic and the ADS-B track. `python3 -m
lab zenodo` (lab/zenodo.py); the data stays in `$LAB_DATA/external`.

The recorder's position isn't published, and the lab never tries to recover it (the tracks and
published distances could be combined to locate a private person's recording spot, the attack
this project defends against), so this scores **tones, not places**. The traced curve is the
tone's real path, a stronger attacker than any curve predicted from tracks: its shape is scored
like the place search (every rest frequency, against six wrong times). Each recording is the
traced segment plus 5 s either side, which places the curve; 35 of 40 fit that layout (the rest
are left out). Ridge jumps in the traces (one drops to 61 Hz) are dropped first. Scored once;
nothing was tuned on it.

| | original | Full | Experimental | Full + the traced curve as its expected pass |
| --- | ---: | ---: | ---: | ---: |
| median z along the traced curve | 3.7 | 4.0 | 3.6 | 1.8 |
| passes at z ≥ 3 (of 35) | 22 | 20 | 18 | 12 |
| passes at z ≥ 5 | 13 | 14 | 15 | 8 |
| blind check finds a flyby | 33 | 1 | — | — |
| change above 300 Hz (median / max) | | 0.5 / 1.5 dB | 0.6 / 2.3 dB | 0.7 / 2.2 dB |

- **The blind presets fool the blind check, not the tone.** The engine's own check finds a flyby
  in 33 of 35 originals and 1 after Full, yet the traced tone's z doesn't fall: Full raises it by
  more than 1 on 14 passes and lowers it on 13 (Experimental: 10 and 16). The same cleanup effect
  as 37a954, now on independent data: "the check sees nothing" is not "the tone is gone".
- **Removal with a perfect curve helps but doesn't finish.** It halves the median and takes the
  strong passes (13 at z ≥ 5) to 4. Two causes, both in TrackFill:
  - **the eight-tone cap**: 10 of 35 passes stop at eight filled tones with z still up (light
    aircraft and props make many harmonics);
  - **its statistic disagrees with the attacker's** on some passes: N451EE_R51 scores −2.0 by
    TrackFill's own test (nothing filled) and 8.6 by the lab's.
- **Cost stays small:** under 1 dB median above 300 Hz for every variant.

## Removal's stopping test against the attacker's (public corpus, split)

The corpus is now split by a hash of each case id (`zenodo.half`): 17 passes for tuning, 18 held
out (`lab zenodo --holdout`), chosen after the one look above. Everything below was tuned on the
tuning half and our own sessions, then the held-out half was scored once.

**Why removal stopped early.** After removal its own test scores a pass near 0 while the attacker
still finds it: on N4004R_R19 removal filled the 288 Hz harmonic and stopped at z 0.9, and the
attacker's best match moved to a 440 Hz harmonic it never touched. Two causes: the eight-tone cap
(10 of 35 passes hit it), and resolution: removal tests with 0.17 s windows (5.9 Hz at 48 kHz),
the attacker with 85 ms windows and ±2 of its 11.7 Hz bins.

Tuning half, z along the traced harmonic after Full + the traced curve as its expected pass (two
seeds where shown):

| removal | median z | z ≥ 3 | z ≥ 5 | change above 300 Hz, median / max |
| --- | ---: | ---: | ---: | ---: |
| cap 8 (was shipped) | 2.5 | 7 | 6 | 0.69 / 1.7 dB |
| cap 24 | 1.7 / 1.7 | 4 / 2 | 3 / 1 | 0.7 / 1.9 dB |
| cap 24, ±24 Hz slack | 2.7 | 7 | 6 | 0.6 / 1.7 dB |
| cap 24, ±24 Hz and 2 % slack | 4.3 | 10 | 7 | 0.5 / 1.8 dB |
| cap 24, windows 0.17 + 0.085 s | 0.7 / 0.7 | 5 / 2 | 1 / 2 | 0.8 / 3.5 dB |

- **Slack backfires:** widening what counts as on the curve raised the wrong-time scores more
  than the real tone's, so removal filled less. Not shipped (options, off).
- **The second window works on the corpus and fails on our sessions.** Same seed, our sessions:
  on e9a1c3 it made 7 fills where one window makes none, and left a hole (the truth 1,045th of
  1,089, p 0.000 from the bottom; one window: p 0.51); 37a954's place got easier (p 0.49 → 0.14
  and 0.61 → 0.45 over two seeds). Fills aren't clean enough to fill on weaker evidence: a filled
  strip is a faint mark along the exact curve. Not shipped (option `--track-windows`).
- **The cap is shipped at 24.** On our sessions it changes nothing (none reaches 8 tones).

Held-out half, scored once (18 passes):

| | original | Full | cap 8 | cap 24 |
| --- | ---: | ---: | ---: | ---: |
| median z | 4.5 | 3.8 | 0.95 | 0.89 |
| z ≥ 3 | 11 | 10 | 5 | 4 |
| z ≥ 5 | 8 | 7 | 2 | 2 |
| change above 300 Hz, median / max | | | 0.77 / 2.2 dB | 0.80 / 2.5 dB |

A modest confirmation: three passes improve (N9658K_R24 5.0 → 1.8, N2933A_R08 2.3 → 0.0, N394FX_R20
2.5 → 1.5), none get worse. The next lever is the fill itself: until a filled strip is
indistinguishable from the background around it, removing more means marking more.

## Two noisy outdoor walks

Two phone recordings made on a walk outdoors (traffic, footsteps, a tow truck), with jets
overhead: 196 s (nearest aircraft 2.9 km) and 42 s (3.4 km). The listener moved (about 130 m and
15 m); the lab treats them as standing at the start point (walking shifts a tone by about 0.3 %,
inside the search's slack).

| place p (tones; tones + loudness) | original | Full | Experimental | Full + archive tracks |
| --- | ---: | ---: | ---: | ---: |
| 196 s walk | 0.89; 0.92 | 0.66; 0.90 | 0.16; 0.39 | 0.54; 0.79 |
| 42 s walk | 0.54; 0.36 | 0.40; 0.47 | 0.43; 0.50 | 0.23; 0.41 |

Nothing places either walk, before or after. The planes were 3–5 km off, under a loud broadband
street. One thing worth knowing: on the 196 s walk the known-path attacker's z for one jet (5.3 km)
goes from 0.0 in the original to 2.0 after Full and 5.8 after Experimental. Not from the cuts
(putting every cut cell back leaves 2.2): the cleanup quiets the background, and a faint real
harmonic stands out more. The place search doesn't pick it up (p 0.16, one aircraft of four),
but it's the same effect as 37a954's: a cleaner background sharpens what survives.

Also found: two lab jobs fetching the same archive half hour at once read a half-written file
(12 bogus passes, 99 fills). The cache is now written atomically, and a half hour fetched before
it's complete isn't cached as final.

## Review of the place-scored work, and the loudness term in the place search

**Review.** Re-read the fast scoring, ranks, baseline, benchmark, cache lock, holdout guard and
the z-1 stop. One flaw: the no-information draws took "wrong places" from every other point,
including those within 2 km of the truth, which share its evidence; that made p conservative.
They're now left out (p moved by about 0.01). One worry checked: after archive removal the truth
often sat in the bottom 10–20 % of the grid, which would be a hole an attacker could look for.
Scored from the bottom against the same baseline, p 0.05–0.96 over the seven sessions' archive
copies (two seeds): none significant. **But 6b838f** (the 767, scored later with the loudness
term) gives p 0.016 from the bottom after Full and 0.017 after archive removal (0.19 for the
original): several aircraft each a little below their wrong-time null (sum −6.6). One such p among
about twenty low-side tests is about what chance gives; it needs more seeds before it's called a
hole.

**94d99a.** Archive curves against the exact-track curve: 1.0–2.3 % apart in factor around the
closest approach, 0.7 % after the best timing and swing scale (37a954, where removal worked:
0.3–2 %). A relative slack in the removal's search (best within 0.3–1 % of the frequency, on top
of ±2 bins) lifted its z for that aircraft from −2.8…−1.2 to about 0, still below the stop; even
the exact tracks give 0.3. What's left is a z ≈ 1 feature that only the place search's statistic
sees (p 0.046 / 0.052). Not shipped: no benefit shown.

**The loudness term** (`locate --envelope`): each point's predicted level swell fitted to the
band levels over the whole clip against the envelope attacker's 34 wrong times; alone, and
combined with the tones (each aircraft's better z of the two). p against the scene's baseline:

| session | audio | tones | loudness (truth z) | combined |
| --- | --- | ---: | ---: | ---: |
| 6b838f (767, 3 km) | original | 0.82 | 0.10 (4.3) | 0.31 |
| | Full / + archive | 0.99 / 0.98 | 0.10 / 0.10 | 0.47 / 0.46 |
| efb8f8 (737 MAX) | original | 0.002 | 0.11 (2.8) | 0.002 |
| | Full | 0.001 | **0.04** (4.1) | 0.001 |
| | Full + archive | 0.78 | 0.08 (3.7) | **0.08** |
| 37a954 | original | 0.01 | 0.10 (2.0) | 0.01 |
| | Full + archive | 0.41 | 0.09 (3.5) | 0.12 |

(94d99a, a2f229, e9a1c3: no loudness evidence at the truth.)

- **One swell barely places a recording.** The 767's swell scores z 4.3 at the truth, yet the
  place stays at p 0.1: a single pass's loudness fixes only the distance from its track, a band
  many points share. It matters as an addition to other evidence.
- **Archive removal leaves the mid-band swell, and Full sharpens it.** On efb8f8 the loudness z
  rises 2.8 → 4.1 after Full (the same cleanup effect as 37a954's tone), and with the tones gone
  the combined place goes from p 0.78 (tones only) to 0.08. Borderline, not a leak at 0.05, but
  it's the next thing to close: flatten swells above the regenerated band too (PLAN's
  "mid-band swells").

## The holdout

From the review: every threshold here was chosen on the sessions it was then reported on. Two of
the seven sessions whose original gives the place away (af39e1, f8b75a; `corpus.HOLDOUT`) are
now held out: the lab's scoring commands refuse them without `--holdout`, and they're scored only
once a change is settled, with the result reported as it comes. They were picked after one look at
their place-search numbers above, which is the only contamination. The public 40-flight corpus
joins the holdout when it's ingested.

## Stopping track removal (calibrated place scores)

**The rank bits needed a baseline first.** The truth always hears the aircraft passing it, while
many grid points hear none and score exactly 0, so any positive noise at the truth beats all of
those: on 94d99a one aircraft at z 1.2 ranked the truth 40th of 1,089 ("3.8 bits") with nothing
there. `locate.null_bits` redraws the truth's z for each aircraft it hears from what wrong places
score for that aircraft; each result now carries that baseline and **p**, how often audio with no
information about the truth scores as well.

Track removal (Full + the flight archive, the page's path) stopped once each pass's z was below
2.5. Sweep on the five tuning sessions, two seeds each (p; lower is a leak):

| session | original | Full | stop 2.5 | stop 1 | stop 0 |
| --- | ---: | ---: | ---: | ---: | ---: |
| efb8f8 | **0.004** | **0.003** | 0.81 / 0.85 | 0.80 / 0.85 | 0.80 / 0.56 |
| 37a954 | **0.02** | **0.002** | 0.92 / 0.52 | 0.42 / 0.89 | 0.57 / 0.80 |
| a2f229 | 0.08 | 0.12 / 0.06¹ | 0.12 / 0.06 | 0.35 / 0.21 | 0.31 / 0.46 |
| 94d99a | **0.02** | **0.05** | 0.05 / 0.05 | 0.05 / 0.05 | 0.05 / 0.05 |
| e9a1c3 | 0.11 | 0.37 | 0.37 / 0.89 | 0.94 / 0.89 | 0.36 / 0.61 |

¹ Nothing filled at 2.5, so the same as Full.

Mean third-octave level change above 300 Hz against the original (dB): Full 0.4–1.4; stop 2.5
adds 0–1.3 (one session's large fills); stop 1 adds 0.1–0.3 more; stop 0 roughly doubles it.

- **Calibrated, Full alone leaks on three sessions** (efb8f8, 37a954, 94d99a); with the archive,
  on none but 94d99a at either stop.
- **Stop 1 is settled** (TrackFill.stopZ, was 2.5): the borderline session clears, little cost; 0
  costs twice the sound for nothing more. The evidence is one session, so it was checked on the
  holdout once:

| holdout | original | Full | stop 2.5 | stop 1 | change above 300 Hz, stop 2.5 / 1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| af39e1 | 0.07 | 0.40 | 0.87 / 0.95 | 0.87 / 0.95 | 0.42 / 0.45 dB |
| f8b75a | 0.06 | 0.10 | 0.38 / 0.27 | 0.21 / 0.26 | 0.42 / 0.43 dB |

  Both holdout originals turn out borderline once calibrated, and both stops clear them: no gain
  shown, no harm. Recorded as is.
- **94d99a is a curve problem, not a stopping one.** With the archive's curves TrackFill scores
  its aircraft z −1.2 to −3.4 (nothing to remove, at any stop); with the exact tracks the lab
  attacker uses, 0.3 on the same audio, and the place search 0.8–1.2. Stale archive positions put
  the predicted curve off the tone, while an attacker with exact tracks finds it.

## Track-driven removal: the leak closed

`TrackFill` (Swift, CLI `scrub --expect passes.json`, lab `python3 -m lab trackfill`) takes each
aircraft's predicted Doppler factor at the recording position and runs the known-path attacker's
own test on the audio: the best mean excess along f0·factor(t − offset) over every rest frequency
(100 Hz–3.5 kHz) and ±6 s of timing, around the closest approach, against the same search with
the curve moved 20–60 s (a z). While that z is at least 2.5, it fills the best tone with noise
along its curve and tests the filled audio again.

| session | attacker z, original | Full | **Full + tracks** | Experimental | **Experimental + tracks** |
| --- | ---: | ---: | ---: | ---: | ---: |
| indoors, window open (climb-out, 3.9 km) | 7.0 | 6.3 | **0.8** | 5.7 | **0.6** |
| bathroom (B38M, 3.1 km) | 9.8 | 10.1 | **−2.5**¹ | −0.8 | – |
| outdoors on a deck (climb-out, 2.8 km) | 4.8 | 2.8 | **−0.2** | 3.5 | **0.0** |

¹ the engine's own score (9.5 → −2.5 after one fill at 1,109 Hz); the lab's attacker gave the
Full output 10.1. The effect along the best curve after removal is +0.03 dB or less.

On the window-open session it filled four tones (699, 539, 805, 635 Hz): the family that defeated
the first version, which stopped after the tones it liked and left the rest more detectable. On
the plane-free sessions it fills nothing (scores −1.6 to 2.3, below the bar), except the street
session, where it scored a 737 at 4.0 (the lab's attacker: 2.3) and filled two tones.

Getting there took three fixes, each a gap between this test and the attacker's:
- **Its statistic.** The first version scaled each rest frequency against its neighbours; the
  attacker compares the best over all rest frequencies with the same at wrong times. Removing some
  of a plane's tones then made a tone it missed (534 Hz) more detectable, z 6.2 → 12.0 with less
  evidence left: the wrong-time curves had been crossing the other tones, and with those gone the
  null tightened. Partial removal is worse than none; it now stops only when the attacker's score
  is low.
- **Curves off the band's edge.** It averaged a curve over whatever frames stayed inside the band;
  the attacker only counts curves inside it throughout. Half-outside curves, averaged over fewer
  and noisier frames, pushed the nulls' best up and hid the real tone (z 4.1 where the attacker
  scores 6.3).
- **The running median.** Its whitening matched the lab's emulation to 0.002 dB, but medians of
  1 s blocks are coarser than the attacker's exact 15 s median: it scored the real pass 5.2 and
  stopped after two of four tones. Quarter-second blocks score it 6.4.

Also measured: on white noise the fill sits about +0.3 dB above its surroundings at the curve's
centre and −0.3 dB at the strip's edges (48 kHz, along a 36 s curve). After removal the attacker
sees ≤ 0.03 dB along its best curve, so this hasn't shown up as a trace yet; it's worth fixing
before relying on a single long fill.

**Bugs the invariant tests caught.** After finding a tone, an earlier search masked its curve
before looking for the next one: first with the spectrogram's floor, which lowered the nulls of
other rest frequencies whose wrong-time curves cross it (a Doppler factor spans ~0.7–1.7, so 605 Hz
shifted in time meets 1,225 Hz): ghosts at 605 and 292 Hz on a synthetic pass. Then with the
average, which left a loud tone's shoulders (±2–3 %) and ghosts at 607 and 299 Hz at 40 dB. It now
fills and tests again.

**Two more sessions.** In the bathroom with the tap running and construction outside (a 737
4.1 km away): nothing for any detector (attacker z −0.1). The recorder's new build fixes the mains
estimate: 60 Hz grid, 59.981 ± 0.010 Hz (was "50 Hz", ±0.2), a realistic ENF trace; the ultrasonic
band is still empty. On the deck, an aircraft climbing out 2.8 km away (148 m/s, 7,800 ft; the
person recording marked it at 57 s, closest heard at 67 s): the third row above.

## Removal from the archive alone (the page's path)

The page can't fetch flight data (adsb.lol sends no CORS headers, and the page makes no requests),
so the user downloads adsb.lol's half-hour archive: every aircraft's position about every 10 s,
worldwide. Can curves predicted from it alone drive removal that beats an attacker holding the
exact tracks (the app's polls plus full traces)?

**Staleness.** Each archive position carries its block's time, not its own: matched against the
full traces, positions are about 2 s old on average, spread 1–3 s (up to 6 s). At 140 m/s that
is up to ~800 m along track, so velocity from interpolated positions jumps 100 → 180 m/s between
blocks and the curve's shape depends on how it's smoothed. Scored by the attacker on the original
audio, one aircraft's curve under different smoothings ranged 3.9–6.5 (bathroom), 5.3–14.4 (window
open) and 1.5–6.6 (deck); no single estimate was best everywhere.

**One curve per aircraft** (interpolated, velocity over 20 s): removal left the exact-track
attacker at −1.6, 0.8 and **2.8** (the deck pass: its archive curve scored 1.9, under the bar, so
nothing was filled). **Four curves per aircraft** (interpolated over 10 s and 20 s, a ±30 s
straight-line fit, and one anchored to the archive's ground speed), each tested against its own
null: **−1.6, −0.5, −0.2**. Synthetic check (60 s at 16 kHz, positions uniformly 0–5 s stale, the
fan-tone pass at 13–20 dB/Hz, 12 cases on four noise draws): the attacker after removal at most
1.1. The ground-speed curve is the closest (within 2.5 % of the truth after the timing slip), the
interpolated ones the furthest (up to 13 %), and the ensemble beats any one of them.

**What else had to change.** Fills reach the timing slack beyond the searched window (an attacker
whose track puts the closest approach a few seconds elsewhere centres its window there) and widen
by 1 % of frequency (a strip that half-covers a tone leaves its edge). A ridge search, and filling
along warped copies of the curve, did no better than the wider strip and were dropped. The search
now scores every rest frequency at once on a log-frequency axis and shares timings between offsets
and null shifts: a 4-curve synthetic case went from 71 s to 4 s; a 3-minute 48 kHz clip with ten
aircraft (40 curves) costs Full + 16 s in wasm.

**Plane-free sessions:** six of eight had nothing filled; one filled a tone at 2.5 kHz and one four
tones at 2–2.6 kHz. On the busy indoor session (TV, fan) one run filled two tones near 200 Hz that
a predicted curve fitted at z 8 (most likely the TV's sound): a false fill, narrow and harmless to
the cloak, but a sign that the null curves don't capture non-stationary audio. A related caution
for the attacker's own threshold: on one of three white-noise draws the best of ~45,000 rest and
timing combinations along a fixed curve scored z 4.4 with nothing there.

## The envelope attacker (a jet's roar, not its tones)

The short bedroom clip heard a receding 737-800 as broadband roar with no tone, which the tone
attackers can't see. `lab envelope` asks whether a recording's slow level follows a flight's
predicted level. Each band's quiet level (20th percentile within each second, 2.5 s trimmed from
each end; 40–150, 150–500, 500–1,500 Hz and all of it) is fitted as a steady background plus the
flight at its predicted level, added as power: −20 log r minus air absorption at the band's
centre, heard with the travel time. The plane's level and the background's are free, the shape and
its size in dB are not. The score is R², best over bands and ±6 s, z against the same at 34 wrong
times.

**A first version used a correlation, and a review found it couldn't see much.** A flyby's level
changes slowly, so the same prediction 20 s off still correlates well with it: a perfect synthetic
match scored only z 3.4 (r 1.00), and the corpus topped out at 1.6, which said more about the
statistic than the audio. A correlation also accepts any size of change (a 1 dB drift matched a
predicted 10 dB fade). Holding the size to the physics, the same synthetic pass scores z 7–13, and
the room alone, a drifting room, a pass at the wrong time or the wrong way round, taps, and a gain
on the audio all leave it where it should be (invariant tests in `lab/tests`).

**On the corpus (111 aircraft scored across 21 sessions, 8 too flat to judge):**

| Pass | Original | Full | Experimental | Full + tracks (archive) |
| --- | ---: | ---: | ---: | ---: |
| 767 freighter, 3.1 km, window open, TV and fan (40–150 Hz) | **5.5** | **5.2** | 0.3 | **5.2** |
| 737 MAX, 3.1 km, bathroom (500–1,500 Hz) | **4.1** | **2.9** | **2.6** | 2.3 |

The 767's is plain to see: the room's 40–150 Hz quiet level rises about 4 dB to a peak within 2 s
of the predicted closest approach and falls back, and the fit follows it (R² 0.30). That clip had
no tone for any attacker (best 0.0) and the recorder's own check called it not heard. **Full keeps
the swell:** its low band is regenerated noise that follows the original's loudness, so the slow
rise and fall come through (5.2). Track removal fills tones, not loudness (5.2). **Experimental's
flatten removes it** (0.3). The 737 MAX's swell is in the mid band, above anything that's
regenerated: every preset lowers it (tones removed) but none takes it below the bar for certain.

Elsewhere: a 777 10 km away scores 3.4 and a Phenom 300 at 6.7 km 2.8, against 1.7 and 0.8 for
the window-open pass and the short clip's 737-800 (whose fade fits it, R² 0.71, but fits wrong
times about as well). With 111 scored, a 3.4 on a far aircraft is probably the tail of the null, as
with the tone attacker: the bar for this statistic wants calibrating before it's trusted alone.

**Flattening, gentle and strong.** The low band's slow loudness, flattened over a window: on the
767 (envelope z, unflattened 5.2) every window from 5 to 30 s gives 0.2–0.7; the 60–250 Hz level
it costs against none is 0.5/0.4/0.3 dB (5/10/20 s) on that session and 3.7/2.6/1.4 dB on the
bathroom's. A plane closer in swells quicker, and synthetic passes show where a long window stops
working (correlation of what's left with the swell; 0.98 unflattened):

| Pass | 20 s | 15 s | 10 s | 5 s |
| --- | ---: | ---: | ---: | ---: |
| 3 km, 120 m/s | 0.34 | 0.17 | 0.04 | −0.06 |
| 2 km, 120 m/s | 0.42 | 0.27 | 0.11 | −0.02 |
| 1 km, 90 m/s | 0.50 | 0.38 | 0.22 | 0.05 |
| 0.5 km, 120 m/s | 0.69 | 0.61 | 0.50 | 0.30 |

So Full is gentle at 10 s (a plane at a few km, bass movement quicker than that kept) and
Experimental strong at 5 s; both named, swappable per preset.

**What it reveals:** the moment of closest approach, within a couple of seconds, and from the
swell's width and size a rough distance; with the flight logs that's a time-and-distance match,
like the video's two-event method but from loudness. Guards that matter: predictions must swing
1.5 dB over the clip, at least 20 wrong times must count, their spread is floored at 0.05 (a far
aircraft's predictions at different times can be near copies: z 3 from nothing), heard times that
would run backwards (position glitches) are dropped, and bands past Nyquist are left out.

## The known-path attacker's null

The lab's known-path attacker (`python3 -m lab attack`) scored each aircraft as a z against the
same search with the curve moved to eight wrong times, summing the excess along the curve. Two
problems, fixed: a sum reads a curve that runs off its track's span (fewer frames) as less
evidence, so it now uses the mean; and eight nulls make a fragile spread: when a cloak removed
tones that the wrong-time curves happened to cross, the spread shrank and z could jump with less
evidence left. It now uses 34 wrong times (20–60 s either side; the session's curves are stored
±120 s around the audio) and reports the effect in dB beside z. Re-measured: the bathroom pass
11.1 / 11.3 / −1.2 (original / Full / Experimental) → 9.8 / 10.1 / −0.8; the ninth session
6.5 / 4.7 / 4.1 → 7.1 / 6.2 / 5.6. Conclusions unchanged; the ninth session's leak is larger than
first measured. Earlier numbers in this notebook used the first version.

**A tenth session**, indoors with construction outside and the TV on, no aircraft within 12 km
while it was audible (the recorder's new sensors: a mains-hum estimate, on-device sound labels,
an ultrasonic band, impulse responses at both ends): the check reports no flyby, and track removal
has no expected pass to work on. A plane-free control with construction, as intended.

**An eleventh, outdoors with construction (190 s):** two aircraft passed 5.3 and 6.2 km away while
it ran; the known-path attacker finds neither (z ≤ −1, all six nearest under 1). The check reports
one 2 s Doppler-shaped piece from the frame tracker (420 Hz, construction), no path-search pass.
The recorder build was the same as the tenth session's, so its mains-hum estimate still reports a
50 Hz grid (median 50.26 Hz, ±0.28 Hz) beside a clean 60 Hz line, and the ultrasonic band is
still empty.

## The curve benchmark, and a first learned detector

**The benchmark** (`python3 -m lab bench`, lab/passes.py, lab/bench.py): synthetic passes mixed into
a minute of background at a set strength, 16 per strength. A pass is an engine, not a tone: a
fundamental with up to four harmonics and often a second family; spherical spreading, air
absorption, a directivity lobe, the ground reflection sweeping through the tones (Lloyd's mirror),
the engine's speed wandering and turbulence scintillating the level, and half of them heard
through a window. Strength is the strongest tone at closest approach over the background's noise
at that frequency, in dB/Hz. Backgrounds: the nine plane-free recorder sessions (local only) and
six synthetic scenes; each background alone is a negative. A detection counts when it follows one
of the pass's tones; anything else is a false alarm.

| strength (dB/Hz) | check (the page) | blind E2 | known path (z ≥ 5) |
| ---: | ---: | ---: | ---: |
| 6 | 19 % | 6 % | 19 % |
| 9 | 44 % | 25 % | 44 % |
| 12 | 44 % | 19 % | 56 % |
| 15 | 75 % | 38 % | 62 % |
| 18 | 62 % | 56 % | 75 % |
| 21 | 100 % | 81 % | 88 % |

False alarms: the check 2 in 13 min of real plane-free audio (9/h) and 6/h beside passes; E2 none.
The known-path "ceiling" sits below the check at some strengths: a slow or distant pass's curve is
nearly flat, and a flat curve moved in time still matches it, so its z stays low. It's the right
metric for an attacker who has the track, not a bound on blind detection.

**A learned detector** (`python3 -m lab ml data|train|report`, lab/ml.py). Input: the check's kind
of picture (each frequency over its running median, each frame over its own median), on a log
frequency axis (a Doppler curve's shape is then the same at any engine frequency, only shifted)
at 64 ms frames. Model: six 3×3 convolutions dilated along time (receptive field ~8 s), residual,
14 k parameters, trained in JAX on CPU (1,500 steps, 35 min) to mark every pixel on a passing tone,
from 2,400 synthetic examples in training backgrounds only: five of the plane-free sessions and the
synthetic scenes with other seeds. The other four sessions and the three real passes are never
trained on. Passes come out the way the check makes them: the best smooth falling path through
the model's log-odds in each 10 s window, its frequency placed between log bins from the model's
own probabilities and smoothed (2 % bins alone fail the flyby fit's 0.5 %), kept when the fit
accepts it, and joined into passes of at least two windows. Threshold: about one false pass an
hour on 60 min of pass-free training backgrounds (mean probability 0.74).

Held-out backgrounds only:

| strength (dB/Hz) | clips | check | blind E2 | **learned** | known path |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 11 | 18 % | 0 % | **18 %** | 9 % |
| 9 | 12 | 33 % | 17 % | **58 %** | 33 % |
| 12 | 11 | 45 % | 18 % | **64 %** | 55 % |
| 15 | 12 | 75 % | 42 % | **67 %** | 58 % |
| 18 | 12 | 58 % | 42 % | **83 %** | 75 % |
| 21 | 11 | 100 % | 91 % | **91 %** | 91 % |

False alarms on the same clips: the check 1 (4/h) and the learned detector 2 (9/h) in 14 min of
backgrounds alone; 3.5/h and 4.3/h beside passes. With 11–12 clips per row each is ±15 %, so the
honest reading is "better from about 9 to 18 dB/Hz, by roughly 3 dB", not a precise curve.

On the real recordings (never trained on):

| recording | check | learned |
| --- | --- | --- |
| bathroom pass (1.77 → 0.98 kHz) | found | found (55–85 s, 0.96–1.76 kHz) |
| window-open climb-out (z 7 for the attacker) | **missed** | **found** (55–75 s, 0.51–0.75 kHz) |
| deck climb-out | a 5 s piece | found (55–80 s, 0.60–0.87 kHz) |
| four plane-free test sessions (9.6 min) | – | **6 false passes** (5 in the outdoor construction session) |

So it finds the faint pass the check can't, and the right one each time, but on real
construction audio it calls falling engine and beeper sounds passes far more often than the
synthetic negatives promised (about 38/h on those 9.6 minutes, against ~1/h calibrated). After
cloaking it is mixed: nothing left on the bathroom pass after Experimental or track removal; on
the window-open pass a falling piece at 650–760 Hz remains after track removal, where the
known-path attacker scores 0.8 (a residual the attacker's curve misses, or a false pass: to look
into); on the deck clip, Full's output shows two more falling tones (2.7–3.1 kHz and 0.57–0.66 kHz)
than the original did.

**A walk outdoors** (133 s, walking 133 m along streets: cars, voices; nearest aircraft a helicopter
3.7 km and an A321neo 7.3 km away): the check and E2 report nothing; the known-path attacker finds
nothing (z ≤ 1.8). The learned detector reports one pass, 395 → 343 Hz at 75–87 s, while the
A321neo was closest (81 s); but that plane's predicted curve through those frequencies falls more
steeply (408 → 322 Hz) and the attacker, searching 300–450 Hz along it, scores 0.5. Most likely a
car: one more false pass in traffic. (The corpus places the listener where the recording started;
133 m is under 4 % of these distances, but a walking recording near a close source would need the
location track.) The recorder's mains estimate now reports no grid outdoors, as it should.

**A second walk, at night** (90 s, walking about 110 m, wind most of the way; nearest aircraft
12.4 km, heard at the very end): nothing anywhere. The check finds no flyby, the learned detector
no pass, and the known-path attacker scores −0.1 and −0.5 on the two aircraft whose sound reached
the clip. A clean negative, and the first one in wind. On the recorder side it confirms a bug: its
per-second analyses (the ultrasonic scan and the new low-band level behind its aircraft check)
wrote no rows again, while the mains track, which takes audio in any block size, did.

**Indoors, window open, fan, TV and appliances** (190 s; a Boeing 737 MAX's closest approach,
2.8 km, heard 15 s in; four more aircraft within 8 km): no plane in the audio. The known-path
attacker scores 0.6 on the 737 and at most 2.3 on the others, under its bar; the learned detector
finds no pass. The check calls two short falling tones flybys (2–3 s, around the TV's music); they
don't follow the nearest aircraft's predicted curve (a 1.6 % fall where its curve falls 4 %), so
two false alarms, which cost only a harmless extra removal. The recorder's fixed analyses now
write their rows, and show two things. Its aircraft check marks all nine nearby aircraft "heard":
a 6 dB rise in broadband level anywhere within 20 s is easy to get with appliances, doors and wind
(the loudest rise near the 737 is a two-second thump). And its ultrasonic scan finds a steady tone
from something in the room for three quarters of the clip, which Full passes through unchanged:
a room fingerprint above the band anything in the cloak looks at.

**The same room again, wind outside** (190 s; stereo was asked for and iOS gave mono again; a
737 MAX 9 at 2.2 km whose closest approach reached the phone 8 s before recording began): the
attacker scores 0.5 on its receding half, the check and the learned detector find nothing. Wind
gusts fill the clip, and still raise no false pass.

**Again with the window open, TV and fan** (190 s; a Boeing 767 freighter at 3.1 km heard 64 s in,
seven more aircraft within 7 km including an Embraer 175): no plane in the audio. The attacker's
best on the eight is 0.8, the check finds no flyby, the learned detector no pass, and removal from
the archive (32 curves) fills nothing: the TV's tones fitted no curve this time. The recorder's
broadband check called three of the seven heard again.

**The same room, with a helicopter** (175 s; an Embraer 170 at 4.0 km heard 16 s in and a
Eurocopter EC135 at 4.1 km heard 31 s in): nothing found. The attacker scores −0.5 and −0.6 on
them, the check and the learned detector find nothing, and below 120 Hz the only lines are a
steady pair near 55–65 Hz present all clip long (not the rotor: no Doppler, and an EC135's main
rotor would sit near 26 Hz, which the cloak's low band replaces anyway). Removal from the archive
filled one tone at 1.9 kHz along one of 22 curves: a false fill in the TV's sound, the second.

**A 30 s clip in the same room**, started 11 s after a Boeing 737-800's closest approach (4.5 km):
its receding half scores 0.8 and removal from the archive fills nothing, but the recorder heard
it. Without any detector (raw spectrogram, quiet-percentile band levels per second): no tone at
all, yet 40–500 Hz falls by about 4.5 dB from 3 s to 25 s, where spreading alone from 4.8 to
6.8 km predicts 3.1 dB (plus a little air absorption and the jet's rearward lobe fading). The next
clip, 6 s later in the same room, is flat within ±1 dB in those bands for 52 s, so the background
isn't drifting. A jet's roar is broadband: the tone attackers can't see it, and the cloak leaves
its slow envelope above the low band. Whether a loudness envelope matched to candidate flights
gives an attacker anything is untested.

**And 52 s right after it**, with a Boeing 737 at 5.0 km heard 42 s in and a Challenger 350 at
10 km: the attacker scores 1.4 and 0.4, the check finds nothing, removal from the archive fills
nothing.

**Verdict:** worth pursuing, not yet worth porting (step 3 was "only if it clearly wins"). It wins
on sensitivity and loses on real-world false alarms. Next: harder negatives in training (vehicles
slowing down, reversing beepers, more real outdoor backgrounds: the construction session is where
it fails), a pass-level score that uses the whole curve, more clips per strength, and the real
passes that only more recordings can supply.

## Tooling review (lab detectors and tests)

- **The lab's flyby fit left out the sound's travel time.** `detect.flyby` used receive time as
  emission time; on a modelled 1,234 Hz, 141 m/s, 2 km pass a 10 s window fit 1,317 Hz and 1.7 km.
  It now solves τ + r(τ)/c = t as the Swift `FlybyGeometry` does, and recovers the pass exactly.
  Pass/fail didn't change on any scene or session (E2 re-run: only the bathroom pass passes, now
  fit at 93 m/s and 712 m, was 85–89 m/s and 566–621 m; a 10 s window still constrains the
  geometry poorly). Speeds and distances quoted from the lab's shape test before this were biased.
- **Heights against ADS-B.** ADS-B altitude is barometric (pressure altitude); the corpus measured
  aircraft heights from the phone's GPS height (±3–80 m vertically, and off by the day's sea-level
  pressure, ~40 m on the bathroom day). It now uses the phone's own pressure read the same way,
  which cancels the weather; GPS only when a session has no pressure. Closest distances moved by
  ~1 % (bathroom pass 3.11 → 3.14 km).
- **The check called a looped footstep a flyby.** Its 80 Hz thud, drifting 2 %, fit a "pass"
  3·10¹⁷ m away at 48 m/s whose closest approach lay after the clip. The flyby fit now also needs a
  distance under 30 km (an engine tone is inaudible well before). Found by running the harmless
  scenes four times over: at 10–15 s they were too short for the path search to be tested at all.
- **Tests that couldn't fail:** the falling-notes test now also requires the search to find the
  sweeps (else the shape test is never exercised); one assertion that restated another was
  replaced by a real one; the lab gained tests for the shape test (a propagated pass recovered,
  a scale and a siren rejected), the blind search (follows a 20 dB pass), and pressure altitude.

## The zoom-out: the real attacker isn't blind

E1 *is* the attacker who has ADS-B: given the plane's track, this recording shows it at z 9.5. Our
check searches blind, so it will always be weaker than an attacker with candidate flights; even a
perfect blind check is only an upper bound on what's hidden. The honest bar is **"someone who
knows where the planes were can't find them"**, and we can measure exactly that: the recorder app
logs the real tracks with every session.

## One attacker, one score (foundation review)

Different tests here had drifted into different attackers and leak rules: the place search's
calibrated p, the known-path z against 34 wrong times, the corpus's z against six, the null
test's percentile, the engine's own z, the benchmark gate's rule. THREAT_MODEL.md now names the
attacker every design decision is scored against, and one score: **where the truth ranks among
wrong answers**, read at both ends (top 5 % a leak, bottom 5 % a hole).

**The corpus's score changes.** Its z compared the traced curve with the same curve moved 24–40 s,
six times; with 75 s curves in 85 s clips the moved copies keep under half the swing, and six
values make a fragile spread. It's now scored by **u**: the traced curve's rank among wrong
places' curves, the other passes' traced shapes with their closest approach at this clip's ±6 s
(144 per pass on the tuning half). With no plane (synthetic room noise, music, pink noise, 17
shapes each) u averages 0.53, 0.52 and 0.52, with one or two of 17 in each tail: calibrated on
synthetic backgrounds (not yet checked on plane-free real audio; OPEN_QUESTIONS.md).
Untouched, the corpus's tuning half averages 0.92 (11 of 17 at u ≥ 0.95): the planes are there,
as they should be. One lesson from the test: a geometry close to the truth's (fall 0.35 deep
against 0.30) scores as well as the truth. Nearby places do, so u asks "this pass or a different
geometry", not "this exact place".

**The removal variants, re-scored** (tuning half, Full + the traced curve, one seed):

| | mean u | leaks (u ≥ 0.95) | u ≥ 0.9 | holes (u ≤ 0.05) | mean z (six wrong times) |
| --- | ---: | ---: | ---: | ---: | ---: |
| original | 0.92 | 11 | 13 | 0 | 6.16 |
| fixed stop | 0.63 | 2 | 6 | 1 | 2.02 |
| null target | 0.67 | 2 | 4 | 0 | 3.10 |
| null target, no raising | 0.69 | 4 | 6 | 0 | 2.66 |

No information gives 0.50 ± 0.07 and about one in each tail.

- **The variants are closer than z said.** z put the fixed stop well ahead (2.0 against 3.1) on
  large values like N788BM's 11.5; by rank the three are within noise of each other (17 passes,
  one seed). Raising still makes N788BM worse (u 0.26 → 1.0), but the fixed stop has two leaks of
  its own (N913TC 0.99, N231DT 0.99) that z had at 2.9 and 0.0. z and u agree on order (Spearman
  0.73) and not on size.
- **None is clean.** Every variant leaves the truth above a no-information draw on average
  (0.63–0.69). What's left is common to all three, so the next lever is what removal leaves
  behind (the many lines a real engine has, the fill itself), not where it stops.
- Decisions between these variants need more seeds, or the holdout once settled.

## What real engines carry, and an attacker that adds them up

**Lines along the corpus's curves.** For each tuning-half pass, the mean excess along its traced
curve at every rest frequency, as a z against the same rest frequency along the other passes'
curves (wrong places), and the separate lines (5 bins apart) at z ≥ 4. Chance alone gives about one
such line per curve (the same count along a wrong pass's curve); the true curves give a median of
two, from none to six. Their frequencies are mostly not harmonics of the strongest (a few are: 1042
and 2086 Hz, 225 and 450 Hz), and they're about as strong as the strongest (0.3–2.4 times its
excess). So a real pass is a few unrelated lines at similar levels, not a tone and its ×2 and ×3:
the synthetic engine was wrong in kind more than in count, and the engine's harmonic fill
(TrackFill's ×2 and ×3, under the null target) often aims at lines that aren't there (now off by
default). Caveat: the per-rest z here is against wrong places' curves on the same clip, and those
are lifted near a strong line they cross (see "What the leaks are made of"), so faint lines
next to strong ones may be undercounted.

**The multi-line attacker.** Every line of one engine follows the same Doppler factor, so an
attacker can add up the best few separate lines along a curve (`locate.Scene.lines_of`; separate
meaning at least the tolerance's 5 bins apart, so one line counts once). On plane-free audio
(synthetic room noise, music, pink noise; 17 shapes each) it stays calibrated there: mean u 0.49–0.56 for
2, 4 or 8 lines. On the untouched corpus it finds 14–15 of 17 passes in the top 5 % (one line: 11).

**Cloaked, against it** (tuning half, Full + the traced curve, kept copies in
`$LAB_DATA/cloaked/zenodo-tune/`, two seeds = 34 cloaked passes):

| | mean u, 1 line | 4 lines | leaks of 34, 1 line | 4 lines | holes of 34, 1 / 4 lines |
| --- | ---: | ---: | ---: | ---: | --- |
| fixed stop | 0.65 | 0.76 | 3 | **12** | 2 / 2 |
| null target, no raising | 0.73 | 0.79 | 8 | **14** | 0 / 0 |

No information gives about 2 of 34 in each tail.

- **Lines below the stop still add up.** The engine removes a line while the best single line
  stands out (z ≥ 1 for the fixed stop); several lines each under that bar sum to a leak.
- **The two variants are the same against it:** fixed minus no-raise, per pass averaged over the
  seeds, −0.03 ± 0.05.
- **Seeds matter.** The same pass's u under two seeds correlates 0.33–0.61 for one line and
  0.60–0.82 for four: a single seed's result on one pass is mostly noise.
- What follows: the engine's own stopping test should use the same statistic (the best four lines
  along the curve, against wrong times), and the fill should go after every line that adds to it.

**Removing deeper, as a first check** (`--track-stop -0.5 --track-max-tones 48`: the single-line
test, kept going until it's below average):

| | mean u, 1 / 4 lines | leaks of 34, 1 / 4 lines | holes of 34, 1 / 4 lines | sound change (mean, max) |
| --- | --- | --- | --- | --- |
| fixed stop | 0.65 / 0.76 | 3 / 12 | 2 / 2 | 0.98 dB, 1.91 |
| null target, no raising | 0.73 / 0.79 | 8 / 14 | 0 / 0 | 1.15 dB, 2.05 |
| deeper | 0.55 / 0.63 | 3 / 8 | 1 / 2 | 1.24 dB, 2.04 |

Going deeper takes a third of the four-line leaks for a quarter of a decibel, without more holes;
still four times chance. A stop on the four-line statistic itself is the next step.

**Does the synthetic test now agree with the corpus?** `lab nulltest 12 --plane` with the
corpus's kind of engine (`nulltest.engine`), the truth's percentile among 28 other times:

| with a plane | room, 1 / 4 lines | music | pink | mean, 4 lines |
| --- | --- | --- | --- | ---: |
| untouched | 0.93 / 0.93 | 0.85 / 0.83 | 1.00 / 0.98 | 0.91 |
| fixed stop | 0.65 / 0.68 | 0.79 / 0.78 | 0.38 / 0.43 | 0.63 |
| null target | 0.65 / 0.75 | 0.68 / 0.66 | 0.55 / 0.51 | 0.64 |
| null target, no raising | 0.65 / 0.75 | 0.63 / 0.60 | 0.54 / 0.48 | 0.61 |

(± 0.06–0.10 each.) With the old engine (a tone, ×2, ×3) the same test put the no-raise target
far ahead of the fixed stop (0.43–0.57 against 0.63–0.93), which the corpus didn't bear out. With
the corpus's kind of engine the two come out level, as on the corpus (−0.03 ± 0.05). The synthetic
residual is smaller than the corpus's (0.61–0.64 against 0.76–0.79 with four lines), and the
four-line attacker gains less over one line here (why isn't settled; the synthetic levels and
backgrounds aren't fitted to the corpus's). It agreed with the corpus on the one comparison
checked (fixed against no-raise); one agreement isn't enough to rank variants by it, so the corpus
still decides.

With no plane (`lab nulltest 12`; music and pink rerun with `--kinds`, so their draws differ from a
full run's), each cloak against untouched, four lines:

| no plane | room | music | pink |
| --- | ---: | ---: | ---: |
| untouched | 0.33 | 0.42 | 0.51 |
| fixed stop | 0.35 | 0.42 | 0.35 |
| null target | 0.32 | 0.44 | 0.35 |
| null target, no raising | 0.31 | 0.36 | 0.35 |

(± 0.07–0.09.) Room and music match untouched. Pink is 0.16 lower under every variant: a hole of
about two standard errors, the same place one showed before (pink, 0.39 → 0.30). Removal finds
chance lines in pink noise and takes them out; worth checking with more runs before the stop
changes, since a four-line stop will remove more.

## A four-line stop, and what the leaks are made of

**Pink, more runs.** 24 plane-free pink runs, paired with untouched: the fixed stop is lower by
0.07 ± 0.04 (four lines; one line 0.09 ± 0.05), and changes the outcome in 12 of the 24. Smaller
than the first 12 runs suggested, still likely real.

**The engine's own z isn't fair in noise.** Over 16 seeds of white noise along the test pass, the
engine's verdict (the curve against itself 20–60 s away) averages z 0.9 with one line and 1.3 with
four, up to 3.2; a fair null would average 0. With the stop at z 1 the fill acts on noise about half
the time: a plausible source of the pink hole, not yet tested (OPEN_QUESTIONS.md).

**`--track-lines 4`** (the verdict adds up the best four separate lines; the fill keeps going
while the sum stands out, the strongest line first; 48 tones). Corpus tuning half, 34 cloaked
copies, against the four-line attacker:

| | mean u | leaks | holes | sound change (mean, max) |
| --- | ---: | ---: | ---: | --- |
| fixed stop | 0.76 | 12 | 2 | 0.98 dB, 1.91 |
| deeper (stop −0.5, 48 tones) | 0.63 | 8 | 2 | 1.24 dB, 2.04 |
| four-line stop | 0.73 | 9 | 0 | 1.25 dB, 3.49 |

Plane-free pink, paired with untouched: −0.09 ± 0.04, the fixed stop's hole again (−0.02 ± 0.04
against it). The four-line stop is no better than removing deeper (−0.10 ± 0.07 the other way),
so the default stays one line; the option stays for the work below.

**What the leaks are made of (corrected).** In every copy that still leaks, the attacker's four
lines, each looked up in the original as a z against wrong places at that rest frequency: of 68, 24
were lines there (z ≥ 4), and many others look much stronger after cloaking (N60RS 450 Hz z 0.5 →
6–8). A first reading, "the fill draws the curve", was wrong. Filling N60RS one tone at a time:
removing its 503 Hz line moves the 450 Hz z from 0.6 to 7.3, but the true curve's own excess at
450 Hz doesn't change (3.93 → 3.94); the wrong places' curves at 450 Hz fall (median 5.52 → 3.52),
because they cross the 503 Hz line and were scoring on it. A strong line lifts every wrong curve at
nearby rest frequencies that crosses it, never the true curve's (parallel to it), so in the original
the truth at those rests ranks low; removing the line takes the lift away. That z is confounded; the
leaks themselves (u, the truth's four best lines against wrong places' four best, on the same
cloaked audio) aren't, since nothing is left to cross.

**Is the fill level?** Filling along wrong places' curves at 30 rest frequencies and scoring with the
attacker's statistic: on synthetic white and pink noise (16 and 48 kHz) the change is +0.01 to
+0.04 (lines are ~0.4). On the corpus clips it is −0.5 below 600 Hz through the attacker's best of ±2
bins and about 0 above, for every fill level tried (`LineFill.level`: the median fill, a log-mean,
a quadratic fit across the sides, resampled side bins, the same bin at other moments; the levels
themselves differ by up to 1 dB in the fill's own spectrum). The quadratic fit and resampling were
dropped afterwards (resampling read worse, nothing favoured the fit); the log-mean and same-bin
levels stay as options, off, until a plane-free test can judge them, and the same-bin level's cap on
what it copies was raised from 4× to 10× the bin's median (4× threw away 1 in 16 noise draws and
left the fill ~0.9 dB quiet, so its run above is biased low). But those clips aren't plane-free:
the wrong curves cross the clip's own engine lines, strongest below 600 Hz, and filling removes those
crossings, the same confound. So there's no clean evidence yet of a fill bias on real audio; it
needs plane-free real backgrounds to measure.

**What's settled:** the four-line attacker finds 8–12 of 34 cloaked passes; removing deeper helps a
third; a four-line stop doesn't beat it (both on 34 copies of 17 passes, so "settled" means for
this half of this corpus); the engine's stopping test is biased in noise (z mean ~1 on synthetic
white noise). What isn't: why the rest leak, between faint real lines the engine never reaches (its biased
stop, its tolerance) and the fill. Next: the fill on plane-free real audio, and a fair null for the
engine.

## A review of the above

A pass over the code and claims since "One attacker, one score". What changed, and what it does
to the numbers recorded above:

- **A line exactly on an FFT bin centre was never filled** (LineFill's guard was `c > side` where
  the band puts the centre at exactly `side`): every frame skipped. Real lines almost never sit
  exactly on a bin, so no corpus or session number above should move; synthetic tests at round
  frequencies could have.
- **`harmonics` 1 still filled ×2** under the null target; now 1 means none, and it's the default.
  The null-target rows above were run with ×2 and ×3 filled.
- **The same-bin fill level capped its copies at 4× the bin's median**, which drops 1 in 16 noise
  draws and leaves the fill ~0.9 dB quiet; now 10×. Only the fill probe above used it.
- **Ranks with an unscorable truth came out 0** (a hole) instead of NaN; none of the runs above hit
  it (every pass scored), but a curve leaving the band would have.
- **`lab zenodo` scored with one line** while the scoring attacker adds four; it now reports both
  (u: four lines, u1: one).
- **The fill is a little loud in plain noise:** along a line sweeping 10 Hz/s in white noise,
  +0.4 dB in mean power over 6 seeds (+0.2 dB in log power); the attacker's statistic sees
  +0.01–0.04. The old test ("strip vs beside within 2.5 dB") couldn't see it. Cause open.

What isn't known, and the pitfalls that misled earlier entries (few wrong answers, the synthetic
×2/×3 engine, the crossing lift, single seeds, loose tolerances): [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md).

## Real backgrounds: is the score fair, and does the cloak leave a mark?

Our own tuning sessions, at moments when no tracked aircraft comes within 4 km for ±20 s (91 such
moments in 16 sessions; aircraft without ADS-B aren't in the tracks, so "no tracked aircraft" isn't
"silent", only unrelated). A public-corpus curve shape (shapes only, never a position) placed there
is a pass nothing follows. Its wrong answers are the other shapes at the same moment ±6 s, as
`zenodo.u` scores a corpus pass. `lab blank`.

**The score is fair on real audio in aggregate.** Every tuning-half shape as the truth at every
moment, nothing cloaked, gives 1,547 scores:

| | mean u | per-session means | top 5 % | bottom 5 % |
| --- | ---: | ---: | ---: | ---: |
| 1 line | 0.496 | 0.506 ± 0.007 | 5.4 % | 6.3 % |
| 4 lines | 0.494 | 0.493 ± 0.007 | 6.1 % | 6.6 % |

A single shape, though, carries a baseline of its own with nothing there: from 0.33 (N451EE) to 0.59
(N913TC), four lines. So one pass's u should be read against its shape's baseline. With one shape
per session (all of a session's placements share it, in every `lab blank` table here), a set of
placements' mean "before" wanders (0.61 in a first run of 31, 0.39–0.44 in
a run of 91), and any processing pulls it back toward that set's baselines. A cloak measured
against its own "before", or against 0.5, mostly measures that regression. Two first runs did just
that and read as a hole in one and almost nothing in the other.

**Measured right: against the same preset blind to the curve.** Each placement's copy is compared
with a control, the Full preset with the same seed and no `--expect`. Every other stage is blind to
the curve anyway. The difference is the track step's own mark (91 placements, seed 7):

| against the blind preset | 1 line | 4 lines | where it filled, 4 lines | where it didn't | filled on | tones per copy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fixed stop | −0.027 ± 0.015 | −0.029 ± 0.012 | −0.121 ± 0.056 (27) | 0.000 (64) | 30 % | 0.5 |
| deeper (stop −0.5, 48) | −0.020 ± 0.027 | −0.038 ± 0.023 | −0.091 ± 0.057 (50) | 0.000 (41) | 55 % | 3.4 |

(± by session.) The control checks itself: where nothing was filled, the effect is exactly 0.

- **The cloak leaves a small hole where nothing passed.** Told to expect a pass that isn't there,
  the fixed stop still fills on 30 % of curves, and where it does the truth drops by about 0.12.
  Overall −0.03 ± 0.01, with the bottom tail about doubled (8 of 91 in the bottom 5 %, ~4.5 by
  chance). Sound change over the blind preset: +0.02 dB.
- **It's the stopping test, not the fill's level.** In a first run (31 placements, two seeds), the
  three fill levels (`median`, `logMean`, `binTime`) changed the outcome on only the 6–8 placements
  where anything was filled, and moved the mean by under 0.01. The stop's bias in noise (its z
  averages about 1 where a fair test averages 0) makes it remove chance matches along the curve.
  That's the hole mechanism, now on real backgrounds as well as synthetic pink noise.
- **The blind stages reshuffle a single placement a lot** (one went 0.92 untouched → 0.28 after
  the blind preset). They don't move the aggregate in expectation, but they're why a control is
  needed.

## An independent review

A second agent reviewed the repository at 8d2f75a (no private recordings, read-only reproductions).
All four defects it reported held up against the code and are fixed, each with a regression test
that fails on the old code:

- **F-01:** a session id from a bundle's `meta.json` became a folder name unchecked, and that folder
  was deleted before anything was validated (`../x` or an absolute path reached outside the sessions
  folder). Ids are now plain names only, and an existing session is replaced only after the new one
  indexes (restored otherwise).
- **F-02:** a zero null spread made `locate.zscores` infinite, and `combine` turned that into the
  largest float. The spread now has a positive floor (1e-3, as the engine's), and non-finite z don't
  count.
- **F-03:** the ADS-B archive's half-hour files were found from a few boundary times and, in
  `backfill`, indexed from the first sample's UTC date: a recording across midnight asked for index
  48 of the wrong day, and one longer than ~40 min could skip half hours. Every half hour is now
  enumerated with its own date. Our sessions are short and none crossed midnight, so no result
  should change.
- **F-04:** `null_bits` drew each aircraft's wrong-place z independently, losing the dependence
  between aircraft that share a background, which can make the truth look rarer than it is. Draws
  are now joint (one wrong place, all its aircraft). The place-search p-values recorded above used
  independent draws and need re-scoring (OPEN_QUESTIONS.md).

It also found the README still said "only tested on synthetic recordings" (corrected). It suggested
keeping three claims apart (a line removed, a track's score lowered, the place protected; now in
THREAT_MODEL.md) and scoring after a real codec and export (now an open question).

## A fair stopping test

**Why the old one was biased.** The engine's verdict compared the pass's curve with the same curve
moved 20–60 s. Across the ±25 s window those copies are mostly the pass's flat tails. The verdict
takes the best of ~1,800 rest frequencies, and on the log-frequency grid neighbouring rests fall in
the same FFT bin. Along a flat curve they stay in the same bin every frame (strongly correlated,
fewer independent tries, a lower best); along a sweeping one they decorrelate (more tries, a higher
best). So the true curve beat its own copies in pure noise.

**The fix** (`--track-null wrongPlaces`, experimental): compare with curves a different geometry
would give: the pass's own swing scaled in depth (log factor) and duration by 0.6, 1 or 1.6 (not
both 1), centred −6…+6 s from its closest approach, each with the same ±6 s timing slack as the
truth. They sweep like the truth, so the best-of-many advantage cancels.

| verdict in white noise (16 seeds) | mean z | fires (z ≥ 1) | tone z at 5 / 8 / 11 dB |
| --- | ---: | ---: | --- |
| wrong times, 1 line | +1.05 | 8/16 | 4.3 / 4.1 / 10.9 |
| wrong times, 4 lines | +1.38 | 10/16 | 1.6 / 1.7 / 4.8 |
| wrong places, 1 line | −0.06 | 1/16 | 1.7 / 1.6 / 6.2 |
| wrong places, 4 lines | +0.15 | 3/16 | 0.3 / 0.4 / 5.0 |

A faint pass scores lower: partly the bias that's gone, partly real (similar geometries partly
match a real line, as they do for the attacker's own `u`).

**On real backgrounds** (`lab blank`, 91 placements, against the blind preset, 4 lines): fires on 14 %
of curves nothing follows (30 % before), and the hole goes from −0.029 ± 0.012 to −0.005 ± 0.009.

**On the corpus** (tuning half, two seeds, 34 copies): mean u 0.81 and 13 leaks with four lines,
against 0.76 and 12 for the fixed stop (per pass +0.04 ± 0.04; one line +0.07 ± 0.04). Not
significant, and in the expected direction: the old stop's bias also removed faint real lines that a
fair test calls chance.

So the fair stop fixes the hole and costs little or nothing on leaks. Leaks are still the bigger
problem (12–13 of 34, chance ~2), and removing more (deeper) helps them only by also firing more on
noise. A stop that doesn't trade one for the other is the null target with fair nulls: remove until
the pass's score is a random draw from its wrong places (no raising). The earlier null target used
the biased wrong-times nulls.

**Fair, but weaker.** On the corpus's own shapes at 48 kHz, nothing filled (`--track-stop 999`), the
engine's z on the 17 untouched passes against white noise along the same shapes:

| comparison | real passes, median z (≥ 1) | white noise, mean z (≥ 1) |
| --- | ---: | ---: |
| wrong times | 2.70 (17/17) | +1.50 (10/17) |
| scaled copies (`wrongPlaces`; 0.4–2.5 families no better) | 1.10 (11/17) | +0.41 (7/17) |
| physical library (`library`) | 1.40 (12/17) | +0.35 (4/17) |

(Spreads 1.3–1.6. A median-and-MAD z didn't help.) The scaled copies sit on a real line near the
closest approach and share its credit. The library (`lab/geometry.py`, `TrackFill.flight`: the
Doppler curves of straight, level flight at 5 speeds × 5 closest distances, aligned on their
steepest fall) is the attacker's kind of wrong answer. As wrong places for `u` it nearly matches the
other passes' shapes on the untouched corpus (mean 0.89/0.93 against 0.92/0.94; top 5 % 10/12 of
17 against 11/14).

**As the stop, on the corpus** (34 copies, four lines):

| | mean u | leaks | against the old stop |
| --- | ---: | ---: | ---: |
| wrong times (default) | 0.76 | 12 | |
| deeper (wrong times, stop −0.5) | 0.63 | 8 | −0.13 ± 0.05 |
| scaled copies | 0.81 | 13 | +0.04 ± 0.04 |
| library | 0.83 | 17 | +0.07 ± 0.05 |
| library, null target (no raising) | 0.83 | 17 | +0.07 ± 0.05 |

**The trade-off.** The old stop's bias worked as extra removal: it helped against leaks and made the
hole. A fair stop removes less, which fixes the hole and costs leaks. Every stop seen so far sits on
one line between the two, because both come from how much is removed along the true curve, and a
real pass's faint lines are about as strong as chance matches along it. No per-pass stopping rule
removes the one without the other. The default stays `wrongTimes`; the fair comparisons stay as
options.

**What follows: remove along wrong places too.** A hole gives the place away only if it's specific to
the truth. If the cloak removes along the true curve as deeply as it likes (deeper had the fewest
leaks) and also, with the same rule, along a few wrong places' curves, an attacker looking for the
most-cleaned place finds several. The truth's removal stops being evidence. The cost is more fill
(sound change so far 0.5–1.2 dB). Untested.


## What the remaining leaks are made of

**Lines the cloak never touches.** Each cloaked copy of the corpus tuning half (current build, two
seeds) was re-run to get the cloak's own list of filled tones. Each of the four lines the attacker
adds up on the cloaked audio was then compared with wrong places' values at the same rest frequency
on the same audio:

| | leaks of 34 | tones filled per copy | attacker's lines in leaking copies the cloak never filled |
| --- | ---: | ---: | ---: |
| default stop | 12 | 5.2 | 44 of 48 (92 % of their excess) |
| deeper (stop −0.5, 48 tones) | 8 | 14.5 | 17 of 32 (69 %) |

Even removing deeper, the cloak stops while its own verdict says nothing is left (best line z <
−0.5), and the attacker still finds lines at z ≈ 3 against wrong places. They measure differently:
best single line against wrong times, ±6 s slack, the engine's whitening; against the best four
lines against other geometries, the lab's whitening. A later stage can't be re-sharpening them:
the track step runs after every Full stage.

**The attacker in the loop** (`--track-rests`, a diagnostic that fills given rest frequencies only):
starting from each cloaked copy, up to six rounds of "the attacker's four lines on the current audio
→ fill exactly those", stopping once u < 0.9.

| | leaks before | after | holes after | sound change |
| --- | ---: | ---: | ---: | ---: |
| default stop | 12 | 3 | 2 | 1.18 dB |
| deeper | 8 | 3 | 2 | 1.38 dB |

Most leaking copies fell below 0.9 within one to three rounds (4–12 more tones): **the fill can remove
what the attacker uses, if it's told where.** The fix that follows is to give the cloak the
attacker's own statistic.

**Two passes resist, and they aren't lines.** N60RS and N451EE stay at 0.95–1.00 through six rounds.
After the first round the attacker's picks crowd into a band and shift every round: N60RS
1,209, 1,235, 1,255, 1,281, 1,301… and 1,648–1,934 Hz; N451EE across 330–1,320 Hz. That's broadband
engine noise whose spectral shape moves with the Doppler factor. Every rest frequency in the hump
follows the curve, so ~30 Hz strips filled a few at a time can't finish it. It needs band-level
treatment along the pass (a stronger, time-varying flatten in the pass's window) or decoys.

## The cloak judges like the attacker

**The port.** `Attacker` (Sources/OctaveCamoKit/Scrub/Attacker.swift) is the lab's scoring
statistic in the engine: the lab's whitening (scipy-framed STFT, exact 15 s running median), the best
four separate lines along a curve, and the truth's rank among wrong places, ties halved. On the
public corpus's 17 tuning passes its ranks equal the lab's to three places, against both wrong-place
sets below (17 of 17 each; lab/tests `EngineAttacker` checks it on synthetic passes).

**Which wrong places.** The cloak can't see the other passes the corpus ranks against, so it needs
wrong places of its own. Two sets, compared on the 17 passes after the blind preset and on 37
plane-free real-background placements:

| wrong places | agrees with corpus u (corr.) | corpus leaks it ranks ≥ 0.9 | blank: mean rank | blank: ≥ 0.9 |
| --- | ---: | ---: | ---: | ---: |
| the truth's curve scaled (factor^a, time ×b, a, b ∈ {0.6, 1, 1.6}) × 9 offsets: 72 | 0.99 | all | 0.49 | 5.4 % |
| physical flights (5 speeds × 5 distances) × 9 offsets: 225 | 0.93 | 73 % | 0.47 | 0 % |

Physical flights are too easy to beat: the far, flat ones match a real background's steady lines, so
the truth rarely stands out among them. The scaled truth is the default (`--track-rank-null`).

**The stop** (`--track-target rank`). Judge the pass; if it ranks below 0.9, leave the audio alone.
Otherwise draw a target g uniformly from 0 to 1 (seeded, mixed with a hash of the clip), and fill the
attacker's best line on the current audio, one at a time, re-judging after each, until the rank is at
or below g (at most 24 fills, each rest at most twice). Under the null only the top 10 % is touched
and it's spread over 0…1, so by the cloak's own measure it can't leave a hole beyond about 0.5 % of
copies.

**Corpus tuning half** (17 passes × 2 seeds, four lines):

| | leaks of 34 | holes | mean u | tones filled per copy | sound change |
| --- | ---: | ---: | ---: | ---: | ---: |
| default stop | 12 | 2 | 0.76 | 5.2 | 0.98 dB |
| deeper (stop −0.5, 48 tones) | 8 | 2 | 0.63 | 14.5 | 1.24 dB |
| rank, physical flights | 8 | 2 | 0.76 | 8.1 | 1.00 dB |
| **rank, scaled truth** | **5** | **3** | **0.63** | **9.8** | **1.16 dB** |

Two of the holes are N373DF in both seeds, which the stop leaves alone (it ranks 0.01 before
anything is filled); the third, N231DT s7 (u 0.05), is new. The five leaks:
- N413AK_R05, both seeds: the loop gives up (1.0 → 0.90 and 1.0 → 1.0) before its target.
- N784MB s8 (1.0 → 0.89, target 0.60) and N60RS s7 (1.0 → 0.93): stopped short too; N60RS is one
  of the two broadband humps.
- N621KS s8: the cloak ranks it 0.85 and leaves it alone, but the corpus's wrong places put it at
  1.00.

**After cloaking the two scores part ways.** Before the cloak the engine's rank and corpus u agree
(0.99); after it, a copy the cloak lowered to 0.11 can still read 0.54, and one left at 0.85 reads
1.00. The cloak optimizes against its own wrong places, and what it learns doesn't fully carry over
to different ones. That's the expected cost of a cloak judging itself, and why it's scored against
the corpus's.

**Real backgrounds** (`lab blank`, 91 placements in 16 sessions, two seeds, against the preset
blind to the curve): 88 scorable placements in 16 sessions,
four lines:

| | fires on | effect against blind | where it fired | bottom 5 % (of 176) | sound change over blind |
| --- | ---: | ---: | ---: | ---: | ---: |
| default stop | 27 % | −0.026 ± 0.012 | −0.11 ± 0.06 | 19 | +0.02 dB |
| rank stop | 3 % | −0.011 ± 0.007 | −0.45 ± 0.08 | 18 | +0.00 dB |

The rank stop barely touches audio with no plane in it. Where it does fire it's meant to move the
truth from near the top to a uniform target, about −0.45 on average, and that's what it does. That
sets its mean effect at about −0.45 × the rate it fires (here 3 %: −0.014), so the −0.011 is the
design, not a bias. It's under half the default's mark, but at 1.6 standard errors it isn't shown to
be zero, and the bottom tails (18 against 19 copies) can't be told apart at this size.

**Verdict.** On the tuning half the rank stop leaks least of every option tried (5 of 34 against 12
for the default and 8 for deeper removal), costs 0.2 dB more sound change than the default, and
leaves a smaller mark on real backgrounds. It isn't the default yet: the tuning half is worn, and
one seed pair can't separate 5 from 8. Next: why some passes can't reach their target (the fills
run out before the rank comes down), then the holdout, scored once.

## Deep filling leaves a trace of its own

**The stuck passes run out of fills, not lines.** Every corpus copy the rank stop left above its
target had used all 24 fills on 24 different rests. Raising the cap on those seven passes (two
seeds):

| cap | leaks of 14 | holes | tones per copy | sound change |
| ---: | ---: | ---: | ---: | ---: |
| 24 | 4 | 0 | 17.3 | 1.67 dB |
| 48 | 2 | 1 | 25.4 | 1.77 dB |
| 64 | 3 | 1 | 26.5 | 1.78 dB |

But more filling made some copies worse: N913TC s7 went from 0.40 (24 fills) to 0.99 (35), and
N413AK_R05 s8 from 0.72 (48) to 1.00 (63), with the attacker's four lines all within 0.2–0.8 % of
strips the cloak had filled. After heavy filling the wrong places' scores bunch up (N413AK: spread
0.84 → 0.15 in the sum of four lines), so a small tilt along the truth decides the rank.

**With nothing there, filling raises the rank.** 40 strips filled along a pass curve (300–2,700 Hz,
`--track-rests`) on 70 s of noise with no plane, the engine's judge before and after (12 seeds):

| background | fill | rank change | after ≥ 0.9 |
| --- | --- | ---: | ---: |
| white noise | median (default) | +0.18 ± 0.07 | 2/12 |
| white noise | shift | +0.32 ± 0.07 | 4/12 |
| noise + 30 steady tones (5–15 dB per bin) | median | +0.29 ± 0.10 | 4/12 |
| noise + 30 steady tones (35–45 dB per bin) | median | +0.48 ± 0.03 | 10/12 |
| the same | binTime | +0.52 ± 0.04 | 11/12 |
| the same | logMean | +0.32 ± 0.05 | 3/12 |
| the same | shift | −0.08 ± 0.03 | 0/12 |

The same pipeline with a fill that changes nothing leaves every rank exactly as it was. Ten strips
on white noise: +0.09 ± 0.05.

**What it's made of.**
- **Not refilling:** the same strip filled 1–8 times doesn't build up (+0.01 dB along the curve).
- **Not cutting off steady tones:** leaving bins with a steady component unfilled changed nothing
  (+0.48 either way).
- **A spikier fill:** cells drawn independently (median, logMean, binTime) have real noise's median
  but a fatter upper tail in the attacker's whitened excess. On white noise the 99.9th percentile
  goes 10.0 → 10.4 dB; on the tones scene the 99th goes 7.8 → 8.8. This holds along a flat curve as
  much as along a steep one, so it isn't the sweep. The attacker's ±2-bin max and its best four rests
  out of ~1,700 pick out exactly that tail.
- **`--track-fill-level shift`:** copies the same bins' complex values from another moment of the
  same recording, so filled cells keep real noise's correlations. It takes the tail back to
  background's (tones scene, 99th percentile 7.9 against 7.8) and clears the tones scene.
- **What's left on white noise is tiny but decisive.** On white noise `shift` moves the truth's
  best four up by 0.05 dB and the wrong places' down by 0.07, but there the scaled-truth wrong places
  spread by only 0.10. Against that null, any processing done only along the truth has to be
  neutral to about 0.01 dB per line.

**What it means.** Light filling (the default's 0.6 tones per copy on real backgrounds) is
unaffected. Removal that fills dozens of strips along the true curve partly writes its own trace,
which a stronger stop can't fix: more fills, more trace. Some of what "lines the cloak never filled"
measured in leaking copies (above) may be this. Directions:
- processing that isn't specific to the truth: the same fills along decoy curves;
- removal that changes nothing where nothing is there: subtracting the tracked line rather than
  replacing its strip;
- a cap on total fills.

## Subtracting the line instead (a negative result)

A prototype in the lab (not in the engine) removed each of the attacker's picks by subtracting it
coherently along the traced curve, instead of filling its strip. It heterodynes with the curve's
phase, averages over L seconds, and subtracts, after a fine search for the line's exact rest
frequency within ±1.5 %.

- **Empty audio, 40 removals** (as above, lab rank, 12 seeds): it raises the rank like the fill:
  white noise +0.32 ± 0.07, steady tones +0.54 ± 0.03 (12/12 at ≥ 0.9). Putting matched
  narrowband noise back after subtracting helps on white noise (+0.15 ± 0.06) but not over steady
  tones (+0.54).
- **On the stuck corpus passes it removes nothing that matters:** N784MB stays at rank 1.00 after
  8–9 removals, with L = 1, 0.2 or 0.05 s (bands of about ±1, ±5 and ±20 Hz). The lines the attacker
  adds up don't fit a coherent tone along the traced curve. The fill's strip (±20–30 Hz, close to
  the attacker's own ±2-bin tolerance) catches them.
- **A removal moves its neighbours.** One ±20 Hz subtraction at 431 Hz on N784MB (no refill) raised
  every rest from 400 to 424 Hz by +0.6 to +1.5 and lowered 436–440 Hz. That held when only the
  steep part of the pass was touched, so it isn't the flat approach and recession. The subtraction
  itself checks out on a synthetic tone (−58 dB on the line, symmetric skirts).

**What the two results share.** Everything tried so far changes cells only along the truth's family
of curves, on parallel strips. A wrong place's curve crosses those strips; the truth's own best
rests run parallel to them and never cross. So any change the processing makes, up or down, reaches
the wrong places and not the truth's untouched lines, and against wrong places that bunch within
0.1 dB it shows. That points to processing that isn't confined to the truth: the same removal along
decoy curves.

## Decoys: the same fill along wrong places' curves

**What it does** (`--track-decoys K`, experimental). For each pass the cloak draws K decoy curves:
the truth's curve reshaped as the attacker's wrong places are (factor^a, time stretched ×b about the
closest approach, moved by an offset). Every time it fills a rest along the truth, it fills the
same rest along each decoy curve with the same rule. The processing is then no longer confined to
the truth's family, so the trace above lands on the decoys as well as the truth.

**The decoys mustn't point back to the truth.** Assume the attacker has read the code. The first
version drew decoys from the attacker's own grid (a, b ∈ {0.6, 1, 1.6}, not (1, 1), nine offsets),
which surrounds the truth: given every processed curve, the one nearest the set's centroid is the
truth 94 % of the time (85 % for the one nearest the others in all), against 11 % by chance. Now the
truth and its decoys are drawn alike: reshaping composes by adding (log a, log b, offset), so the
cloak draws K + 1 points independently (log a and log b uniform within ±0.5, the offset within
±5 s), the truth takes the first, and each decoy is the truth moved by its point's difference from
the first. Any member is then equally likely to be the truth, whatever rule picks it
(`testDecoysDontPointBackToThePass`: nearest the centroid, nearest the others, widest Doppler swing,
each about one in nine). Nothing is redrawn: a second try kept only decoys whose factors stay within
0.5–2, which kept the ones on one side of a fast pass and left the truth at an edge (the centre 34
of 600 times, not 67). A decoy is filled wherever its curve is in the band.

What this doesn't hide: the decoys are reshaped copies of the truth, so some imply speeds or
distances no real flight has. An attacker who can find the processed curves and judge which are
plausible flights could still pick out the truth more often than one in K + 1. Finding them takes a
blind search for the fill's own trace, which with 8 decoys is below what we can measure (below).

The results below were run with the first version except the empty-audio and corpus rows marked
"8, drawn alike".

**Empty audio** (40 strips, as above, 12 seeds, rank change):

| decoys | white noise | noise + steady tones (35–45 dB) |
| ---: | ---: | ---: |
| 0 | +0.18 ± 0.07 | +0.48 ± 0.03 |
| 4 | +0.18 ± 0.07 | +0.14 ± 0.08 |
| 8 | +0.06 ± 0.10 | +0.04 ± 0.09 |
| 8, drawn alike | −0.10 ± 0.11 | −0.07 ± 0.09 |

With 8 the trace is no longer measurable in either scene.

**Corpus tuning half** (17 passes × 2 seeds, rank stop, four lines):

| | leaks of 34 | holes | mean u | tones filled per copy | sound change |
| --- | ---: | ---: | ---: | ---: | ---: |
| default stop | 12 | 2 | 0.76 | 5.2 | 0.98 dB |
| rank, no decoys | 5 | 3 | 0.63 | 9.8 | 1.16 dB |
| rank, 4 decoys | 1 | 2 | 0.53 | 6.2 | 1.31 dB |
| rank, 8 decoys | 2 | 3 | 0.50 | 5.9 | 1.39 dB |
| rank, 8 decoys, drawn alike | 1 | 3 | 0.51 | 5.6 | 1.31 dB |

The passes that were stuck now reach their targets with fewer fills: N413AK_R05 (1.0 → 0.03–0.67),
N784MB (1.0 → 0.07–0.53), N60RS. What remains is by design or not the fill:
- N373DF, both seeds, is a hole the stop leaves alone (it ranks 0.13–0.18 before anything is
  filled).
- N621KS s8 leaks with any number of decoys: the cloak ranks it 0.85 and leaves it alone, and the
  corpus puts it at 1.00. That's the act threshold and the two wrong-place sets disagreeing, not
  the fill.
- 8 decoys' extra leak (N60RS s7, target 0.955) and extra hole (N413AK s8, target 0.092) are
  the drawn targets, which a uniform target puts above 0.95 or below 0.05 one time in ten.
- Drawn alike, the one leak is N621KS s8 again, and the third hole is N4004R s7 (rank 1.0 → 0.06
  against a target of 0.22: one fill overshot).
So between 4 and 8, or the two ways of drawing them, the corpus can't tell. Sound change goes up by
0.15–0.23 dB over no decoys.

**Real backgrounds** (`lab blank`, 86 scorable placements in 16 sessions, two seeds, against the
preset blind to the curve, four lines):

| | fires on | effect against blind | where it fired | bottom 5 % (of 172) | sound change over blind |
| --- | ---: | ---: | ---: | ---: | ---: |
| rank, no decoys | 3 % | −0.011 ± 0.007 | −0.45 ± 0.08 | 18 of 176 | +0.00 dB |
| rank, 4 decoys | 3 % | −0.011 ± 0.006 | −0.43 ± 0.09 | 17 | +0.00 dB |
| rank, 8 decoys | 3 % | −0.012 ± 0.007 | −0.48 ± 0.09 | 17 | +0.01 dB |

Decoys don't change what happens with no plane: the rank stop fires on the same 3 % and moves those
copies to a uniform target, as designed. (First version only. Drawing them alike changes only what
is filled where the stop fires, so it wasn't rerun.)

**Verdict.** Decoys fix what stopped the rank stop short: leaks fall from 5 of 34 to 1–2, with no
new mark on real backgrounds, for about 0.2 dB more sound change. 8 decoys drawn alike is the
candidate for the holdout: on the corpus it can't be told from 4, it's the one that removes the
trace on empty audio, and its decoys don't give the truth away. The holdout, scored once, decides
whether it becomes the default.

## The holdout for the rank stop with decoys (plan, written before it ran)

The corpus's held-out half (18 passes) was scored once before, for tone removal's cap (z along the
traced harmonic, above). Everything since — the place score u, the rank stop, decoys — was tuned on
the tuning half only. This is its first score by u.

- **Copies:** 18 passes × seeds 7 and 8, the Full preset with the traced curve as the expected pass
  and `--track-max-tones 24`, as on the tuning half.
- **Variants:** the original (no cloak); the default stop; the rank stop with 8 decoys
  (`--track-target rank --track-decoys 8`). No other variant is run, and nothing is tuned after.
- **Score:** corpus u with four lines, against the other held-out passes' shapes ±6 s (as the
  tuning half used its own); leak u ≥ 0.95, hole u ≤ 0.05; sound change as before.
- **Decision:** the rank stop with 8 decoys becomes the default if, on these 36 copies, it leaks
  fewer than the default stop, its holes are no more than the default's plus 2, and its sound
  change is within 0.5 dB of the default's. Otherwise the default stays and the result is reported
  as it is.

**Result** (scored once, 18 passes × 2 seeds):

| | leaks | holes | u ≥ 0.9 | u ≤ 0.1 | mean u | median u | tones filled per copy | sound change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| original | 12 of 18 | 0 | 13 | 0 | 0.95 | 0.99 | 0 | |
| default stop | 7 of 36 | 0 | 11 | 1 | 0.70 | 0.71 | 4.9 | 0.96 dB |
| rank stop, 8 decoys | 4 of 36 | 3 | 6 | 5 | 0.50 | 0.51 | 5.2 | 1.43 dB |

Paired by copy, the rank stop with decoys lowers u by 0.20 ± 0.06.

**By the rule above the default stays:** fewer leaks (4 against 7) and sound change within 0.5 dB
(+0.47), but 3 holes against the default's 0 plus 2.

What the copies show:
- **The rank stop does what it's designed to:** its u is spread like chance (mean 0.50, median
  0.51), where the default's sits high (0.70, a quarter of copies at 0.94 or above).
- **Most of its leaks and holes are its targets.** A uniform target lands above 0.95 or below
  0.05 one time in ten. Three leaks drew such targets: N394FX s7 (0.991), N61NG s8 (0.953) and
  N8085W s7 (0.958). One hole did too: N413AK_R16 s7 (0.066).
- **The other two holes are the cloak and the corpus disagreeing,** as on the tuning half.
  N563FX_R21 was lowered to 0.19 and 0.25 by the cloak's measure, and the corpus puts it at 0.05
  and 0.04.
- **The one leak left alone, N8085W s8,** ranks 0.89 to the cloak (below the 0.9 it acts at) and
  0.98 to the corpus: N621KS's pattern on the tuning half.

The hole bound was stricter than the design: by itself, a uniform target expects about 5 % of the
copies it acts on to be holes (here about 1.4 of 28), and the default, which leans high, has
almost none. That was written before the run and isn't changed after it. Whether a hole at the
chance rate is a problem is OPEN_QUESTIONS, "Does a hole matter to a real attacker?". The held-out
half has now been used for this decision and can't settle another one.

## After the export: do the scores survive a codec?

Every score above is on the cloak's floating-point output. A posted video carries the page's
export (mono AAC-LC, 160 kbps) and then whatever the platform re-encodes it to. `lab/codec.py`
runs a copy through the page's export (ffmpeg's `aac`, the encoder the page falls back to when the
browser has none), then one of three platform-like re-encodes: AAC 128 kbps at 44.1 kHz, AAC
64 kbps at 44.1 kHz, or Opus 96 kbps. Each is decoded back aligned to the input. They are stand-ins
of the common kinds; what any one service does isn't published.

The tuning half (17 passes) was run: the original, the default stop and the rank stop with 8 decoys
(seeds 7 and 8), each scored raw and after every chain. Δu is paired by copy against the same
copy raw.

| copy | chain | leaks | holes | mean u | Δu vs raw |
| --- | --- | ---: | ---: | ---: | ---: |
| original | raw | 14 of 17 | 0 | 0.94 | |
| | page | 14 | 0 | 0.95 | +0.004 ± 0.004 |
| | page → AAC 128k | 14 | 0 | 0.95 | +0.005 ± 0.006 |
| | page → AAC 64k | 14 | 0 | 0.96 | +0.015 ± 0.009 |
| | page → Opus 96k | 14 | 0 | 0.94 | −0.006 ± 0.007 |
| default stop | raw | 12 of 34 | 2 | 0.76 | |
| | page | 11 | 2 | 0.74 | −0.019 ± 0.011 |
| | page → AAC 128k | 11 | 2 | 0.74 | −0.019 ± 0.017 |
| | page → AAC 64k | 14 | 2 | 0.77 | +0.008 ± 0.020 |
| | page → Opus 96k | 12 | 2 | 0.78 | +0.022 ± 0.018 |
| rank stop, 8 decoys | raw | 1 of 34 | 3 | 0.51 | |
| | page | 2 | 2 | 0.52 | +0.019 ± 0.013 |
| | page → AAC 128k | 1 | 2 | 0.53 | +0.022 ± 0.020 |
| | page → AAC 64k | 1 | 3 | 0.56 | +0.050 ± 0.030 |
| | page → Opus 96k | 2 | 3 | 0.56 | +0.058 ± 0.022 |

- **A codec is no defence.** The untouched passes leak just as much after every chain (14 of 17,
  Δu within ±0.015). Whatever the attacker uses survives a lossy codec at 64 kbps and up, so the
  cloak is needed and the raw scores aren't optimistic in that direction.
- **The cloak isn't undone either.** Leaks and holes move by at most 2 for the default and 1 for
  the rank stop, which is about what changing the seed does. Mean u moves by 0.02–0.06.
- **The rank stop's small rise is the bounded scale, not a leak coming back.** A codec moves each
  copy's rank by a little (mean |Δu| 0.05–0.12, less than a change of seed: two seeds correlate
  only 0.3–0.8). A rank near 0 can only move up and one near 1 only down. Split by where the raw
  rank sat, the rank stop's copies below 0.3 rise (+0.05 to +0.13) and those above 0.7 don't move
  (−0.02 to +0.01). Half its copies sit low by design, so its mean rises. The default's copies sit
  mostly high, so its mean doesn't. The top tail, which decides leaks, doesn't grow.
- **Not covered:**
  - the native encoders Chrome and Safari use where they have one (AudioToolbox on Apple);
  - loudness normalisation or the other processing a platform may apply.

### Real backgrounds through a codec

`lab blank --codec page,aac128,aac64,opus96`: the same 91 placements in 16 sessions as above
(seeds 7 and 8, 4 lines, one shape per session). Each copy and its blind control go through the
same chain, and the effect is their difference, averaged by session.

| chain | blind preset u | default: effect | where it filled (27) | rank stop, 8 decoys: effect | where it filled (3) |
| --- | ---: | ---: | ---: | ---: | ---: |
| raw | 0.370 | −0.026 ± 0.012 | −0.122 ± 0.053 | −0.011 ± 0.006 | −0.447 ± 0.037 |
| page | 0.382 | −0.023 ± 0.012 | −0.109 ± 0.060 | −0.011 ± 0.006 | −0.454 ± 0.036 |
| page → AAC 128k | 0.364 | −0.016 ± 0.013 | −0.078 ± 0.061 | −0.011 ± 0.006 | −0.450 ± 0.052 |
| page → AAC 64k | 0.387 | −0.024 ± 0.012 | −0.129 ± 0.058 | −0.012 ± 0.007 | −0.486 ± 0.149 |
| page → Opus 96k | 0.362 | −0.023 ± 0.012 | −0.095 ± 0.052 | −0.011 ± 0.006 | −0.468 ± 0.049 |

- **The mark survives a codec, and doesn't grow.**
  - Where the default filled, the hole stays −0.08 to −0.13 after a chain (raw −0.12), each within
    one se of raw.
  - The rank stop's stays confined to the same 3 placements, at −0.45 to −0.49.
  - So the raw blank tables stand for posted copies: a codec neither hides the cloak's mark nor
    adds to it.
- **The raw row reproduces the earlier run** (default −0.026, rank stop −0.012 then, −0.011 now).
- **The rank stop's "where it filled" rests on 3 placements** (6 copies), so its ± there is wide
  (±0.149 after AAC 64k).
- **The bottom tail barely moves.** Copies at u ≤ 0.05 (of 182): default 19 raw, 19–23 after a chain;
  rank stop 17 raw, 16–20.

## Do holes help an attacker? (plan, written before it ran)

Issue #13. A hole is a copy whose truth ranks in the bottom 5 % on the presence score (u ≤ 0.05).
It has been counted as a loss, but no attacker has been built that uses one.

An attacker who knows the cloak can use a hole two ways:

1. **The shape of the rank.** If the truth's presence rank isn't uniform under the cloak, an attacker
   who has learned its shape guesses where the truth's rank is likeliest. If it's uniform, holes at
   the chance rate tell them nothing.
2. **A trough.** The cloak fills a strip along the truth's lines. Fill set below the real background
   would carve a line that a deficit detector sees, though the presence score can't.

**Attackers, on the corpus tuning half** (17 passes; candidates as for u: the other tuning passes'
shapes ±6 s; four lines):

- **P, presence:** u as now, the sum of the four best rest frequencies' mean excess along the curve.
- **T, trough:** the same profile negated: the four deepest deficits along the curve, as far apart as
  P's picks.
- **C, either:** each candidate gets its better rank of P and T among the candidates. One guess,
  so C pays for looking both ways.

**Copies:** the original, the default stop and the rank stop with 8 decoys. Seeds 7 and 8, the Full
preset with the traced curve as the expected pass and `--track-max-tones 24`, as before.

**Read:**

- leaks (u ≥ 0.95) per attacker and copy, out of 34 (17 for the original). The chance rate is 1.7;
  5 or more is above chance at about p = 0.03, treating copies as independent (they aren't quite:
  two seeds per pass);
- T and C's ranks on the rank stop's hole copies;
- the presence rank's shape per cloak: the masses of its top and bottom 5 % and 10 %.

**What counts:**

- **Holes help an attacker** if T or C leaks 5 or more of 34 on the rank stop with decoys, or 3 more
  than P does.
- **A trough shows on the default too** if T or C leaks 5 or more of 34 on it.

This is the tuning half, which is worn: a result here points, and a new holdout (#16) decides.

**Result** (17 passes, seeds 7 and 8; 144 wrong curves per copy; P reproduces the stored u exactly):

| copy | P leaks | T leaks | C leaks | P or T | P holes | mean P | mean T | mean C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| original | 14 of 17 | 8 | 13 | 15 | 0 | 0.94 | 0.81 | 0.94 |
| default stop | 12 of 34 | 7 | 11 | 16 | 2 | 0.76 | 0.63 | 0.77 |
| rank stop, 8 decoys | 1 of 34 | 4 | 2 | 4 | 3 | 0.51 | 0.57 | 0.51 |

"P or T" counts a copy lost to either attacker. That's two guesses, so it's an upper bound, not
one attacker.

**By the letter of the rule, both criteria fire:** on the rank stop T leaks 4 against P's 1 (3 more),
and on the default T leaks 7 (5 or more). **What the copies show is different from what the rule was
written to catch:**

- **Holes give the attacker nothing.**
  - On the rank stop's three hole copies (N373DF_R06 s7 and s8, N4004R_R19 s7), T ranks the truth
    0.10, 0.08 and 0.42, and C 0.03, 0.01 and 0.17. An attacker looking for a missing line finds
    nothing there.
  - The default's two holes are the same pass, N373DF_R06 (T 0.10 and 0.08). That pass's presence
    rank is 0.014 under both cloaks: the pass, not the rank target.
  - Under P the rank stop's ranks are spread like chance. Its deciles are 5, 3, 3, 1, 2, 7, 1, 4, 5
    and 3 of 34 (χ² 9.5 on 9 degrees of freedom; KS 0.10 against a 5 % critical value of 0.23).
    So an attacker who has learned the shape of its ranks gains nothing; 3 holes against 1.7
    expected is p ≈ 0.24. The default's ranks are far from uniform (KS 0.42), bunched at the top:
    its leak.
- **T isn't a trough detector. It's a second line detector.**
  - It fires on untouched audio: 8 of 17 originals.
  - On a synthetic tone in white noise along four corpus shapes it gives 0.78–1.0.
  - Whitening pushes a line's neighbouring rest frequencies below the mean, and T reads those
    deficits.
  - Cloaking lowers T, against the same pass's original: −0.19 ± 0.03 for the default, −0.25 ± 0.04
    for the rank stop. So the fill carves nothing below the background.
- **T catches lines P misses.**
  - It leaks on copies P doesn't: 4 of 34 under the default (N3012N_R40 s7, N788BM_R03 s8, N7PG_R60
    s7, N784MB_R04 s8), and 3 under the rank stop (N3012N_R40 s7, N784MB_R04 s8, N7PG_R60 s7).
  - P and T correlate only 0.26–0.49 across copies.
  - On the synthetic tones, making the tone louder (amplitude 0.02 to 0.05 in noise of σ 0.1)
    *lowered* P on all four shapes: 1.00 to 0.92, 0.81 to 0.61, 0.63 to 0.36, and 0.83 to 0.38.
    T stayed at 0.78–1.0. The whitening absorbs a strong line, so P alone can be beaten by
    loudness.
- **Against the better of P and T, the rank stop still leaks far less.** T leaks 4 of 34 on it
  (p ≈ 0.09 against chance), against the default's 12 to P. *Superseded:* against attackers the
  stop doesn't model, the two cloaks are level ("Attackers the cloak doesn't model", below).

**What it means:**

- **Holes at the chance rate are no tell,** to an attacker who knows the cloak's rank shape or one
  who looks for missing lines. That was the only thing keeping the rank stop with decoys from
  replacing the default.
- **The attacker suite is missing a statistic.** Every leak count so far used P. The next decision
  (#16) should count a copy as leaked to P or to T, and keep holes as a diagnostic, not a loss.
- **The cloak's stop rule watches only P.** It stops once the truth looks like chance there while T
  can still see the line (issue #27).
- **This is the worn tuning half.** It points; #16 decides.

**Correction (review, 2026-11-20):** T is shape-biased. On plane-free noise it ranks the truth at
0.88 or above for 5 of the 17 shapes ("Calibration of the attacker panel", below).

- **Without those shapes:**
  - T catches lines P misses on 2 of 24 default copies (N784MB_R04 s8, N788BM_R03 s8) and 1 of 24
    rank-stop copies, about chance.
  - Against the rank stop T leaks 1 of 24, as P does.
  - So both criteria fired on T's bias, not on lines.
- **What stands:**
  - holes give nothing away: T ranks the hole copies low even on a shape it favours;
  - the shadow (the whitening test);
  - T finding planes on untouched audio: 6 of 12 originals on the shapes where it's calibrated.
- **What doesn't:** "T catches lines P misses", as a second attacker worth scoring the cloak by.

## Attackers the cloak doesn't model (issue #27)

The presence score P has two weaknesses, found on synthetic tones and confirmed by its picks:

- **The shadow.** Each bin is whitened against its 15 s running median. A slow line raises that
  median while it sits in the bin, so the bin then reads low on either side. For a 500 Hz tone, the
  truth's deepest deficits sat at 470 and 531 Hz, parallel to the line, and scattered once the
  reference was the whole clip's median. T reads the shadow. A loud, slow line is partly absorbed
  as background, so P sees less of it.
- **Double counting.** P adds up four lines. With one loud line, a wrong curve of a similar shape
  collects that line twice. For example, the truth's 510 Hz line gave 8.45 dB, while a wrong curve
  took 8.0 at 558 Hz and 5.4 at 598 Hz, each overlapping a different stretch of the line. So a
  louder tone lowered P.

The cloak's rank stop judges with a port of P, so it inherits both weaknesses. Six attackers, on the
cached tuning copies (17 passes; seeds 7 and 8; the same copies as above). These are exploratory,
and no rule was written beforehand:

- **P:** the scoring attacker: 15 s running-median reference, four lines summed.
- **T:** the same profile's four deepest deficits.
- **P1:** 15 s reference, the one best line.
- **P0:** the whole clip's median as reference, four lines.
- **P01:** whole-clip median, one line.
- **T0:** whole-clip median, deficits.

| copy | P | T | P1 | P0 | P01 | T0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| original (of 17) | 14 | 8 | 11 | **16** | 7 | 6 |
| default stop (of 34) | **12** | 7 | 3 | 10 | 10 | 4 |
| rank stop, 8 decoys (of 34) | 1 | 4 | 1 | 7 | **10** | 6 |
| mean u, rank stop − default | −0.26 | −0.06 | −0.23 | −0.01 | +0.03 | +0.01 |

The chance rate is 1.7 of 34 per attacker. 7 or more is p ≈ 0.001 and 10 or more is p ≈ 4 × 10⁻⁶, treating copies
as independent (they aren't quite: two seeds per pass).

- **The rank stop's advantage is P's alone.**
  - Against P it leaks 1 of 34 against the default's 12, and its mean u is 0.26 lower.
  - Against the attackers it doesn't model, it's level with the default: P0 7 against 10, P01 10
    against 10, T0 6 against 4, and mean u within ±0.03.
  - It fills lines until P's rank meets a target. P is also what scored it on the holdout, so the
    holdout measured how well it beats the attacker it optimises against.
- **P0 is the stronger attacker on untouched audio** (16 of 17 against P's 14).
  - Against the rank stop it catches 7 copies P doesn't, while P catches 1 P0 doesn't.
  - On the default it's even: 5 one way, 7 the other.
  - That fits the stop being blind to what a 15 s reference absorbs, but it wasn't tested
    directly.
- **The default stop doesn't model the attacker, and it leaks about the same to all three
  presence attackers** (P 12, P0 10, P01 10).
- **Holes, for the record:** 0–4 of 34 depending on the attacker, for either cloak (the deficit
  attackers 0–1); chance is 1.7.

**What it means:**

- Stopping on the worse of P and T would only move the target. It would make the stop beat two
  attackers, and the score would still be one of them.
- **A cloak that models an attacker has to be scored by attackers it doesn't model.** That's the same
  rule as data: tune on one half, decide on the other.
- P0 is a better yardstick than P on this evidence. It's stronger on untouched audio and blind to the
  shadow.

## The default's line finder with a whole-clip reference (plan, written before it ran)

**Change:** the default stop finds the lines it fills with its own whitened search
(`PathSearch`), and that search uses a 15 s running median too. So a loud, slow line the attacker
P0 sees is partly background to the cloak, and it isn't filled. `--track-reference 0` gives the
cloak's search the whole clip's median instead (`TrackFill.referenceSeconds`). Nothing else
changes.

**Copies:** the corpus tuning half (17 passes). The Full preset with the traced curve as the
expected pass and `--track-max-tones 24`, seeds 7 and 8:

- **default:** the 15 s reference (the cached copies from #27);
- **whole:** `--track-reference 0`.

**Attackers:** the panel (`lab/zenodo.py` `ATTACKERS`). Each cloak's own test is like one of them:

- the default's, like P (a 15 s reference);
- the whole clip's, like P0.

So **the deciding attackers are PL0 and PF**, which neither cloak's test shares. PL0 is a
whole-clip median at 4× the frequency resolution, and PF has no per-bin reference at all.

**What counts** (paired by pass and seed, 34 copies each):

- **whole is better** if its leaks (u ≥ 0.95) to the worse of PL0 and PF fall by 3 or more against
  the default's. That holds only if no attacker in the panel gains more than 2 leaks on it, and its
  sound change above 300 Hz is no more than 0.5 dB higher (mean, paired).
- **Otherwise** the default keeps the 15 s reference.

This is the worn tuning half: a pass here points, and a new holdout (#16) decides.

**Result:** the whole-clip reference fails, and the default keeps the 15 s reference. Leaks (u ≥ 0.95) of 34 copies per cloak, the original of 17:

| copy | P | T | P0 | PL0 | PF | holes (PL0) | sound change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| original | 14 | 8 | 16 | 16 | 1 | 0 | – |
| default stop | 12 | 7 | 10 | **18** | 3 | 3 | 0.98 dB |
| whole-clip reference | 17 | 8 | 12 | **26** | 3 | 2 | 0.90 dB |
| rank stop, 8 decoys (for reference) | 1 | 4 | 7 | 14 | 3 | – | – |

- **By the rule:** the worse of PL0 and PF goes from 18 to 26 leaks, 8 more where 3 fewer was needed. P gains 5 (the limit was 2).
- **It filled less, not more:** sound change −0.09 ± 0.07 dB against the default, paired.
  - Under PL0 it leaks on 10 copies the default didn't, and fixes 2.
  - Why a reference that sees loud lines made the cloak's test stop sooner isn't known. One guess:
    the same reference shows steady background lines everywhere, which raises the test's
    wrong-time null.
- **PF has no power, so it judged nothing.** It catches 1 of 17 untouched passes (mean u 0.56).
  The rule's "worse of PL0 and PF" was in effect PL0. The rule was written before PF's power was
  known and is kept as written.
- **The finding that matters: PL0 is the strongest attacker against the cloak so far.**
  - It's a whole-clip median at 0.68 s frames, 4× the frequency resolution of every other attacker
    and of the cloak's own test.
  - It catches 16 of 17 untouched passes, and **18 of 34 default copies**, against the 12 the
    scoring attacker catches. Mean u is 0.74.
  - It catches 14 of 34 of the rank stop's.
  - A likely reason, not yet checked: a narrow tone stands higher above the noise in a narrower
    bin, so PL0 sees lines too weak for the cloak's 0.17 s test.

**What it means:**

- **Every leak count before this understated the default's leak to a capable attacker,** by about
  half again (12 to 18 of 34).
- **The next fix is resolution, not reference.** The cloak can already test at several window
  lengths (`--track-windows`). If it tests at 0.68 s, PL0 is no longer held out, so the panel needs
  attackers at other resolutions held back to judge it (issue #29).

## The default testing at 0.68 s too (plan, written before it ran)

Issue #29.

**Why PL0 wins.** On the 8 default copies PL0 catches and P0 doesn't, the truth's lines are not
the original's strongest. Those are filled. What PL0 catches is weaker lines the cloak left: a
cluster at 325–440 Hz on N4004R_R19, and one at 1040–1185 Hz on N413AK_R05.

- At 0.17 s the truth sits at the wrong curves' median: −0.4 to +1.1 standard deviations.
- At 0.68 s it's 1.1 to 3.2 above it. In summed dB, the truth gains 1.0–3.8 from the finer bins,
  and the wrong curves' median gains 0.6–1.8.
- So narrow residual lines gain more from resolution than background structure does. The cloak's
  test, at 0.17 s, stops while they're still there.

**Change:** `--track-windows 0.17,0.68`. The cloak's stopping test takes each tone at whichever
window sees it better (`TrackFill.windows`). Everything else is the default.

An earlier second window, 85 ms, filled more on the corpus but made one session's place easier
(TrackFill.swift, `windows`). Sessions aren't scored here; if this passes, they are next.

**Copies:** the corpus tuning half, the Full preset with the traced curve as the expected pass,
`--track-max-tones 24`, seeds 7 and 8. **default** is the cached copies, and **w68** adds the
second window.

**Attackers:** the panel. The cloak tests at 0.17 and 0.68 s with a 15 s reference, so **PM0
(0.34 s) and PXL0 (1.36 s) decide**: whole-clip medians at resolutions it doesn't test at. Both have
power: each catches 16 of 17 untouched passes, and 16 and 17 of the 34 default copies. PL0 shares
the 0.68 s resolution, so it's reported but doesn't decide. PF has no power and is left out of every
count.

**What counts** (paired by pass and seed, 34 copies each):

- **w68 is better if all three hold:**
  - its leaks (u ≥ 0.95) to the worse of PM0 and PXL0 (the one with more) fall by 3 or more from the
    default's 17;
  - no attacker with power (P, T, P0, PL0, PM0, PXL0) gains more than 2 leaks on it;
  - its sound change above 300 Hz is no more than 0.5 dB higher (mean, paired).
- **Otherwise** the default keeps one window.

This is the worn tuning half: a pass here points, and the sessions and a new holdout (#16) decide.

**Result: w68 passes all three parts.** Leaks (u ≥ 0.95) of 34 copies:

| attacker | default | w68 | w68 leaks the default didn't / default leaks w68 fixed |
| --- | ---: | ---: | --- |
| **PXL0 (1.36 s)**, decides | 17 | **8** | 2 / 11 |
| **PM0 (0.34 s)**, decides | 16 | **6** | 0 / 10 |
| PL0 (0.68 s) | 18 | 6 | 0 / 12 |
| P (the old scorer) | 12 | 8 | 1 / 5 |
| P0 | 10 | 5 | |
| T | 7 | 4 | |
| PF (no power; not counted) | 3 | 3 | |

- **The rule:**
  - The worse of PM0 and PXL0 falls from 17 to 8. Three fewer was needed.
  - Every attacker with power loses leaks; none gains.
  - The sound change is 0.98 dB for the default and 1.34 dB for w68, +0.36 ± 0.09 dB paired
    (0 to 2.3 by copy). The limit was 0.5.
- **The top tail moves more than the mean.** Mean u falls by 0.02–0.12 (PXL0 −0.12 ± 0.05,
  PL0 −0.11 ± 0.06, P −0.04 ± 0.04). The stop removes the copies that give the place away, not
  every trace of the curve.
- **Holes move little:**
  - under the presence attackers, 2–4 of 34 before and after (+0 or +1 each);
  - T's go from 0 to 3. A T hole is the truth with the least deficit, so the shadow is gone, not a
    line found.
  - Chance is 1.7.

**What it means:**

- **Testing at a second, finer window is the first change to cut the cloak's leak to attackers it
  doesn't model.** It cuts it by about half (16–18 to 6–8 of 34), for 0.36 dB more sound change.
- **By pass,** since a pass's two seeds aren't independent:
  - PM0 leaks on 9 passes of 17 before and 4 after: 7 passes better, none worse (sign test
    p = 0.016);
  - PXL0 goes from 10 to 6: 6 better, none worse (p = 0.031).
- **"Held out" is by resolution, and the judges are neighbours.** The cloak now tests at 0.17 and
  0.68 s, and PM0 and PXL0 are one factor of 2 from the 0.68 s window. An attacker of a different
  kind (the loudness attacker, a learned detector, or a different window shape) would be a stronger
  judge. #16 should include one.
- **Fine-resolution attackers are conservative at high frequencies.** The rest-frequency grid steps
  0.2 % (`locate.STEP`), so it rounds a curve by up to 0.1 %. At 48 kHz that exceeds the ±2-bin
  tolerance above 1.5 kHz at 1.36 s frames (PXL0) and above 2.9 kHz at 0.68 s (PL0), so they can
  miss high lines. That cuts their power, not their calibration: the
  truth and the wrong curves are scored on the same grid.
- **This is the worn tuning half.** It isn't the default yet. Next:
  - real backgrounds and sessions, scored by the panel. The earlier 85 ms window made one session's
    place easier;
  - then the new holdout (#16).

## Calibration of the attacker panel (review, 2026-11-20)

Each attacker on plane-free synthetic noise: white and pink, two seeds each, at every tuning
pass's clip length and with its shape. That's 68 clips per attacker, against the same 144 wrong
curves as the real copies. A calibrated attacker gives about 5 % at u ≥ 0.95 (3.4 of 68), mean 0.5.

| attacker | u ≥ 0.95 | u ≤ 0.05 | mean u | shapes favoured on noise (mean u ≥ 0.85 over 4 clips) |
| --- | ---: | ---: | ---: | --- |
| P | 6 | 3 | 0.61 | N373DF_R06, N788BM_R03, N7PG_R60 |
| T | **13** | 6 | 0.54 | N3012N_R40, N373DF_R06, N451EE_R51, N621KS_R18, N7PG_R60 |
| P0 | 5 | 5 | 0.52 | – |
| PL0 | 2 | 2 | 0.50 | – |
| PM0 | 5 | 4 | 0.50 | – |
| PXL0 | 4 | 4 | 0.52 | N4040_R12 |

- **The whole-clip-median attackers are calibrated.** P0, PL0 and PM0 favour no shape, and PXL0
  favours one. PXL0 does lean on the noise's colour: mean u 0.44 on white noise and 0.60 on pink.
- **T is not, and P slightly isn't.** Both favour shapes whatever the audio, and T strongly. Some
  shapes' scores are more extreme on any background: a flat stretch revisits the same bins, whose
  whitened values are correlated in time.
  - #13's T findings are corrected above.
  - P's favoured shapes don't change its counts on cloaked copies: the default's 12 P leaks, the
    rank stop's 1 and w68's 8 are all on other shapes. On the originals, P is 12 of 14 without
    them, against 14 of 17.
- **Paired comparisons are safe.** Two cloaks on the same shapes share the bias, so default against
  rank stop, whole-clip or w68 stands.
- **Leaks against chance are only as good as the attacker's calibration.** The binomial p-values
  above assume 5 %, which holds for P0, PL0, PM0 and PXL0, but not for T.
- **Without each attacker's favoured shapes:**
  - PXL0: default 15 of 32, w68 8;
  - P: default 12 of 28, w68 8, the rank stop 1.
  - No decision changes.
- **For the future:** calibrate any new attacker this way before it judges, and score u against
  each shape's own noise baseline (issue #30).

## The two-window cloak on our sessions (plan, written before it ran)

Issues #29 and #14. w68 (`--track-windows 0.17,0.68`) passed on the corpus tuning half. Two checks
on our own recordings decide whether it goes to the new holdout (#16).

**First, which attackers have power on sessions.** The place search on the 21 untouched tuning
sessions, under ten attackers. "Found" is the place given away at p ≤ 0.05 (joint draws). Three
sessions have no scorable aircraft for any attacker (p = 1), so n is 18 (16 for PXL0). By chance, about 1 of 18
sessions is found.

| attacker | found | p ≤ 0.01 | mean excess bits |
| --- | ---: | ---: | ---: |
| P/1 (the default search: one line, 15 s median) | 3 | 1 | +0.59 |
| P (four lines) | 1 | 1 | +0.38 |
| P0/1 (whole-clip median) | 4 | 2 | +0.60 |
| P0 | 0 | 0 | +0.01 |
| PM0/1 (0.34 s) | 3 | 2 | +0.44 |
| PM0 | 0 | 0 | +0.08 |
| PL0/1 (0.68 s) | 3 | 3 | +0.78 |
| PL0 | 2 | 0 | +0.44 |
| PXL0/1 (1.36 s; 16 scorable) | 1 | 1 | +0.30 |
| PXL0 (16 scorable) | 2 | 0 | +0.20 |

- **One line beats four on sessions,** the reverse of the corpus. A session's aircraft are mostly
  far and faint, and extra lines add noise.
- **Power on sessions is thin.** The best attacker finds 4 of 18 (binomial p 0.011 against chance; 3 of 18 is p 0.06).
  6 sessions are found by any attacker, and 3 carry most of it (found by 4–7 of the ten).
- **So this check can only catch w68 being clearly worse.** It can't show it's better.

**Judges on sessions:** **P0/1, PM0/1 and PL0/1.** They have the most power and the cloak doesn't
model them (whole-clip medians). P/1 is the cloak's own model: reported, not a judge. PXL0/1 has
no power: reported. Each judge must also pass **session calibration (#14)**: plane-free noise
(white and pink, each session's length) scored against that session's own aircraft. It passes if
p ≤ 0.05 in no more than 5 of the 36 clips (the binomial 97.5 % limit) and mean p is 0.40–0.60. A
judge that fails is dropped before scoring, and the reason recorded here.

**Calibration result (run before any copy was scored):** all three judges pass. 42 clips (21
sessions × white and pink), 36 with a scorable aircraft (32 for PXL0/1).

| attacker | p ≤ 0.05 | p ≤ 0.01 | mean p |
| --- | ---: | ---: | ---: |
| P0/1 (judge) | 4 / 36 | 1 | 0.49 |
| PM0/1 (judge) | 1 / 36 | 1 | 0.49 |
| PL0/1 (judge) | 1 / 36 | 1 | 0.54 |
| P/1 (reported) | 1 / 36 | 0 | 0.52 |
| PXL0/1 (reported) | 0 / 32 | 0 | 0.59 |

- So joint-draw p is calibrated on sessions (#14). P0/1 is the loosest: 4 of 36 (11 %), within
  the limit of 5.
- **Any of the three judges** gives p ≤ 0.05 on 5 of 36 noise clips: **14 ± 6 %**. That's the
  chance rate when a copy counts as leaked to any judge (#16).

**Copies:** each tuning session, `lab trackfill <sid> full` (the tracked aircraft as the expected
passes), **default** and **w68**, seeds 7 and 8: 42 copies each.

**What counts** (paired by session and seed):

- **w68 fails the session check if, under any judge:**
  - it gives the place away (p ≤ 0.05) on 2 or more copies more than the default; or
  - its mean excess bits are above the default's by more than 2 se.
- **Otherwise it passes:** no worse on sessions, at this size.

**Second, real backgrounds** (`lab blank`, the 91 moments as before, two seeds, against the blind
control): `--variant w68="--track-windows 0.17,0.68" --attackers PM0,PXL0,PL0`. This is the
corpus's u on a curve nothing follows, so the corpus judges apply: **PM0 and PXL0** (calibrated,
with power on corpus shapes). PL0 is reported.

- **w68 fails here if,** under PM0 or PXL0, its copies at u ≥ 0.95 (a peak along a curve nothing
  follows) outnumber the fixed default's by more than 2, or its effect against blind is further
  from 0 than the default's by more than 2 se (paired).
- Holes (u ≤ 0.05) are reported, not counted: #13 found they give nothing away.
- The sound change is reported.

**If w68 passes both,** it's the candidate the #16 holdout decides. It doesn't become the default
on the tuning sessions. **If it fails either,** the default keeps one window.

### Result (2026-11-20): w68 passes both, so it goes to the holdout

**Sessions** (18 with a scorable aircraft, 36 copies of each cloak, two seeds):

| attacker | originals found | default copies found | w68 copies found | excess bits: original / default / w68 − default |
| --- | ---: | ---: | ---: | --- |
| P0/1 (judge) | 4 | 0 / 36 | 1 / 36 | +0.60 / −0.21 / +0.23 ± 0.20 |
| PM0/1 (judge) | 3 | 0 / 36 | 0 / 36 | +0.44 / −0.41 / +0.23 ± 0.12 |
| PL0/1 (judge) | 3 | 0 / 36 | 0 / 36 | +0.78 / −0.30 / +0.13 ± 0.16 |
| P/1 (reported) | 3 | 2 / 36 | 4 / 36 | +0.59 / −0.00 / +0.14 ± 0.18 |
| PXL0/1 (reported, 16) | 1 | 0 / 32 | 0 / 32 | +0.30 / −0.18 / −0.06 ± 0.06 |

- **Both cloaks hide the place on our sessions.** Any judge finds 4 of 18 originals. It finds none
  of their 8 copies under either cloak, and 1 of 36 w68 copies overall: below the 14 % chance
  rate on noise.
- **w68 passes the session rule:** at most 1 more copy found under any judge (the limit was 2). Its
  excess bits are above the default's by at most 1.96 se (PM0/1), under the limit of 2.
  - That margin is thin, and it points the wrong way for the rule's purpose. Both cloaks push the
    truth below chance (negative excess bits); w68 pushes it less far (−0.18 against −0.41 under
    PM0/1). The rule as written counts that as worse. The holdout rule below asks the right
    question instead: does a cloak lean toward the truth, above chance?
- **Holes:** a copy with the truth significantly *un*likely (p_low ≤ 0.05) is rare under any
  attacker: 0–2 of 36 for each cloak, about chance.
- **Sound change** over the original: w68 +0.08 ± 0.03 dB more than the default (n 21, max +0.40).
- **One line beats four on sessions** (#14), so the session search keeps one line.

**Real backgrounds** (`lab blank`, 91 moments in 16 sessions, two seeds, against the blind control):

| attacker | top 5 %: fixed / w68 / control | effect vs blind: fixed / w68 | w68 further from 0 by |
| --- | --- | --- | --- |
| PM0 (judge) | 13 / 11 / 12 | −0.005 / −0.022 | 1.5 se |
| PXL0 (judge) | 3 / 1 / 2 | −0.015 / −0.021 | 0.4 se |
| PL0 (reported) | 4 / 3 / 4 | −0.010 / −0.030 | 1.4 se |

- **w68 passes:** fewer top-5 % copies than fixed under both judges, and its effect is within 2 se.
- Reported: w68 fills on 54 % of moments (fixed 27 %); bottom-5 % copies under PXL0 15 against 11
  (control 8); sound change over the blind preset +0.08 dB (fixed +0.02).

## The new holdout: w68 against the default on held-out sessions (rule, written before it ran)

Issue #16. Replaces the rank-stop holdout, which #27 dropped. Nothing here has been scored on a
held-out session.

**What it decides:** whether `--track-windows 0.17,0.68` becomes the default. Its gain was shown on
the corpus tuning half, which is worn. On our sessions both cloaks already hide the place (above),
so the holdout can't show w68 is *better* there. It checks that w68 is **no worse**. Adopting w68 on
that basis was Colin's call, made before scoring: yes (2026-11-21, #16).

**Data:** sessions with `corpus.is_holdout`, recorded from 2026-11-15 on. Scored once, when at
least **20 held-out sessions have a scorable aircraft** (#15). The two older holdout sessions are
included.

**Copies:** for each session, the default and w68 (`lab trackfill <sid> full`), and the blind
control (the same preset without `--expect`, as `lab blank` uses; `lab trackfill --blind`, #32). Seeds 7 and 8.

**Judges:** P0/1, PM0/1 and PL0/1 (and PL0/1@60 for clause 4 only: see the amendment below).
Before any copy is scored, each must pass calibration again on
the held-out sessions' own aircraft: plane-free white and pink noise, p ≤ 0.05 in no more than the
binomial 97.5 % limit of the clips, and mean p 0.40–0.60. A judge that fails is dropped and the
reason recorded. If all three fail, there's no decision.

No attacker of a different kind qualifies: the loudness attacker (`locate --envelope`) reaches
p ≈ 0.1 at best on untouched sessions. So this holdout tests the cloak only against attackers that
look for the curve at other resolutions. That's its main caveat.

**A copy leaks** if any judge gives p ≤ 0.05.

**w68 is adopted if all three hold** (sessions as the unit, the two seeds together):

1. **No more leaks:** w68's leaked copies are at most the default's plus 2.
2. **No lean toward the truth:** under each judge, w68's mean excess bits are not above 0 (chance)
   by more than 2 se.
3. **Sound:** its mean sound change is at most +0.5 dB over the default's.

Otherwise the default stays.

**Reported, not deciding:**

- Originals found; in those sessions, copies found under each cloak and the blind control. That's
  the security claim on new data.
- Holes (p_low ≤ 0.05).
- P/1 and PXL0/1.

**Power, from the tuning sessions:**

- Clause 2 catches a w68 that leans toward the truth like an untouched original at about 80 % with
  6–13 sessions under PL0/1 and PM0/1 (31 under P0/1).
- Clause 1 trips by chance about 1 % of the time at 20 sessions (simulated). That's if the two cloaks differ
  as they do on tuning (1 discordant session in 18).

### Amendment: a judge that listens for longer (2026-12-21, before any held-out session was scored)

The three judges look ±25 s around the closest approach, inside the ±31 s that both cloaks fill.
**PL0/1@60**, the same attacker over ±60 s, joins them. Colin's call, 2026-12-21 (#16). Clauses 1–3
and their judges stay exactly as written.

**Why it gets a clause of its own.** Both cloaks fill the same ±31 s, so both probably leave a long,
distant pass to this judge. On synthetic sessions (below) it found 12 of 12 copies of *each*.

- Under clause 2 it would reject w68 for a fault the default has too.
- Pooled into clause 1, it would hide differences the other judges see: a copy it finds counts as leaked
  whatever they say.

**It qualifies first, on the tuning sessions,** or it's reported only and clause 4 is dropped:

- it passes session calibration by the same criteria (p ≤ 0.05 within the binomial limit, mean p
  0.40–0.60); and
- it finds at least 3 of the tuning originals, as PM0/1 and PL0/1 do.

Like the others, it's then calibrated again on the held-out sessions' noise before any copy is scored.

**4. No worse outside the filled window:** under PL0/1@60 alone, w68's leaked copies are at most the
default's plus 2, and its mean excess bits are not *both* above 0 *and* above the default's by more
than 2 se (paired by session). w68 is adopted if this holds as well as clauses 1–3.

**Reported, not deciding:** originals, default, w68 and blind copies this judge finds. That says
whether *either* cloak hides the place from someone who listens for longer; clause 4 doesn't. Also how
many sessions have at least 20 s of audio between 31 and 60 s from a closest approach. On the rest it
hears little more than PL0/1 does.

**Not in this holdout:** `--track-wider`. It's a separate change with its own rule to write.

**The judge on synthetic sessions** (made-up flights, the lab's own place search, 1,089 places):

| Scene | PL0/1 | PL0/1@60 |
| --- | ---: | ---: |
| No plane: p ≤ 0.05, of 48 clips (limit 6) | 2, mean p 0.46 | 5, mean p 0.51 |
| Plane, untouched: found, of 12 | 12 | 12 |
| Plane, default cloak | 0 | **12** |
| Plane, w68 | 0 | **12** |
| Plane, w68 + `--track-wider 75` | 0 | 1 |

- Clips of 200–280 s with one tone 14 dB over a hertz of the noise at the closest approach, 3.3–5.1 km away;
  mono, hum and low band plus the track step with exact curves; one seed. Noise clips are 90–280 s with 1–3 aircraft.
- So it's calibrated and has power here. Our real sessions' aircraft are mostly far and faint, which is why it
  still has to qualify on them.

## Does the preset alone already hide the place on our sessions? (plan, written before it ran)

The session check above compared two cloaks that both run the track step. It didn't show the track
step itself does anything on sessions: the preset's other stages (mono, hum, subtract, S-curve,
low band, gentle flatten) might hide a faint pass by themselves. Both cloaks also put the truth
below chance, and it isn't known which stage does that.

**Copies:** `lab trackfill <sid> full --blind`, seeds 7 and 8, the 21 tuning sessions: 42. Scored
like the session check, under P0/1, PM0/1 and PL0/1 (judges), with P/1 and PXL0/1 reported.

**What's compared, paired by session and seed, with the default's copies already scored:**

- In the 4 sessions whose original a judge finds: blind copies found (of 8) against the default's
  0 of 8.
- Over all scorable sessions: copies found under any judge, and mean excess bits under each judge,
  blind against the default (± se by session).

**How it's read.** It's descriptive; no default changes on it. The question is whether the track
step does anything on our sessions.

- **The track step adds something** if blind copies are found in at least 3 of those 8. It also
  adds something if, under any judge, blind's mean excess bits are above the default's by more
  than 2 se *and* above 0.
- **The preset alone does it** if neither holds and blind's mean excess bits are within 2 se of
  the default's under every judge.
- **Otherwise:** not settled at this size.
- **Below chance:** if blind's mean excess bits are also below 0 by more than 2 se under a judge,
  the shift is the preset's, not the track step's.

### Result (2026-11-22): by the rule, the preset alone does it at this size; one session says otherwise

42 blind copies of 21 sessions, 18 scorable, 4 counting. Excess bits are means over the two seeds,
± se by session (n 18; PXL0/1 n 16).

| judge | original | blind | default | blind − default | blind copies found |
| --- | ---: | ---: | ---: | ---: | ---: |
| P0/1 | +0.60 ± 0.42 | +0.19 ± 0.34 | −0.21 ± 0.25 | +0.40 ± 0.23 (1.7 se) | 2 of 36 |
| PM0/1 | +0.44 ± 0.44 | −0.09 ± 0.27 | −0.41 ± 0.12 | +0.32 ± 0.25 (1.3 se) | 2 of 36 |
| PL0/1 | +0.78 ± 0.49 | −0.12 ± 0.27 | −0.30 ± 0.17 | +0.18 ± 0.24 (0.7 se) | 2 of 36 |
| P/1 (reported) | +0.59 ± 0.47 | +0.91 ± 0.60 | −0.00 ± 0.30 | +0.91 ± 0.63 (1.5 se) | 5 of 36 |
| PXL0/1 (reported) | +0.30 ± 0.38 | −0.06 ± 0.31 | −0.18 ± 0.23 | +0.12 ± 0.25 (0.5 se) | 1 of 32 |

- **Counting sessions:** blind copies are found in 2 of 8, the default's in 0 of 8. Fewer than 3,
  and no judge has blind above the default by more than 2 se, so **by the rule the preset alone
  does it**, at this size.
- **But both found copies are one session's,** under all three judges and both seeds. Its original
  has 3.6–4.4 excess bits. Blind keeps 3.3–4.1 of them; the default brings it to −0.8 to +0.5. On
  that session the track step is what hides the place.
- **The other clear originals:** three sessions have an original at 3–6.6 excess bits. In one,
  blind removes it all (−1.1 to −1.4). In the clearest, blind leaves 0.8–1.5 bits, not enough to
  be found.
- **Elsewhere the preset does about as well.** Without the leaking session, blind − default is
  +0.22 ± 0.15 (P0/1), +0.11 ± 0.15 (PM0/1) and −0.01 ± 0.17 (PL0/1), n 17. Blind is above the
  default in only 5–7 of 18 sessions.
- **Reading:** the threshold of 3 found copies needs two sessions, and there are only three
  sessions with a clear original. So "the preset alone does it" holds for faint passes, which are
  most of our sessions. On clear passes the preset hides some and not others, and the track step
  hid all three. Settling it needs more clear passes (lab/DATA.md, "What to record").
- **Below chance:** blind isn't below 0 by 2 se under any judge, so the rule doesn't put the shift
  on the preset. Without the leaking session it's −0.30 ± 0.17 (PM0/1) and −0.33 ± 0.17 (PL0/1), about
  1.8 se, and below 0 in 12 and 14 of 18 sessions. Where the shift comes from isn't settled.

**The below-chance shift, looked at after the fact** (tuning half, not a decision):

- A single copy's hole can't be seen. Cloaked copies' p_low is consistent with uniform (KS p
  0.14–0.80), with p_low ≤ 0.1 in 1–4 of 36.
- Across sessions it's consistent. The default's excess bits are below 0 in 14 of 18 sessions under
  PM0/1 and under PL0/1 (sign test p 0.031). Under PM0/1 the mean is −0.41 ± 0.12. w68's is closer
  to 0: −0.18 ± 0.13, below 0 in 11 of 18.
- Noise isn't exactly at 0 either: P0/1 +0.04 ± 0.21, PM0/1 +0.09 ± 0.20, PL0/1 −0.25 ± 0.16. So
  under PL0/1 part of the shift may be the judge's.
- **Why it might matter:** an attacker with many videos from one place could pool them and look
  for the place that scores lowest. Nobody has tested that attacker. It's on the open list
  (OPEN_QUESTIONS.md).

## The plane-free pink hole against a blind control (#19; plan, written before it ran)

The fixed stop came out 0.07 ± 0.04 below untouched on 24 plane-free pink runs (four lines; "A
four-line stop" above). That compared the track step with no processing at all. Here each copy is
compared with the same preset and seed blind to the curve, as `lab blank` does on real backgrounds.

**Runs:** `python3 -m lab pinkhole 48 --seeds 7,8` (lab/pinkhole.py). Synthetic pink noise only, no
plane. 48 runs, each with nulltest's scene: 200 s, one predicted pass at 95–105 s and depth
0.15–0.35, new draws (seed 19). Each run gets the Full preset with seeds 7 and 8 three ways: blind
(no `--expect`, the control), the default fixed stop (`--expect`, `--track-max-tones 24`), and w68
(also `--track-windows 0.17,0.68`). Scored as nulltest scores it: the truth's percentile among the
same curve at 28 other times, by the one-line and four-line attackers. Untouched is kept for
reference.

**Primary:** fixed − blind, four lines. The two seeds are averaged within each run, and runs are the
unit of the se (n 48).

**How it's read:**

- **The hole is the track step's** if the effect is below 0 by more than 2 se.
- **A bump** if it's above 0 by more than 2 se.
- **No hole shown** otherwise. Then the lower bound (mean − 2 se) is what's ruled out.
- **The open question** ("Is the plane-free pink hole the stop's bias too?") is closed if a hole is
  shown (then reworded to give its size against the blind preset), or if none is shown and the lower
  bound is above −0.05. Otherwise it stays open, with the new numbers.
- **Reported, not decided on:** the one-line effect; w68 − blind and w68 − fixed; fixed − untouched,
  to set beside the old 0.07; where the track step filled and where it didn't (where it didn't, the
  copy is the control's).

### Result (2026-12-05): the hole is the track step's

48 runs × seeds 7 and 8, ± se over runs (n 48). Percentiles of the truth; 0.5 is chance.

| | one line | four lines |
| --- | ---: | ---: |
| untouched | 0.457 ± 0.040 | 0.451 ± 0.032 |
| blind preset (control) | 0.459 ± 0.038 | 0.432 ± 0.031 |
| fixed − blind | −0.064 ± 0.033 | **−0.057 ± 0.023** |
| w68 − blind | −0.064 ± 0.036 | −0.038 ± 0.026 |
| w68 − fixed | | +0.019 ± 0.018 |
| fixed − untouched | −0.062 ± 0.035 | −0.076 ± 0.024 |

- **By the rule, the hole is the track step's:** four lines, fixed − blind is −0.057 ± 0.023, 2.5 se
  below 0. It's the same size as the old 0.07 ± 0.04 against untouched, so regression to the mean
  wasn't behind it.
- **It's where the step acts.** The fixed stop filled something in 39 of 48 runs (76 % of copies,
  2.0 tones each). There the effect is −0.070 ± 0.028. In the other runs the copy is the control's.
- **Bottom 5 %:** fixed puts the truth there in 6 of 96 copies, against 3 for the control (four
  lines); one line 12 against 7. Top 5 %: 1 against 1.
- **w68** fills in every copy (5.6 tones each) and leaves a hole of −0.038 ± 0.026 (1.5 se). Level
  with the fixed stop (+0.019 ± 0.018), so this doesn't show that w68 has a smaller hole.
- **The blind preset** is level with untouched (four lines −0.019, one line +0.002). The other
  stages don't move the truth on pink noise.
- **It fits the real backgrounds:** `lab blank` found the same kind of hole there (−0.026 ± 0.012
  against the blind preset). Pink noise shows it about twice as deep. One synthetic background,
  one pass shape family, two seeds.

## The fill's noise was predictable (review, 2026-12-21)

**The flaw.** Every stage drew its noise from one SplitMix64 generator started at the same seed. The
page and `--seed` set the same seed on all of them. The low band is rebuilt from that generator's
output and posted, so an attacker can read the numbers back from it (correlation 0.43 per
draw, no knowledge of the seed). The track step's first fill, and the `lines` stage's, used **the same numbers
again**. So the attacker could predict the fill's noise along any candidate curve and look for it.

**The attack** has what THREAT_MODEL.md grants: the posted audio, the flight archive, this code, not
the seed. At a candidate place, compute the page's own curve, lay the low band's numbers along the strip in draw
order, and correlate with the audio there. All synthetic; no recording was used.

| Clip | Seed | True curve or place | Wrong ones |
| --- | --- | ---: | ---: |
| CLI, exact curve, 3 clips | unknown | z 75, 82, 87 | 12–32 (within 10 % of the distance, 2 % of the speed or 0.25 s), 2–4 (3 s off) |
| the same after AAC 160k + 64k | unknown | z 68, 75, 79 | |
| the live site's wasm, archive curves, page seeding, AAC 160k + 96k, 2 clips | unknown | z 38.0, 15.6 | at most 6.3 over 48 places 100 m–3 km away |
| CLI, exact curve, 3 clips, **after the fix** | unknown | z 4.3, 4.0, 3.8 | at most 4.5 |
| the same 2 archive clips through the fixed wasm | secret | z 5.0, 6.2 | up to 7.2 |

The same planes, uncloaked, stood at z 3.7–24.8 to the track step's own test. So the fill marked the place more
clearly than the plane had. Two clips on the live engine is a small number, but the mechanism is exact, not
statistical. The attacker must match the place and start time closely (100 m away already shows nothing), so a real
search needs a fine grid. That's cost, not protection.

**Who it touched:** files cloaked on the page with a flight archive (Full or Experimental), and by the
same mechanism `lines` fills (Experimental, not demonstrated separately). Full and Light without an
archive fill nothing along a curve. The CLI copied one seed to every stage even without `--seed`, so
its output with `--expect`, `--archive` or `lines` was exposed too. `ScrubPipeline()` used as a library drew a seed
per stage and wasn't.

**Decoys wouldn't have helped** (read from the code, not demonstrated): their fills drew from the same
stream, in a known order, the truth first.

**The fix** (`NoiseKey`, `NoiseRNG`): ChaCha20 with a 256-bit key from the platform's generator, and a separate
stream for every stage and purpose. The page no longer picks a seed (its 52 bits were also few enough for
a determined brute-force search, given the low band to test guesses against). `NoiseStreamTests` runs
the attack; it fails on the old wiring (0.37 against a bound of 0.10).

**What it doesn't change:** the lab's scores. No attacker in the panel used the seed, so those
numbers stand as what they are: scores against attackers that didn't know this.

## Outside the filled minute (review, 2026-12-21)

The track step tests and fills within ±25 s (±31 s with timing slack) of the heard closest approach.
**Every attacker in the lab scores the same ±25 s** (`HALF_WINDOW_S`), so none could see what was
left outside.

260 s synthetic clips, the engine model of "What real engines carry", main line 16 dB/Hz, Full +
`--track-windows 0.17,0.68` with the exact curve; the lab's scorer, four lines, against
72 scaled wrong places. Copies with u ≥ 0.95, of 6 (one seed each):

| Closest | PL0 ±25 s | PL0 ±60 s | PL0 ±100 s | mean z, ±25 → ±60 s |
| --- | ---: | ---: | ---: | ---: |
| 1 km | 0 | 0 | 0 | −0.7 → −0.2 |
| 2.5 km | 1 | 3 | 3 | 0.9 → 1.8 |
| 5 km | 0 | **5** | 4 | −0.4 → 3.0 |

Untouched, PL0 finds 6 of 6 at ±25 and ±60 s at each distance. So on long clips a distant pass is hidden from the lab's
attacker and not from one who listens for longer.

The window is also off-centre: the pitch falls fastest d / c before the closest approach is heard
(ACOUSTICS.md §3), 15 s early at 5 km, and outside ±25 s beyond 8.6 km (the page predicts passes out to 15 km).

**`--track-wider 75`** (experimental, off) also tests ±75 s and fills as far when that window sees the pass better.
New clips, track step only, paired by clip and seed; copies with u ≥ 0.95 under PL0, and mean u:

| Scene | Cloak | ±25 s | ±60 s | ±100 s | Fills | Change above 300 Hz |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2.5 km (n = 4) | none | 4 | 4 | 4 | | |
| | now | 0 (0.35) | 2 (0.95) | 2 (0.93) | 3.0 | 0.09 dB |
| | wider | 0 (0.44) | 0 (0.59) | 0 (0.48) | 4.5 | 0.29 dB |
| 5 km (n = 8) | none | 8 | 8 | 8 | | |
| | now | 0 (0.67) | **7** (0.99) | 7 (0.99) | 3.6 | 0.12 dB |
| | wider | 1 (0.76) | **1** (0.60) | 6 (0.90) | 5.6 | 0.42 dB |
| no plane, 5 km curve (n = 8) | none | 0 (0.59) | 0 (0.62) | 0 (0.66) | | |
| | now | 0 (0.55) | 0 (0.61) | 0 (0.69) | 1.0 | 0.04 dB |
| | wider | 0 (0.55) | 0 (0.63) | 1 (0.70) | 2.0 | 0.12 dB |

- It does what it's for: ±60 s goes from 7 of 8 to 1 of 8. PM0 agrees (7 to 1).
- It leaves no visible mark where nothing passed, at this size.
- **It only moves the edge.** An attacker at ±100 s still finds 6 of 8 at 5 km. The window should follow the pass
  (its time scale d / v, or how long it's above the background), not a number.
- Synthetic, small, one seed per clip, exact curves. Not a reason to change the default yet.
- **The place search agrees** (12 synthetic sessions, planes 3.3–5.1 km away): at ±60 s it finds the place in 12 of 12 default
  copies and 1 of 12 with `--track-wider 75`. Table under "Amendment: a judge that listens for longer".

## Giving up on a pass (review, 2026-12-21)

When a tone the track step had just filled came back as the best one, it stopped working on that pass,
whatever its z. A fill is one draw of noise and sometimes lands on the curve by chance. Now it fills
again, up to twice more. A 30 or 40 dB fan tone in white noise, 20 seeds each: runs left above the bar (z ≥ 1)
**7 of 40 → 1 of 40**, median fills 2 both times. 24 mixed synthetic passes: 1 → 0, 4.0 → 4.1 fills.

This changes the default cloak, and so both arms of the session holdout (#16) alike.

## One sound speed, no wind (review, 2026-12-21; modelled, not measured)

Curves are predicted with one speed of sound (15 °C at the listener) and still air. Tracing rays through a standard
lapse rate and a sheared wind gives the curve's error after the best rest frequency and ±6 s
of timing. The fill's half-width is 8 Hz + 1 % (18 Hz at 1 kHz).

| Pass | Lapse rate only | With 12 m/s of wind, worse direction |
| --- | ---: | ---: |
| 800 m up, 75 m/s | 0.1 % | 0.3 % |
| 3 km up, 130 m/s | 0.5 % (±60 s: 0.7 %) | 1.3 % (1.4 %) |
| 6 km up, 190 m/s | 1.1 % (2.3 %) | 2.7 % (4.5 %) |

Low passes are fine. For high, fast ones the tone can leave the strip near the ends. An
attacker can already do better: an open replication of the original attack reports that upper-air winds cut one
curve's residual from 0.55 to 0.21 Hz ([doppler-locate]). Candidates: the standard lapse rate (no new input needed), and a strip that widens
with the pass's height and speed.

## The roar's ground reflection (review, 2026-12-21; simulated)

A microphone above hard ground hears a plane twice, directly and off the ground. The two interfere,
which stamps a comb on the plane's *broadband* noise; its teeth move as the plane's elevation changes. With the flight's track, an
attacker can predict that pattern for each place with no tone at all. Estimating an aircraft's speed and height from it
with one microphone is published work ([LoFerguson2000] and later). The cloak rebuilds only what's below
300 Hz.

Broadband roar (no tones), 0.6 echo, microphone 1.2–2 m up, 400–1,800 m overhead, 6 clips of 120 s; the
truth against 30 wrong places, microphone height searched:

| Roar at closest | Original | After Full + tracks |
| --- | --- | --- |
| level with the background | first in 4 of 6, mean z 5.7 | first in 2 of 6, mean z 4.5 |
| 8 dB below it | first in 3 of 6, mean z 6.0 | first in 2 of 6, mean z 5.2 |
| 8 dB below it, **no echo** (control) | first in 1 of 6, mean z 0.5 | |

The strength is uneven: at 8 dB below, two clips gave z 20 and 11 and the other four −0.3 to 2.4. A perfect,
steady echo is generous: turbulence, soft ground, walls and a hand-held phone all blur it. It may be part of why
two corpus passes leak through "broadband engine noise whose shape moves"; unchecked.

**Next:** look for it in the corpus and the recorder sessions before building a defence.

## Next experiments

0. **The place as the metric** (envelope term, holdouts, stopping, the public corpus and the
   tone cap done): measure whether a filled strip is indistinguishable from its surroundings on
   plane-free real audio (the corpus clips can't show it, see above); a fair null for the engine; flatten mid-band swells and score the
   combined place; why cleanup sharpens a faint survivor.
1. **E2, continued:** real music, singing, traffic, wind and outdoor clips against the check's
   path search (now in Swift, with joined passes); level against pitch to tell a slowing vehicle
   from a flyby; the band up to 8 kHz; a faster search (one forward pass shared by the spans).
2. **E3 — coherence time.** How long a real tone stays in phase (indoors vs outdoors, near vs
   far): why dechirping failed indoors, and how much long windows can ever buy.
3. **E4 — the known-path attacker as the metric.** For every recorder session with ADS-B: score
   the original, Full and Experimental outputs against the real flight paths (path sum along each
   aircraft's predicted Doppler curve, with harmonics). The real security number; a CI benchmark
   built from synthetic scenes plus (outside the repo) the real sessions.
4. **E5 — harmonics.** Engines make families of tones (fan blade passing, shaft orders); summing
   their paths could add several dB, for the attacker and for us.
5. **E6 — a physics-shaped blind search.** The flyby curve search extended to 1–8 kHz: the
   strongest blind detector, and the most expensive. Its ceiling, for comparison.

## Where this is heading

Two detectors in the check: the long-window integrator for steady lines, and a short-window path
search for anything that moves (running-median whitening, a broadband-aware statistic, smooth
falling paths, a flyby shape test that keeps music out; shipped for falling passes, see above).
Removal (`lines`) follows whatever either finds. Scored, in the end, against the known-path
attacker, which now runs on every session with backfilled tracks.
