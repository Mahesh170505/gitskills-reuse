"""Rebuild every table, figure and log in results/ from the raw data, in order.

Each step runs one script of this repo as a separate process, from the repo root, and the run
stops at the first step that fails. Outputs overwrite the committed ones, so after a run
`git status` shows any result that did not reproduce.

    python src/run_all.py --dataset sample      # about 2 minutes; needs data/sample/
    python src/run_all.py --dataset full        # needs data/full/ (see src/download_full.py)
    python src/run_all.py --dataset full --download
    python src/run_all.py --dataset full --readability-fraction 0.1   # faster RQ2, see below
    python src/run_all.py --list                # print the steps without running them

Full-data notes:
- RQ2 scores readability for every skill by default (--readability-fraction 1), which takes
  about an hour. A fraction below 1 keeps the skills with the lowest content hashes, which is
  not a random sample of the full data (results/full/sample_skew_check.txt).
- Large intermediate files stay in data/full/ (git-ignored): copy_counts_full.csv(.gz),
  skill_repo_pairs_full.csv.gz. RQ3's per-skill labels (113 MB) are written to results/full/rq3/
  but git-ignored.
- The last full step needs the sample database too, so run the sample first.

Run times are printed and saved in data/logs/run_all_<dataset>.log (not committed).
"""
import argparse
import gzip
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
SAMPLE_DB = "data/sample/agent_skills_sample.db"
FULL = "data/full"
CC_FULL = f"{FULL}/copy_counts_full.csv"


def tests():
    return [(f"unit tests: {p.stem}", [PY, str(p.relative_to(ROOT))], None)
            for p in sorted((ROOT / "tests").glob("test_*.py"))]


def sample_steps():
    return tests() + [
        ("copy-count table (sample)", [PY, "src/build_copy_counts.py", "--dataset", "sample"], None),
        ("validation log (sample)", [PY, "src/build_copy_counts.py", "--dataset", "sample",
                                     "--validate-only"], "results/validation_log_sample.txt"),
        ("duplication share (sample)", [PY, "src/duplication_share.py", "--dataset", "sample"], None),
        ("RQ1 concentration (sample)", [PY, "src/rq1_concentration.py"], None),
        ("RQ2 skill properties (sample)", [PY, "src/rq2_features.py", "--min-copies", "2", "3"], None),
        ("RQ3 bundled scripts (sample)", [PY, "src/rq3_scripts.py", "--label", "sample"], None),
    ]


def full_steps(fraction, download):
    steps = [("download and verify Parquet", [PY, "src/download_full.py"], None)] if download else [
        ("verify Parquet checksums", [PY, "src/download_full.py", "--verify-only"], None)]
    return steps + tests() + [
        ("copy-count table (full)", [PY, "src/build_copy_counts.py", "--dataset", "full",
                                     "--parquet-dir", FULL, "--out", CC_FULL], None),
        ("validation log (full)", [PY, "src/build_copy_counts.py", "--dataset", "full",
                                   "--parquet-dir", FULL, "--out", CC_FULL, "--validate-only"],
         "results/validation_log_full.txt"),
        ("gzip copy-count table", "gzip", None),
        ("skill-repo pairs (full)", [PY, "src/export_skill_repo_pairs.py"], None),
        ("duplication share (full)", [PY, "src/duplication_share.py", "--dataset", "full",
                                      "--input", CC_FULL, "--reps", "1000"], None),
        ("move duplication share", "move_dup", None),
        ("RQ1 concentration (full)", [PY, "src/rq1_concentration.py", "--dataset", "full",
                                      "--input", f"{CC_FULL}.gz"], None),
        ("RQ1 audit (full)", [PY, "src/rq1_audit.py"], None),
        ("RQ2 skill properties (full)", [PY, "src/rq2_features.py", "--dataset", "full",
                                         "--parquet-dir", FULL, "--copy-counts", CC_FULL,
                                         "--min-copies", "2", "3", "--readability-fraction",
                                         str(fraction), "--out-dir", "results/full/rq2"], None),
        ("RQ3 bundled scripts (full)", [PY, "src/rq3_scripts.py", "--label", "full",
                                        "--parquet-dir", FULL, "--out", "results/full/rq3"], None),
        ("RQ3 top-30 coding (full)", [PY, "src/rq3_kappa.py", "--single-coder"], None),
        ("sample skew check", [PY, "src/check_sample_skew.py"], None),
        ("data-notes numbers", [PY, "src/full_data_notes_queries.py"], None),
    ]


def builtin(name):
    """The few steps that are file operations rather than scripts."""
    if name == "gzip":
        # mtime=0 and no file name in the header, so the same CSV always gives the same bytes.
        with open(ROOT / CC_FULL, "rb") as src, open(ROOT / f"{CC_FULL}.gz", "wb") as raw, \
                gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
    elif name == "move_dup":
        (ROOT / "results/duplication_share_full.txt").replace(ROOT / "results/full/duplication_share_full.txt")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", choices=["sample", "full"], default="sample")
    parser.add_argument("--readability-fraction", type=float, default=1.0)
    parser.add_argument("--download", action="store_true", help="full: download missing Parquet files")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()

    steps = sample_steps() if args.dataset == "sample" else full_steps(args.readability_fraction, args.download)
    if args.list:
        for i, (name, cmd, out) in enumerate(steps, 1):
            shown = cmd if isinstance(cmd, str) else " ".join(c if c != PY else "python" for c in cmd)
            print(f"{i:2}. {name}: {shown}" + (f" > {out}" if out else ""))
        return
    need = ROOT / (SAMPLE_DB if args.dataset == "sample" else f"{FULL}/artifacts")
    if not need.exists() and not args.download:
        sys.exit(f"Missing {need.relative_to(ROOT)}; see README.md (Setup) first.")

    log_path = ROOT / "data" / "logs" / f"run_all_{args.dataset}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    timings = []
    start = time.perf_counter()
    for i, (name, cmd, out) in enumerate(steps, 1):
        print(f"\n=== [{i}/{len(steps)}] {name}", flush=True)
        t0 = time.perf_counter()
        if isinstance(cmd, str):
            builtin(cmd)
            code = 0
        elif out:
            with open(ROOT / out, "w") as f:
                code = subprocess.run(cmd, cwd=ROOT, stdout=f).returncode
            print((ROOT / out).read_text(), end="")
        else:
            code = subprocess.run(cmd, cwd=ROOT).returncode
        timings.append(f"{name:40} {time.perf_counter() - t0:8.1f}s  exit {code}")
        if code != 0:
            print(f"\nSTOPPED: step {i} ({name}) exited with {code}")
            break
    else:
        code = 0
    timings.append(f"{'total':40} {time.perf_counter() - start:8.1f}s")
    log_path.write_text("\n".join(timings) + "\n")
    print("\n" + "\n".join(timings))
    sys.exit(code)


if __name__ == "__main__":
    main()
