"""Run the RQ2 script with a different "widely copied" cutoff, without editing it.

src/rq2_features.py sets its cutoff to the (1 - TOP_FRACTION) quantile of copy_count, with
TOP_FRACTION fixed at 0.10. This runner imports that script, replaces TOP_FRACTION and the
output folder in memory, and calls its main(). It stops if the resulting cutoff is not the
expected one. All statistics are the RQ2 script's own.

On the full dataset, 0.10 gives copy_count >= 2 and 0.05 gives copy_count >= 3.
The RQ2 script still prints "top-10% cutoff" whatever the fraction is.

Usage (arguments after -- go to the RQ2 script):
    python src/run_rq2_cutoff.py --script <rq2 checkout>/src/rq2_features.py \
        --top-fraction 0.05 --expect-cutoff 3 --out <folder> -- \
        --dataset full --parquet-dir <repo>/data/full \
        --copy-counts <repo>/data/full/copy_counts_full.csv
"""

import argparse
import importlib.util
import sys
from pathlib import Path


def main():
    split = sys.argv.index("--") if "--" in sys.argv else len(sys.argv)
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--top-fraction", type=float, required=True)
    parser.add_argument("--expect-cutoff", type=float, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[1:split])

    spec = importlib.util.spec_from_file_location("rq2_features", args.script)
    rq2 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rq2)

    args.out.mkdir(parents=True, exist_ok=True)
    rq2.TOP_FRACTION = args.top_fraction
    rq2.RESULTS = args.out
    original = rq2.label_groups

    def checked(df):
        out, cutoff = original(df)
        if cutoff != args.expect_cutoff:
            sys.exit(f"Cutoff is {cutoff:g}, expected {args.expect_cutoff:g}; nothing written")
        return out, cutoff

    rq2.label_groups = checked
    sys.argv = [str(args.script)] + sys.argv[split + 1:]
    rq2.main()


if __name__ == "__main__":
    main()
