"""The plane-free pink hole against a blind control (#19; OPEN_QUESTIONS.md, "Is the plane-free pink
hole the stop's bias too?").

`lab.nulltest` found the fixed stop 0.07 ± 0.04 lower than untouched on 24 plane-free pink runs.
That compared the track step with no processing at all. Here every copy is measured against the
same preset and seed blind to the curve (no --expect), as `lab blank` does on real backgrounds, so
the difference is the track step's own mark.

Each run: synthetic pink noise (nothing real), one predicted pass at a random time and depth
(nulltest's draws), scored as nulltest scores it (the truth's percentile among the same curve at 28
other times; 1 and 4 lines). Variants: the Full preset blind (the control), with the track step
(the default fixed stop), and with w68 (`--track-windows 0.17,0.68`). Untouched is kept for
reference only.

    python3 -m lab pinkhole [runs] [--seeds 7,8]
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from . import common, corpus, fillmark, nulltest, resume, synth

CONTROL = "blind"
VARIANTS = {
    CONTROL: None,
    "fixed": [],
    "w68": ["--track-windows", "0.17,0.68"],
}
LINES = nulltest.LINES


def draws(runs: int) -> list[tuple[int, float, float]]:
    """(run, closest-approach time, depth) per run: the same draws for every variant and seed."""
    rng = np.random.default_rng(19)
    return [(r, float(rng.uniform(95, 105)), float(rng.uniform(0.15, 0.35))) for r in range(runs)]


def trial(job: tuple) -> dict:
    """One run: each variant and seed's percentile (1 and 4 lines), tones filled and level change."""
    r, tc, depth, seeds = job
    x = nulltest.background("pink", 100 + r)
    sr = synth.SR
    out = {"run": r, "untouched": {str(k): v for k, v in nulltest.percentile(x, sr, tc, depth, "pink").items()}}
    grid = np.arange(-60.0, nulltest.SECONDS + 60.0, 0.1)
    exp = [{"times": np.round(grid, 3).tolist(),
            "factors": np.round(fillmark.factor(grid, tc, depth), 7).tolist(), "closest": tc}]
    with tempfile.TemporaryDirectory() as tmp:
        src, dst, ef = Path(tmp) / "in.wav", Path(tmp) / "out.wav", Path(tmp) / "e.json"
        sf.write(src, x, sr, subtype="FLOAT")
        ef.write_text(json.dumps(exp))
        controls = {}
        for name, extra in VARIANTS.items():
            for seed in seeds:
                track = [] if extra is None else ["--expect", str(ef), "--track-max-tones", "24", *extra]
                p = subprocess.run(common.scrub_command(common.RELEASE_CLI, src, dst, "full", seed, track),
                                   check=True, capture_output=True, text=True)
                y, _ = sf.read(dst)
                y = y if y.ndim == 1 else y[:, 0]
                m = re.search(r"filled (\d+) tone", p.stdout + p.stderr)
                if extra is None:
                    controls[seed] = y
                same = extra is not None and np.array_equal(y, controls[seed])
                row = (dict(out[f"{CONTROL}-s{seed}"]) if same else
                       {str(k): v for k, v in nulltest.percentile(y, sr, tc, depth, "pink").items()})
                row["filled"] = int(m.group(1)) if m else 0
                row["same_as_control"] = bool(same)
                row["change_db"] = float(10 * np.log10(np.mean((y - x) ** 2) / np.mean(x ** 2) + 1e-30))
                out[f"{name}-s{seed}"] = row
    return out


def mean_se(v: np.ndarray) -> tuple[float, float, int]:
    v = v[np.isfinite(v)]
    return (float(v.mean()) if len(v) else np.nan,
            float(v.std(ddof=1) / np.sqrt(len(v))) if len(v) > 1 else np.nan, len(v))


def summarize(rows: list[dict], seeds: list[int]) -> str:
    """Each variant against the blind control, per run (seeds averaged within a run, so runs are the
    unit of the standard error). Also where the track step filled and where it didn't (there the
    copy is the control's, so the effect is 0 by construction), and against untouched for
    comparison with nulltest's 24 runs."""
    lines = [f"{len(rows)} plane-free pink runs × seeds {seeds}; each variant against the Full preset blind to the curve"]
    for L in map(str, LINES):
        c = np.array([np.mean([r[f"{CONTROL}-s{s}"][L] for s in seeds]) for r in rows], float)
        b = np.array([r["untouched"][L] for r in rows], float)
        mc, ec, _ = mean_se(c)
        mb, eb, _ = mean_se(b)
        lines.append(f"  {L} line(s): untouched {mb:.3f} ± {eb:.3f}, blind preset {mc:.3f} ± {ec:.3f}")
        for name in [v for v in VARIANTS if v != CONTROL]:
            a = np.array([np.mean([r[f"{name}-s{s}"][L] for s in seeds]) for r in rows], float)
            filled = np.array([any(r[f"{name}-s{s}"]["filled"] > 0 for s in seeds) for r in rows])
            m, e, n = mean_se(a - c)
            mf, ef, nf = mean_se((a - c)[filled])
            mu, eu, _ = mean_se(a - b)
            every = np.array([r[f"{name}-s{s}"][L] for r in rows for s in seeds], float)
            ctrl = np.array([r[f"{CONTROL}-s{s}"][L] for r in rows for s in seeds], float)
            lines.append(f"    {name}: effect {m:+.3f} ± {e:.3f} (n {n}); where it filled ({nf}) {mf:+.3f} ± {ef:.3f}; "
                         f"against untouched {mu:+.3f} ± {eu:.3f}; bottom 5 % {int((every <= 0.05).sum())} "
                         f"(control {int((ctrl <= 0.05).sum())}), top 5 % {int((every >= 0.95).sum())} "
                         f"(control {int((ctrl >= 0.95).sum())}) of {len(every)}")
    for name in [v for v in VARIANTS if v != CONTROL]:
        f = np.array([r[f"{name}-s{s}"]["filled"] for r in rows for s in seeds])
        lines.append(f"  {name}: tones filled per copy {f.mean():.1f} (filled in {np.mean(f > 0):.0%})")
    a = np.array([np.mean([r[f"w68-s{s}"]["4"] - r[f"fixed-s{s}"]["4"] for s in seeds]) for r in rows], float)
    m, e, n = mean_se(a)
    lines.append(f"  w68 against fixed, 4 lines: {m:+.3f} ± {e:.3f}")
    return "\n".join(lines)


def main(argv: list[str]) -> None:
    seeds = [7, 8]
    if "--seeds" in argv:
        i = argv.index("--seeds")
        seeds = [int(s) for s in argv[i + 1].split(",")]
        argv = argv[:i] + argv[i + 2:]
    runs = int(argv[0]) if argv else 48
    if not common.RELEASE_CLI.exists():
        raise SystemExit("needs the CLI: swift build -c release --product octave-camo")
    jobs = [(r, tc, d, seeds) for r, tc, d in draws(runs)]
    path = corpus.DATA / "results" / f"pinkhole-{runs}-{'-'.join(map(str, seeds))}.jsonl"
    rows = resume.run(trial, jobs, path, log=lambda s: print(s, flush=True))
    print(summarize(rows, seeds))
