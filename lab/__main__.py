"""octave-camo lab: python3 -m lab <command> …   (run from the repo root)

  ingest <bundle.zip | session dir> …   unpack recorder sessions into $LAB_DATA and index them
  sessions                              list sessions and their nearest aircraft passes
  (the holdout sessions in corpus.HOLDOUT are refused by scoring commands unless --holdout is given)
  label <session> key=value …           correct a session's context labels (kept locally)
  backfill <session | all>              fetch aircraft positions from before the first poll (adsb.lol)
  e2 [synth|real|all|files] [x.wav …] [--wide]
                                        the E2 detector + shape test over scenes and wav files (both cores)
  cloak <session> [preset …]            cloak with the real wasm build (full, experimental, light),
                                        into $LAB_DATA/cloaked/<session>-<preset>.wav
  attack <session> [audio …]            the known-path attacker on the session (and on other
                                        audio of it, e.g. cloaked copies, aligned automatically)
  check <session> [audio …]             the page's check (the real wasm build) on the session and
                                        on other audio of it: counts and flyby passes
  fetch-corpus                          download the public corpus (Zenodo 23424278) into $LAB_DATA,
                                        md5-checked and unzipped; resumes, skips what it has
  zenodo [--holdout | --all] [--limit N] [-- scrub options for the track-removal copy]
  blank [--seeds 7,8] [--spacing 30] [--per-session 3] [--variant name="scrub options" ...] [--codec page,aac64] [--attackers P0,PM0,PXL0] [--resume file.jsonl]
        the cloak's mark on real recordings along a curve nothing follows
  pinkhole [runs] [--seeds 7,8]         the plane-free pink hole against the blind preset (#19,
                                        lab/pinkhole.py; synthetic only)
                                        the public corpus, tone removal (tuning half by default)
  calibrate [--attackers P0,PM0] [--seeds 2]   each attacker on plane-free noise: fit to judge?
  session-calibrate [--attackers P0/1,PM0/1,PL0/1] [--holdout] [--sessions a,b] [--resume file.jsonl]
                                        the judges on plane-free noise against each session's own
                                        aircraft (lab/sessionscore.py): fit to judge sessions?
  session-check <copy-tag | name=tag,tag …> [--attackers …] [--holdout] [--sessions a,b] [--resume file.jsonl]
                                        each session's original and its lab trackfill copies
                                        (e.g. default=full-tracks,full-tracks-s8) under each judge:
                                        found, holes, excess bits, paired differences
                                        (both score the tuning sessions; --holdout the held-out ones)
  locate <session> [audio …] [--envelope] [--attacker PM0]   the place-searching attacker: rank of the true position
                                        (--envelope: the loudness swell too, alone and combined)
                                        among a grid of candidates (distances and areas only)
  trackfill <session> [preset …] [--archive | --blind] [--stop Z] [--seed N]
                                        cloak with flight-track removal (the CLI's --expect, curves
                                        predicted at the true position), into
                                        $LAB_DATA/cloaked/<session>-<preset>-tracks.wav; with
                                        --archive, the page's path instead: the engine predicts the
                                        curves from adsb.lol's half-hour archive (…-archive.wav);
                                        with --blind, the same preset and seed without the track
                                        step, the control (…-blind.wav)
  bench [--synth-only] [--per N]       the curve benchmark (N clips per strength, default 16): synthetic passes in real and synthetic
                                        backgrounds; detection by strength, false alarms per hour
  ml data|train|report                  the learned curve detector: make the training set (synthetic
                                        passes in training backgrounds), train, and report it against
                                        the other detectors on the benchmark and the real recordings
  plot <session>                        spectrogram with ADS-B Doppler curves and detected paths

Data stays in $LAB_DATA (default ~/.octave-camo-lab), never in the repo. Results are saved as JSON
in $LAB_DATA/results and printed as markdown tables.
"""
from __future__ import annotations

import json
import sys
import time
from multiprocessing import Pool

import numpy as np

from . import common, corpus, detect, synth
from .common import null, save_result, whitened, with_copies

P = detect.Params()
# Windows below this z aren't fitted (they can't be detections).
MIN_Z_TO_FIT = 3.0


def run_scene(args):
    name, kind, p = args
    if kind == "synth":
        x, _ = synth.SCENES[name]()
        sr, skip = synth.SR, ()
    elif kind == "file":                       # any wav, e.g. a cloaked session; chirps from its session if named <session>-<preset>.wav
        import soundfile as sf
        from pathlib import Path
        x, sr = sf.read(name)
        x = x[:, 0] if x.ndim > 1 else x
        sid = Path(name).stem.rsplit("-", 1)[0]
        try:
            skip = tuple(json.load(open(corpus.sessions_dir() / sid / "index.json"))["chirps_s"])
        except FileNotFoundError:
            skip = ()
    else:
        idx, x, sr = corpus.load(name)
        skip = tuple(idx["chirps_s"])
    nl = null(p)
    fr, t, L = whitened(name, x, sr, p)
    wins = detect.search(fr, t, L - nl["mu"], p, skip)
    rows = []
    for w in wins:
        if not np.isfinite(w.score):
            continue
        w.z = (w.score - nl["mean"]) / nl["sd"]
        # Only a window that stands out is worth the fit (27 multi-start least squares).
        w.fit = detect.shape_test(w.path, p.win_s, dt=float(t[1] - t[0])) if w.z >= MIN_Z_TO_FIT else {"ok": False}
        rows.append({"start": w.start, "z": round(w.z, 2), "from_hz": round(float(w.path[0])), "to_hz": round(float(w.path[-1])), **w.fit})
    return name, kind, rows


def cmd_e2(which: str, wide: bool, files: list[str] = ()):
    p = detect.Params(band=(600.0, 8000.0)) if wide else P
    jobs = []
    if which in ("synth", "all"):
        jobs += [(n, "synth", p) for n in synth.SCENES]
    if which in ("real", "all"):
        jobs += [(s, "real", p) for s in corpus.all_ids()]
    jobs += [(f, "file", p) for f in files]
    null(p)                                   # once, before the pool
    t0 = time.time()
    with Pool(2) as pool:
        results = pool.map(run_scene, jobs)
    print("| scene | windows | max z | passing the shape test | max z passing | best passing path |\n| --- | ---: | ---: | ---: | ---: | --- |")
    for name, kind, rows in results:
        passed = [r for r in rows if r.get("ok")]
        zmax = max((r["z"] for r in rows), default=float("nan"))
        bp = max(passed, key=lambda r: r["z"]) if passed else None
        label = name if kind == "synth" else _short(name) if kind == "file" else f"{name} ({_short(name)})"
        best = f"{bp['start']:.0f} s, {bp['from_hz']}→{bp['to_hz']} Hz, {bp['speed']:.0f} m/s, {bp['distance']:.0f} m" if bp else "none"
        print(f"| {label} | {len(rows)} | {zmax:.1f} | {len(passed)} | {bp['z'] if bp else float('nan'):.1f} | {best} |")
    out = corpus.DATA / "results"
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"{time.strftime('%Y%m%d-%H%M%S')}-e2{'-wide' if wide else ''}.json"
    json.dump({"params": str(p), "results": results}, open(f, "w"))
    print(f"\n{len(jobs)} scenes in {time.time() - t0:.0f} s; saved {f}")


def _short(sid: str) -> str:
    if "/" in sid:                                  # a file path
        return sid.rsplit("/", 1)[-1]
    try:
        idx = json.load(open(corpus.sessions_dir() / sid / "index.json"))
        return (idx.get("note") or "").strip()[:40] or f"{idx['duration_s']:.0f} s"
    except (FileNotFoundError, NotADirectoryError):
        return ""


def cmd_sessions():
    for sid in corpus.all_ids(holdout=True):
        idx = json.load(open(corpus.sessions_dir() / sid / "index.json"))
        ps = idx["passes"][:3]
        near = "; ".join(f"{q['type'] or '?'} {q['closest_in_audio_km']} km heard {q['heard_s']} s" for q in ps)
        ctx = idx.get("context") or {}
        what = idx['note'][:30] or ctx.get("note", "")[:30]
        marks = ", ".join(f"{m['label']}@{m['t_s']:.0f}s" for m in idx.get("markers", []))
        print(f"{sid}  {idx['duration_s']:6.1f} s  {str(idx['mode'])[-18:]:>18}  {what!r:32}  nearest: {near}" + (f"  | marks: {marks}" if marks else "") + (f"  | manifest {idx['manifest']}" if idx.get("manifest") not in (None, "no manifest") else "")
              + ("  | HOLDOUT" if corpus.is_holdout(sid) else ""))


def cmd_attack(sid: str, others: list[str]):
    idx = json.load(open(corpus.sessions_dir() / sid / "index.json"))
    p = detect.Params(band=(80.0, 4000.0), broadband_aware=True)
    audios, sr = with_copies(sid, others)
    f0s = np.arange(100, 3500, 2.0)
    print("| aircraft | closest | heard | " + " | ".join(f"z, dB ({n})" for n, _ in audios) + " |\n| --- | ---: | ---: |" + " ---: |" * len(audios))
    rows = []
    for q in idx["passes"][:6]:
        grid, fac, _ = corpus.curve(sid, q["hex"])
        factor = lambda tt, g=grid, fc=fac: np.interp(tt, g, fc, left=np.nan, right=np.nan)
        win = (max(q["heard_span_s"][0], q["heard_s"] - 25), min(q["heard_span_s"][1], q["heard_s"] + 25))
        zs = []
        for name, a in audios:
            fr, t, L = whitened(f"{sid}:{name}:attack", a, sr, p)
            zs.append(detect.known_path_z(fr, t, L - L.mean(), factor, f0s, win))
        rows.append({"hex": q["hex"], "results": dict(zip([n for n, _ in audios], zs))})
        print(f"| {q['type'] or '?'} {q['hex']} | {q['closest_in_audio_km']} km | {q['heard_s']} s | "
              + " | ".join(f"{z:.1f}, {e:+.2f} ({f0:.0f} Hz, {off:+.1f} s)" for z, e, f0, off in zs) + " |")
    save_result(f"attack-{sid}", rows)


def cmd_envelope(sid: str, others: list[str]):
    """The loudness-envelope attacker on the session's original and any cloaked copies."""
    from . import envelope
    idx = json.load(open(corpus.sessions_dir() / sid / "index.json"))
    g = corpus.geometry(sid)
    audios, sr = with_copies(sid, others)
    levels = {name: envelope.band_levels(a, sr) for name, a in audios}
    print("| aircraft | closest | heard | " + " | ".join(f"z, R² ({n})" for n, _ in audios) + " |\n| --- | ---: | ---: |" + " ---: |" * len(audios))
    rows = []
    for q in idx["passes"][:6]:
        track = g["tracks"].get(q["hex"])
        if track is None:
            continue
        res = {name: envelope.envelope_z(*levels[name], track, g["speed_of_sound"]) for name, _ in audios}
        rows.append({"hex": q["hex"], "results": {n: list(v[:2]) + [list(v[2]) if v[2] else None, v[3]] for n, v in res.items()}})
        print(f"| {q['type'] or '?'} {q['hex']} | {q['closest_in_audio_km']} km | {q['heard_s']} s | "
              + " | ".join(f"{z:.1f}, {r:.2f} ({int(b[0]) if b else '?'}–{int(b[1]) if b else '?'} Hz, {o:+.1f} s)" for z, r, b, o in res.values()) + " |")
    save_result(f"envelope-{sid}", rows)


def cmd_cloak(sid: str, presets: list[str]) -> list[str]:
    """Run web/scripts/cloak-raw.ts (the real wasm, as the page would) on the session's audio."""
    import subprocess, tempfile
    import soundfile as sf
    from pathlib import Path
    idx, x, sr = corpus.load(sid)
    out_dir = corpus.DATA / "cloaked"
    out_dir.mkdir(parents=True, exist_ok=True)
    repo = Path(__file__).resolve().parent.parent
    outs = []
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "in.f32"
        x.astype(np.float32).tofile(src)
        for preset in presets or ["full", "experimental"]:
            dst = Path(tmp) / f"{preset}.f32"
            subprocess.run(["bun", str(repo / "web/scripts/cloak-raw.ts"), str(src), str(dst), str(sr), preset], check=True, cwd=repo / "web")
            y = np.fromfile(dst, dtype=np.float32)
            f = out_dir / f"{sid}-{preset}.wav"
            sf.write(f, y, sr, subtype="FLOAT")
            outs.append(str(f))
            print(f)
    return outs


def cmd_plot(sid: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    idx, x, sr = corpus.load(sid)
    p = detect.Params(band=(80.0, 4000.0), broadband_aware=False, ref_s=0)
    fr, t, L = detect.whiten(x, sr, p)
    fig, ax = plt.subplots(figsize=(13, 6))
    ax.pcolormesh(t, fr, L, vmin=-2, vmax=12, cmap="magma", shading="auto")
    ax.set_yscale("log")
    for q in idx["passes"][:4]:
        g, fac, _ = corpus.curve(sid, q["hex"])
        for f0 in (500, 1000, 2000):
            ax.plot(g, f0 * fac, lw=0.6, alpha=0.5, label=f"{q['type']} {q['closest_in_audio_km']} km" if f0 == 1000 else None)
    for c in idx["chirps_s"]:
        ax.axvspan(c, c + 1, color="w", alpha=0.15)
    ax.set_xlim(0, idx["duration_s"]); ax.set_ylim(*p.band); ax.legend(fontsize=7, loc="upper right")
    out = corpus.DATA / "plots"
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"{sid}.png"
    plt.tight_layout(); plt.savefig(f, dpi=70)
    print(f)


def cmd_check(sid: str, others: list[str]):
    """The page's check, via web/scripts/check-raw.ts, on the session's audio and on copies of it."""
    import subprocess, tempfile
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    audios, sr = with_copies(sid, others)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, a in audios:
            src = Path(tmp) / "in.f32"
            a.astype(np.float32).tofile(src)
            out = subprocess.run(["bun", str(repo / "web/scripts/check-raw.ts"), str(src), str(sr)], check=True,
                                 cwd=repo / "web", capture_output=True, text=True).stdout
            r = json.loads(out.strip().splitlines()[-1])
            r["name"] = name
            rows.append(r)
    print("| audio | tones | doppler | flybys | hum | passes (time, Hz) | took |\n| --- | ---: | ---: | ---: | ---: | --- | ---: |")
    for r in rows:
        passes = ", ".join(f"{p['start']:.0f}–{p['end']:.0f} s {p['hi']:.0f}→{p['lo']:.0f}" for p in r["passes"]) or "—"
        print(f"| {r['name']} | {r['tones']} | {r['doppler']} | {r['flybys']} | {r['hum']} | {passes} | {r['took']:.1f} s |")
    save_result(f"check-{sid}", rows)


def cmd_locate(sid: str, others: list[str]):
    """The place-searching attacker (lab/locate.py) on the session and on copies of it."""
    from . import locate
    attacker = others[others.index("--attacker") + 1] if "--attacker" in others else None
    if attacker is not None:
        try:
            locate.attacker_spec(attacker)
        except KeyError as e:
            raise SystemExit(f"--attacker: {e}")
    files = [o for i, o in enumerate(others) if o not in ("--envelope", "--attacker") and (i == 0 or others[i - 1] != "--attacker")]
    audios, sr = with_copies(sid, files)
    t = time.time()
    rows = locate.locate(sid, audios, sr, envelope="--envelope" in others, attacker=attacker)
    print("| audio | aircraft | true point's rank (of grid) | rank bits (no-information mean, p) | p from the bottom (a hole) | best guess off by | fine best off by | area within 3 / 6 of best | truth z by aircraft |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for r in rows:
        z = ", ".join(f"{v}" for v in r["truth_z_by_aircraft"].values() if v is not None)
        print(f"| {r['name']} | {r['aircraft']} | {r['truth_rank']} of {r['points']} ({r['truth_percentile']} %) | {r['rank_bits']} ({r['null_bits_mean']}, p {r['p']}) | {r['p_low']} | "
              f"{r['best_error_m']} m | {r['fine_best_error_m']} m | {r['area_within_3_km2']} / {r['area_within_6_km2']} km² | {z} |")
    if any("envelope" in r for r in rows):
        print("\n| audio | loudness: rank, p, p from the bottom | tones + loudness: rank, p, p from the bottom | loudness z by aircraft |")
        print("| --- | ---: | ---: | --- |")
        for r in rows:
            e, b = r["envelope"], r["combined"]
            print(f"| {r['name']} | {e['rank']}, p {e['p']}, {e['p_low']} | {b['rank']}, p {b['p']}, {b['p_low']} | "
                  f"{', '.join(str(v) for v in r['envelope_z_by_aircraft'].values())} |")
    print(f"\n{time.time() - t:.0f} s")
    save_result(f"locate-{sid}" + ("-envelope" if "--envelope" in others else "") + (f"-{attacker}" if attacker else ""), rows)


def clean_curve(heard: np.ndarray, fac: np.ndarray, closest: float) -> dict:
    """A predicted curve as the engine takes it (`ExpectedPass`): physical factors only (0.5–2;
    a velocity glitch where two position sources disagree can exceed that), and times strictly
    increasing after rounding (the same glitch, a jump in range, moves the heard time back)."""
    ok = np.isfinite(heard) & np.isfinite(fac) & (fac > 0.5) & (fac < 2)
    t, f = np.round(heard[ok], 3), np.round(fac[ok], 7)
    up = t > np.maximum.accumulate(np.concatenate([[-np.inf], t[:-1]]))
    return {"times": t[up].tolist(), "factors": f[up].tolist(), "closest": round(float(closest), 3)}


def expected_passes(sid: str, max_km: float = 15.0) -> list[dict]:
    """Each aircraft's predicted Doppler factor over the audio at the recording position (audio
    times and factors only), for aircraft within `max_km` while the audio runs, two minutes either
    side of it (the engine's test moves curves up to a minute)."""
    from . import locate
    geo = corpus.geometry(sid)
    dur, out = geo["duration_s"], []
    for h, (heard, fac, tc, rmin) in locate.curves(geo, np.zeros(2)).items():
        keep = (heard >= -120) & (heard <= dur + 120)
        if rmin > max_km * 1000 or keep.sum() < 20 or not (-30 < tc < dur + 30):
            continue
        c = clean_curve(heard[keep], fac[keep], tc)
        if len(c["times"]) >= 20:
            out.append(c)
    return out


PRESET_ARGS = common.PRESET_ARGS


def trackfill_name(sid: str, preset: str, kind: str, stop: str | None, seed: str, passthrough: list[str]) -> str:
    """The copy's file name: <session>-<preset>-<tracks|archive|blind>[-stopZ][-sN][-x<flags>].wav."""
    tag = (f"-stop{stop}" if stop else "") + (f"-s{seed}" if seed != "7" else "") + (
        "-x" + "".join(f.strip("-").replace(",", "_") for f in passthrough) if passthrough else "")
    return f"{sid}-{preset}-{kind}{tag}.wav"


def cmd_trackfill(sid: str, presets: list[str]):
    """The CLI's scrub with --expect: flight-track removal on top of a preset. With --blind, the
    same preset and seed without it: the control, blind to the planes."""
    import subprocess, tempfile
    import soundfile as sf
    from pathlib import Path
    idx, x, sr = corpus.load(sid)
    cli = common.release_cli()
    out_dir = corpus.DATA / "cloaked"
    out_dir.mkdir(parents=True, exist_ok=True)
    # Anything after '--' goes to scrub as is, and names the copy ('-x' plus the flags).
    passthrough = presets[presets.index("--") + 1:] if "--" in presets else []
    presets = presets[: presets.index("--")] if "--" in presets else presets
    archive, blind = "--archive" in presets, "--blind" in presets
    opt = lambda name: presets[presets.index(name) + 1] if name in presets else None
    stop, seed = opt("--stop"), opt("--seed") or "7"
    if blind and (archive or stop or passthrough):
        raise SystemExit("--blind is the preset without the track step: it takes no --archive, --stop or scrub options")
    presets = [p for i, p in enumerate(presets) if p not in ("--archive", "--blind") and not p.startswith("--")
               and (i == 0 or presets[i - 1] not in ("--stop", "--seed"))]
    with tempfile.TemporaryDirectory() as tmp:
        src, exp = Path(tmp) / "in.wav", Path(tmp) / "expect.json"
        sf.write(src, x, sr, subtype="FLOAT")
        if blind:
            track_args, kind = [], "blind"
        elif archive:
            # The page's path: adsb.lol's half-hour archive only, curves predicted by the engine.
            files, at, start = corpus.archive_files(sid)
            track_args = ["--archive", ",".join(str(f) for f in files), "--at", at, "--start", str(start)]
            temp = (corpus.geometry(sid)["meta"].get("weather", {}).get("current", {}) or {}).get("temperature_2m")
            if temp is not None:
                track_args += ["--temp", str(temp)]
            print(f"archive: {len(files)} half-hour file(s)")
            kind = "archive"
        else:
            passes = expected_passes(sid)
            print(f"{len(passes)} expected pass(es)")
            exp.write_text(json.dumps(passes))
            track_args, kind = ["--expect", str(exp)], "tracks"
        for preset in presets or ["experimental"]:
            dst = out_dir / trackfill_name(sid, preset, kind, stop, seed, passthrough)
            extra = (["--track-stop", stop] if stop else []) + passthrough
            r = subprocess.run(common.scrub_command(cli, src, dst, preset, seed, [*track_args, *extra]),
                               capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit(f"octave-camo scrub failed:\n{r.stderr.strip().splitlines()[0] if r.stderr.strip() else r.stdout[:500]}")
            for line in (r.stdout + r.stderr).splitlines():
                if "tracks:" in line or line.startswith("archive:"):
                    print(" ", line.strip())
            print(dst)


def cmd_blank(args: list[str]):
    """lab/blank.py: the cloak's mark on real recordings along a curve nothing follows."""
    from pathlib import Path
    from . import blank, resume
    seeds = [int(s) for s in (args[args.index("--seeds") + 1] if "--seeds" in args else "7,8").split(",")]
    variants = {"fixed": []}
    chains = args[args.index("--codec") + 1].split(",") if "--codec" in args else []
    attackers = args[args.index("--attackers") + 1].split(",") if "--attackers" in args else []
    from . import locate
    for a in attackers:
        try:
            locate.attacker_spec(a)
        except KeyError as e:
            raise SystemExit(f"--attackers: {e}")
    if "--spacing" in args:
        blank.SPACING_S = float(args[args.index("--spacing") + 1])
    if "--per-session" in args:
        blank.PER_SESSION = int(args[args.index("--per-session") + 1])
    for i, a in enumerate(args):
        if a == "--variant":
            name, _, rest = args[i + 1].partition("=")
            variants[name] = rest.split()
    jobs = []
    for sid in corpus.all_ids():                       # tuning sessions only
        try:
            cs = blank.placements(sid)
        except Exception as e:                          # a session without usable tracks
            print(f"skip {sid[-6:]}: {type(e).__name__}")
            continue
        # The shape key is the session's first index, so a session's placements share one shape
        # (trial takes shapes[k % 17]). Every published blank table was made this way; the paired
        # control has the same shape, so the effects hold, over ~16 shapes rather than 91.
        k0 = len(jobs)
        jobs += [(sid, c, k0, variants, seeds, chains, attackers) for c in cs]
    print(f"{len(jobs)} placements; variants {list(variants)}; seeds {seeds}; codecs {chains}; attackers {attackers}", flush=True)
    t = time.time()
    tag = "-".join(variants)
    # Resumable: a killed run picks up where it stopped (--resume names the file; a changed job
    # list is refused, so start a new file for a new run).
    partial = Path(args[args.index("--resume") + 1]) if "--resume" in args else corpus.DATA / "results" / f"blank-{tag}.partial.jsonl"
    rows = [blank.from_json(r) for r in resume.run(blank.trial, jobs, partial)]
    print(f"({time.time() - t:.0f} s)\n{zenodo_citation()}\n{blank.summarize(rows, variants, seeds)}")
    save_result(f"blank-{tag}", rows)


def zenodo_citation() -> str:
    from . import zenodo
    return zenodo.CITATION


def cmd_calibrate(args: list[str]):
    """Each panel attacker on plane-free noise, every tuning shape (lab/zenodo.py calibrate_pass):
    which attackers are fit to judge, and which shapes each favours. Saved as results/calibration."""
    from concurrent.futures import ProcessPoolExecutor
    from . import zenodo, locate
    names = tuple(args[args.index("--attackers") + 1].split(",")) if "--attackers" in args else tuple(locate.ATTACKERS)
    seeds = int(args[args.index("--seeds") + 1]) if "--seeds" in args else 2
    for a in names:
        try:
            locate.attacker_spec(a)
        except KeyError as e:
            raise SystemExit(f"--attackers: {e}")
    ps = [p for p in zenodo.passes() if zenodo.usable(p) and zenodo.half(p["case"]) == "tune"]
    t = time.time()
    with ProcessPoolExecutor(2) as pool:
        cal = dict(zip([p["case"] for p in ps], pool.map(_calibrate_one, [(p, ps, names, seeds) for p in ps])))
    summ = zenodo.calibration_summary(cal)
    print(f"{len(ps)} shapes × {len(zenodo.CAL_KINDS) * seeds} noise clips ({time.time() - t:.0f} s)")
    print("| attacker | u >= 0.95 (limit) | u <= 0.05 | mean u | favoured shapes | judges |")
    print("| --- | ---: | ---: | ---: | --- | --- |")
    for a, s in summ.items():
        print(f"| {a} | {s['top']} of {s['clips']} ({s['top_limit']}) | {s['bottom']} | {s['mean']:.2f} | {', '.join(s['favoured']) or '-'} | {'yes' if s['judges'] else 'no'} |")
    save_result("calibration", {"per_shape": cal, "summary": summ})


def _calibrate_one(job):
    from . import zenodo, locate, detect
    locate.whitened = lambda nm, x, sr, prm: detect.whiten(x, sr, prm)   # noise: no disk cache
    p, ps, names, seeds = job
    return zenodo.calibrate_pass(p, ps, names, seeds)


def _session_args(args: list[str], cmd: str):
    """The options session-calibrate and session-check share: attackers, sessions, resume file."""
    from pathlib import Path
    from . import locate, sessionscore
    opt = lambda name: args[args.index(name) + 1] if name in args else None
    attackers = tuple(opt("--attackers").split(",")) if opt("--attackers") else sessionscore.JUDGES
    for a in attackers:
        try:
            locate.attacker_spec(a)
        except KeyError as e:
            raise SystemExit(f"--attackers: {e}")
    holdout = "--holdout" in args
    sids = sessionscore.sessions(holdout, opt("--sessions").split(",") if opt("--sessions") else None)
    if not sids:
        raise SystemExit(f"{cmd}: no {'held-out' if holdout else 'tuning'} sessions")
    tag = ("holdout" if holdout else "tune") + "-" + "_".join(attackers).replace("/", "")
    resume = Path(opt("--resume")) if opt("--resume") else None
    words = [a for i, a in enumerate(args) if not a.startswith("--")
             and (i == 0 or args[i - 1] not in ("--attackers", "--sessions", "--resume"))]
    return attackers, holdout, sids, tag, resume, words


def cmd_session_calibrate(args: list[str], workers: int = 2):
    """lab/sessionscore.py: each judge on plane-free noise, against each session's own aircraft."""
    from . import resume, sessionscore
    attackers, holdout, sids, tag, path, words = _session_args(args, "session-calibrate")
    if words:
        raise SystemExit(f"session-calibrate takes no arguments but options: {words[0]!r}")
    path = path or corpus.DATA / "results" / f"session-calibrate-{tag}.partial.jsonl"
    jobs = sessionscore.calibration_jobs(sids, attackers)
    t = time.time()
    rows = resume.run(sessionscore.calibrate_one, jobs, path, workers=workers)
    summ = sessionscore.calibration_summary(rows, attackers)
    print(f"{len(sids)} {'held-out' if holdout else 'tuning'} sessions × {len(sessionscore.KINDS)} noise kinds "
          f"({time.time() - t:.0f} s)\n{sessionscore.calibration_table(summ, attackers)}")
    save_result(f"session-calibrate-{tag}", {"rows": rows, "summary": summ})
    return summ


def cmd_session_check(args: list[str], workers: int = 2):
    """lab/sessionscore.py: each session's original and its named copies under each judge."""
    from . import resume, sessionscore
    attackers, holdout, sids, tag, path, words = _session_args(args, "session-check")
    groups = sessionscore.parse_groups(words)
    tag += "-" + "_".join(groups)
    path = path or corpus.DATA / "results" / f"session-check-{tag}.partial.jsonl"
    jobs = sessionscore.check_jobs(sids, groups, attackers)
    t = time.time()
    rows = resume.run(sessionscore.check_one, jobs, path, workers=workers)
    summ = sessionscore.check_summary(rows, groups, attackers)
    print(f"{len(sids)} {'held-out' if holdout else 'tuning'} sessions; copies {groups} ({time.time() - t:.0f} s)\n"
          f"{sessionscore.check_table(summ, groups, attackers)}")
    save_result(f"session-check-{tag}", {"rows": rows, "summary": summ, "groups": groups})
    return summ


def cmd_zenodo(args: list[str]):
    """The public 40-flight corpus as a tone-removal holdout (lab/zenodo.py). Scored once."""
    from concurrent.futures import ProcessPoolExecutor
    from . import zenodo
    ps = [p for p in zenodo.passes() if zenodo.usable(p)]
    # The tuning half by default; the held-out half only on purpose, once a change is settled.
    want = "holdout" if "--holdout" in args else "tune"
    if "--all" not in args:
        ps = [p for p in ps if zenodo.half(p["case"]) == want]
    extra = args[args.index("--") + 1:] if "--" in args else []
    if "--limit" in args:
        ps = ps[: int(args[args.index("--limit") + 1])]
    t = time.time()
    with ProcessPoolExecutor(2) as pool:
        rows = list(pool.map(zenodo.run_pass, ps, [PRESET_ARGS] * len(ps), [extra] * len(ps), [ps] * len(ps)))
    print(f"{zenodo.CITATION}\n{len(rows)} passes ({time.time() - t:.0f} s)\n")
    # u decides (THREAT_MODEL.md, "The score"): the traced curve's rank among wrong places'
    # curves, the four-line attacker; z (six wrong times) is kept as a diagnostic.
    print("| case | category | closest | u / z original | Full | Experimental | Full + perfect curve | blind check: original / Full |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |")
    nan = float("nan")
    g = lambda r, k: f"{r.get(k, {}).get('u', nan)} / {r.get(k, {}).get('z', nan)}"
    for r in rows:
        b = lambda k: (r.get(k, {}).get("blind") or {}).get("doppler")
        print(f"| {r['case']} | {r['category']} | {r['closest_m']:.0f} m | {g(r, 'original')} | {g(r, 'full')} | {g(r, 'experimental')} | {g(r, 'full+tracks')} | {b('original')} / {b('full')} |")
    for k in ("original", "full", "experimental", "full+tracks"):
        us = [r[k]["u"] for r in rows if "u" in r.get(k, {})]
        if us:
            print(f"{k}: mean u {sum(us) / len(us):.2f}, leaks (u ≥ 0.95) {sum(x >= 0.95 for x in us)}, holes (u ≤ 0.05) {sum(x <= 0.05 for x in us)} of {len(us)}")
    tag = "-".join(a.strip("-") for a in extra).replace("/", "_")
    save_result(f"zenodo-{'all' if '--all' in args else want}" + (f"-{tag}" if tag else ""), rows)


def cmd_bench(args: list[str]):
    from . import bench
    per = int(args[args.index("--per") + 1]) if "--per" in args else 16
    clips = bench.plan(per_snr=per, real="--synth-only" not in args)
    t = time.time()
    rows = bench.run(clips)
    print(bench.summarize(rows))
    print(f"\n{len(clips)} clips ({time.time() - t:.0f} s); per-clip results in $LAB_DATA/results/bench.jsonl")


def cmd_ml(args: list[str]):
    from pathlib import Path
    from . import ml
    d = corpus.DATA / "ml"
    d.mkdir(parents=True, exist_ok=True)
    model = d / "model-v1.npz"
    if args[:1] == ["data"]:
        ml.make_dataset(d / "train.npz", ml.TRAIN_SESSIONS, 2_400, 1, workers=1)
    elif args[:1] == ["train"]:
        ml.train(d / "train.npz", model, steps=1_500, crop=96, lr=3e-3)
    elif args[:1] == ["report"]:
        ml.prepare_report(Path(model))
        print(ml.report(Path(model)))
    else:
        raise SystemExit("python3 -m lab ml data|train|report")


SCORING = ("attack", "envelope", "locate", "trackfill", "check", "cloak", "plot")


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    cmd, rest = argv[0], argv[1:]
    # The holdout is scored only on purpose: --holdout, once a change is settled.
    if "--holdout" in rest and cmd in SCORING:
        rest = [a for a in rest if a != "--holdout"]
    elif cmd in SCORING and rest and corpus.is_holdout(rest[0]):
        raise SystemExit(f"{rest[0]} is in the holdout (corpus.HOLDOUT): pass --holdout to score it, "
                         "and only once the change being tested is settled")
    if cmd == "ingest":
        for b in rest:
            sid = corpus.ingest(b)
            print("ingested", sid, "(holdout: not for tuning)" if corpus.is_holdout(sid) else "(tuning)")
    elif cmd == "backfill":
        for sid in (corpus.all_ids(holdout=True) if rest[:1] == ["all"] else rest):
            print(sid, "+", corpus.backfill(sid), "positions")
    elif cmd == "label":
        idx = corpus.correct(rest[0], **dict(kv.split("=", 1) for kv in rest[1:]))
        print(idx["context"])
    elif cmd == "sessions":
        cmd_sessions()
    elif cmd == "e2":
        words = [a for a in rest if not a.startswith("--")]
        which = words[0] if words and words[0] in ("synth", "real", "all", "files") else "files"
        cmd_e2(which, "--wide" in rest, [w for w in words if w.endswith(".wav")])
    elif cmd == "cloak":
        cmd_cloak(rest[0], rest[1:])
    elif cmd == "attack":
        cmd_attack(rest[0], rest[1:])
    elif cmd == "envelope":
        cmd_envelope(rest[0], rest[1:])
    elif cmd == "ml":
        cmd_ml(rest)
    elif cmd == "fetch-corpus":
        from . import fetchcorpus, zenodo
        fetchcorpus.fetch(zenodo.ROOT)
        print(zenodo.CITATION)
    elif cmd == "zenodo":
        cmd_zenodo(rest)
    elif cmd == "calibrate":
        cmd_calibrate(rest)
    elif cmd == "blank":
        cmd_blank(rest)
    elif cmd == "pinkhole":
        from . import pinkhole
        pinkhole.main(rest)
    elif cmd == "session-calibrate":
        cmd_session_calibrate(rest)
    elif cmd == "session-check":
        cmd_session_check(rest)
    elif cmd == "bench":
        cmd_bench(rest)
    elif cmd == "trackfill":
        cmd_trackfill(rest[0], rest[1:])
    elif cmd == "locate":
        cmd_locate(rest[0], rest[1:])
    elif cmd == "check":
        cmd_check(rest[0], rest[1:])
    elif cmd == "plot":
        cmd_plot(rest[0])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
