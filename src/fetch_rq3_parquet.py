"""Fetch only the columns RQ3 needs from the pinned Hugging Face Parquet mirror.

The full mirror is about 13 GB. RQ3 reads a few columns of `artifacts` and only the
first two characters of each bundled file (to spot a "#!" line), so this script streams
those columns into slim local Parquet files (about 340 MB) with DuckDB's httpfs reader.
File contents are cut to 2 characters and never run.

Usage (from the repo root):
    python src/fetch_rq3_parquet.py --out data/full_rq3
    python src/rq3_scripts.py --label full --parquet-dir data/full_rq3 \
        --copy-counts data/full/copy_counts_full.csv.gz --out results/full/rq3

Already-fetched files are skipped, so an interrupted run can be restarted.
"""
import argparse
import json
import os
import time
import urllib.request

import duckdb

DATASET = "mvaccargiu/gitskills"
REVISION = "ebab17454a7c236f8f26b183567f1a126f42e3f8"
API = f"https://huggingface.co/api/datasets/{DATASET}/tree/{REVISION}/data/"
URL = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/"
COLUMNS = {
    "artifacts": "file_sha, repo_full_name, path, name, composition_fetched, "
                 "composition_truncated, has_scripts, dedup_primary",
    "artifact_siblings": "repo_full_name, artifact_path, entry_name, entry_type, "
                         "substr(content, 1, 2) AS content",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join("data", "full_rq3"))
    args = ap.parse_args()
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs")
    for table, cols in COLUMNS.items():
        os.makedirs(os.path.join(args.out, table), exist_ok=True)
        with urllib.request.urlopen(API + table) as resp:
            files = sorted(f["path"] for f in json.load(resp) if f["path"].endswith(".parquet"))
        for i, path in enumerate(files, 1):
            dst = os.path.join(args.out, table, os.path.basename(path))
            if os.path.exists(dst):
                continue
            start = time.perf_counter()
            tmp = (dst + ".tmp").replace(os.sep, "/")
            con.execute(f"COPY (SELECT {cols} FROM read_parquet('{URL + path}')) "
                        f"TO '{tmp}' (FORMAT parquet)")
            os.replace(dst + ".tmp", dst)
            print(f"{table} {i}/{len(files)} ({time.perf_counter() - start:.0f}s)", flush=True)
    print("done")


if __name__ == "__main__":
    main()
