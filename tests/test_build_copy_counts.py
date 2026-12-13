"""Checks for the copy-count pipeline on a tiny dataset with hand-computed answers.

The fixture has the real schema and is written as both SQLite and Parquet.
Nothing in data/ or results/ is read or written.

Run from the repo root:  python tests/test_build_copy_counts.py
(also works with pytest, if it's installed)
"""

import contextlib
import csv
import io
import sqlite3
import sys
import tempfile
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import build_copy_counts as bcc  # noqa: E402

ARTIFACT_COLUMNS = {
    "repo_full_name": "TEXT", "path": "TEXT", "filename": "TEXT", "location_class": "TEXT",
    "file_sha": "TEXT", "discovered_at": "TEXT", "content": "TEXT", "content_fetched": "INTEGER",
    "frontmatter_valid": "INTEGER", "name": "TEXT", "description": "TEXT", "body_chars": "INTEGER",
    "history_fetched": "INTEGER", "composition_fetched": "INTEGER", "dedup_primary": "INTEGER",
    "first_commit_at": "TEXT", "last_commit_at": "TEXT", "commit_count": "INTEGER",
    "sibling_count": "INTEGER", "sibling_bytes": "INTEGER", "has_scripts": "INTEGER",
    "has_references": "INTEGER", "content_sha_ok": "INTEGER", "composition_truncated": "INTEGER",
    "first_commit_author": "TEXT", "first_commit_author_type": "TEXT", "first_commit_message": "TEXT",
    "last_commit_author": "TEXT", "last_commit_author_type": "TEXT", "last_commit_message": "TEXT",
}
REPO_COLUMNS = {
    "full_name": "TEXT", "owner": "TEXT", "stars": "INTEGER", "forks": "INTEGER", "is_fork": "INTEGER",
    "language": "TEXT", "license": "TEXT", "description": "TEXT", "created_at": "TEXT",
    "pushed_at": "TEXT", "metadata_fetched": "INTEGER",
}

A, B, C, D, E = (letter * 40 for letter in "abcde")

# (file_sha, repo, path, dedup_primary): 13 rows, 5 skills, 10 distinct (skill, repo) pairs
ROWS = [
    # A: copied in 4 repos from 3 owners; the representative is not the first repo by name
    (A, "ann/one", "skills/a/SKILL.md", 0),
    (A, "ann/two", "skills/a/SKILL.md", 0),
    (A, "bob/app", "skills/a/SKILL.md", 1),
    (A, "cat/kit", ".claude/skills/a/SKILL.md", 0),
    # B: 3 paths in one repo plus 1 other repo; the representative is the middle path
    (B, "ann/one", "x/SKILL.md", 0),
    (B, "ann/one", "y/SKILL.md", 1),
    (B, "ann/one", "z/SKILL.md", 0),
    (B, "bob/app", "x/SKILL.md", 0),
    # C: never copied
    (C, "dan/solo", "SKILL.md", 1),
    # D: two paths in one repo, so row_count is 2 but it was never copied to another repo
    (D, "cat/kit", "d1/SKILL.md", 0),
    (D, "cat/kit", "d2/SKILL.md", 1),
    # E: two repos of one owner
    (E, "ann/one", "e/SKILL.md", 1),
    (E, "ann/two", "e/SKILL.md", 0),
]

# Properties stored on the representative only. E's name needs CSV quoting; its listing is missing.
PROPERTIES = {
    A: dict(name="alpha", frontmatter_valid=1, has_scripts=1, has_references=0, sibling_count=3,
            composition_truncated=0),
    B: dict(name="beta", frontmatter_valid=1, has_scripts=0, has_references=1, sibling_count=2,
            composition_truncated=1),
    C: dict(name=None, frontmatter_valid=0, has_scripts=0, has_references=0, sibling_count=0,
            composition_truncated=0),
    D: dict(name="delta", frontmatter_valid=1, has_scripts=0, has_references=0, sibling_count=0,
            composition_truncated=0),
    E: dict(name='say "hi", twice', frontmatter_valid=1),
}

# Worked out by hand from ROWS, in output order (copy_count descending, then file_sha):
# file_sha: (copy_count, row_count, owner_count, rep_repo, rep_path)
EXPECTED = {
    A: (4, 4, 3, "bob/app", "skills/a/SKILL.md"),
    B: (2, 4, 2, "ann/one", "y/SKILL.md"),
    E: (2, 2, 1, "ann/one", "e/SKILL.md"),
    C: (1, 1, 1, "dan/solo", "SKILL.md"),
    D: (1, 2, 1, "cat/kit", "d2/SKILL.md"),
}


def artifact(sha, repo, path, primary):
    row = dict.fromkeys(ARTIFACT_COLUMNS)
    row.update(repo_full_name=repo, path=path, filename="SKILL.md", location_class="other", file_sha=sha,
               discovered_at="2026-07-20T00:00:00Z", content_fetched=primary, history_fetched=0,
               composition_fetched=primary, dedup_primary=primary)
    if primary:
        row.update(content="text", body_chars=4, content_sha_ok=1, **PROPERTIES[sha])
    return row


def write_fixture(folder, rows=ROWS):
    """Write the same rows as folder/fixture.db and folder/parquet/<table>/part-00000.parquet."""
    artifacts = [artifact(*r) for r in rows]
    repos = [dict.fromkeys(REPO_COLUMNS) | {"full_name": r, "owner": r.split("/")[0], "is_fork": 0,
                                            "metadata_fetched": 1} for r in sorted({r[1] for r in rows})]
    db = sqlite3.connect(folder / "fixture.db")
    con = duckdb.connect()
    for table, columns, data in (("artifacts", ARTIFACT_COLUMNS, artifacts), ("repos", REPO_COLUMNS, repos)):
        marks = ", ".join("?" * len(columns))
        values = [[row[c] for c in columns] for row in data]
        db.execute(f"CREATE TABLE {table} ({', '.join(f'{c} {t}' for c, t in columns.items())})")
        db.executemany(f"INSERT INTO {table} VALUES ({marks})", values)
        types = {"TEXT": "VARCHAR", "INTEGER": "BIGINT"}
        con.execute(f"CREATE TABLE {table} ({', '.join(f'{c} {types[t]}' for c, t in columns.items())})")
        con.executemany(f"INSERT INTO {table} VALUES ({marks})", values)
        out = folder / "parquet" / table
        out.mkdir(parents=True)
        con.execute(f"COPY {table} TO '{out / 'part-00000.parquet'}' (FORMAT parquet)")
    db.commit()
    db.close()


@contextlib.contextmanager
def workspace(rows=ROWS):
    """A temporary folder with the fixture; the pipeline prints paths relative to ROOT, so move ROOT there."""
    old_root = bcc.ROOT
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        write_fixture(folder, rows)
        bcc.ROOT = folder
        try:
            yield folder
        finally:
            bcc.ROOT = old_root


def open_source(folder, source):
    if source == "sqlite":
        return bcc.connect(db_path=folder / "fixture.db")
    return bcc.connect(parquet_dir=folder / "parquet")


def build(folder, source):
    out = folder / f"{source}.csv"
    n = bcc.build(open_source(folder, source), "sample", out)
    return n, out


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(bcc.COLUMNS))
        w.writeheader()
        w.writerows(rows)


def run_validate(folder, out, source="sqlite"):
    """Return (result of validate(), names of failed checks, full printed output)."""
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        ok = bcc.validate(open_source(folder, source), "sample", out)
    lines = text.getvalue().splitlines()
    results = [line for line in lines if line.startswith(("  PASS  ", "  FAIL  "))]
    assert len(results) == 12, f"expected 12 checks, saw {len(results)}"
    failed = {line[8:56].strip() for line in results if line.startswith("  FAIL  ")}
    return ok, failed, text.getvalue()


def validate_edited(edit):
    """Build a correct table, let edit(rows) damage it, and validate the damaged file."""
    with workspace() as folder:
        _, out = build(folder, "sqlite")
        rows = read(out)
        edit(rows)
        write(out, rows)
        ok, failed, _ = run_validate(folder, out)
        return ok, failed


def row_for(rows, sha):
    return next(r for r in rows if r["file_sha"] == sha)


# ---------------------------------------------------------------- correct output
def check_counts(source):
    with workspace() as folder:
        n, out = build(folder, source)
        rows = read(out)
    assert n == len(rows) == 5
    assert list(rows[0]) == list(bcc.COLUMNS)
    assert [r["file_sha"] for r in rows] == list(EXPECTED)  # order matters too
    for r in rows:
        got = (int(r["copy_count"]), int(r["row_count"]), int(r["owner_count"]), r["rep_repo"], r["rep_path"])
        assert got == EXPECTED[r["file_sha"]], (r["file_sha"][:4], got)


def test_counts_and_representatives_sqlite():
    check_counts("sqlite")


def test_counts_and_representatives_parquet():
    check_counts("parquet")


def test_totals():
    with workspace() as folder:
        rows = read(build(folder, "sqlite")[1])
    assert sum(int(r["copy_count"]) for r in rows) == 10  # distinct (skill, repo) pairs
    assert sum(int(r["row_count"]) for r in rows) == 13   # raw rows


def test_properties_come_from_representative():
    with workspace() as folder:
        rows = read(build(folder, "sqlite")[1])
    for r in rows:
        for col in ("name", "frontmatter_valid", "has_scripts", "has_references", "sibling_count",
                    "composition_truncated"):
            want = PROPERTIES[r["file_sha"]].get(col)
            assert r[col] == ("" if want is None else str(want)), (r["file_sha"][:4], col, r[col])
        assert r["dataset"] == "sample"


def test_sqlite_and_parquet_give_identical_files():
    with workspace() as folder:
        a, b = (build(folder, s)[1].read_bytes() for s in ("sqlite", "parquet"))
    assert a == b


def test_validate_passes_on_correct_output():
    for source in ("sqlite", "parquet"):
        with workspace() as folder:
            ok, failed, text = run_validate(folder, build(folder, source)[1], source)
        assert ok and not failed, failed
        assert "MISMATCH" not in text


# ---------------------------------------------------------------- damaged output must fail
def test_validate_fails_on_duplicated_file_sha():
    ok, failed = validate_edited(lambda rows: rows.append(dict(row_for(rows, C))))
    assert not ok and "file_sha unique" in failed


def test_validate_fails_when_row_count_below_copy_count():
    ok, failed = validate_edited(lambda rows: row_for(rows, A).update(row_count="3"))
    assert not ok and "row_count >= copy_count" in failed


def test_validate_fails_on_missing_skill():
    ok, failed = validate_edited(lambda rows: rows.remove(row_for(rows, D)))
    assert not ok and "rows = distinct file_sha in raw data" in failed


def test_validate_catches_swapped_copy_counts():
    # E and D swap copy counts: every total still adds up, so only a per-skill check can see it
    def swap(rows):
        row_for(rows, E).update(copy_count="1")
        row_for(rows, D).update(copy_count="2")

    ok, failed = validate_edited(swap)
    assert not ok and failed == {"copy_count matches independent recount"}, failed


def test_validate_fails_on_wrong_representative():
    ok, failed = validate_edited(lambda rows: row_for(rows, B).update(rep_path="x/SKILL.md"))
    assert not ok and failed == {"rep_repo/rep_path point to the dedup_primary row"}, failed


def test_validate_fails_on_wrong_dataset_label():
    ok, failed = validate_edited(lambda rows: row_for(rows, A).update(dataset="full"))
    assert not ok and failed == {"dataset label = 'sample'"}, failed


def test_validate_fails_when_raw_data_has_no_representative():
    rows = [(sha, repo, path, 0 if sha == C else primary) for sha, repo, path, primary in ROWS]
    with workspace(rows) as folder:
        ok, failed, _ = run_validate(folder, build(folder, "sqlite")[1])
    assert not ok and "every hash has a representative" in failed


if __name__ == "__main__":
    tests = [f for name, f in list(globals().items()) if name.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS  {t.__name__}")
    print(f"{len(tests)} tests passed")
