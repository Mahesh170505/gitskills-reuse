"""Download the full GitSkills Parquet mirror at a pinned revision and verify every file.

Source: the Hugging Face dataset `mvaccargiu/gitskills`, revision REVISION below. Each table in
TABLES is saved as data/full/<table>/part-*.parquet, the layout every analysis script expects.
Each file's SHA-256 is checked against the checksum Hugging Face publishes for it; a file that
already exists with the right checksum is not downloaded again.

Usage (from the repo root):
    python src/download_full.py                 # download what is missing, verify everything
    python src/download_full.py --verify-only   # verify files already on disk, download nothing

About 13.4 GB in total; `artifacts` alone is about 6.4 GB. `mining_runs` is not needed.
"""
import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_ID = "mvaccargiu/gitskills"
REVISION = "ebab17454a7c236f8f26b183567f1a126f42e3f8"
TABLES = ("artifacts", "repos", "artifact_siblings")
API = f"https://huggingface.co/api/datasets/{REPO_ID}/tree/{REVISION}/data/{{table}}"
FILE_URL = f"https://huggingface.co/datasets/{REPO_ID}/resolve/{REVISION}/{{path}}"
CHUNK = 1 << 20


def list_files(table):
    """Return [(path, size, sha256)] for one table's Parquet files at the pinned revision."""
    with urllib.request.urlopen(API.format(table=table), timeout=60) as resp:
        entries = json.load(resp)
    files = [(e["path"], e["lfs"]["size"], e["lfs"]["oid"])
             for e in entries if e.get("type") == "file" and e["path"].endswith(".parquet")]
    if not files:
        sys.exit(f"No Parquet files listed for {table} at {REVISION}")
    return sorted(files)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def download(url, dest):
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=120) as resp, open(tmp, "wb") as out:
        for block in iter(lambda: resp.read(CHUNK), b""):
            out.write(block)
    tmp.replace(dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "full")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()

    start = time.perf_counter()
    bad = fetched = total_bytes = 0
    for table in TABLES:
        files = list_files(table)
        folder = args.out / table
        folder.mkdir(parents=True, exist_ok=True)
        for path, size, oid in files:
            dest = folder / Path(path).name
            if dest.exists() and dest.stat().st_size == size and sha256(dest) == oid:
                total_bytes += size
                continue
            if args.verify_only:
                print(f"  MISSING OR WRONG  {table}/{dest.name}")
                bad += 1
                continue
            print(f"  downloading {table}/{dest.name} ({size / 1e6:,.0f} MB)", flush=True)
            download(FILE_URL.format(path=path), dest)
            fetched += 1
            if sha256(dest) != oid:
                print(f"  CHECKSUM MISMATCH {table}/{dest.name}")
                bad += 1
            else:
                total_bytes += size
        print(f"{table}: {len(files)} files listed at revision {REVISION[:7]}")
    print(f"downloaded {fetched} files; {total_bytes:,} bytes verified; {bad} problems; "
          f"{time.perf_counter() - start:.0f}s")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
