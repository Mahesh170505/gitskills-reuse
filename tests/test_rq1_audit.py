"""Known-answer tests for src/rq1_audit.py. Run: python tests/test_rq1_audit.py"""

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from rq1_audit import build_repo_sizes, check_inputs, max_gini, scenario_counts  # noqa: E402
from rq1_concentration import gini  # noqa: E402

# skill a: in repos R1, R2, BIG; skill b: in BIG only; skill c: in R1 only
PAIRS = pd.DataFrame({"file_sha": ["a", "a", "a", "b", "c"],
                      "repo_full_name": ["R1", "R2", "BIG", "BIG", "R1"]})
COUNTS = pd.DataFrame({"file_sha": ["a", "b", "c"], "copy_count": [3, 1, 1],
                       "owner_count": [3, 1, 1], "name": ["a", "b", "c"]})


def fixture():
    con = duckdb.connect()
    con.register("pairs_df", PAIRS)
    con.register("counts_df", COUNTS)
    con.execute("CREATE TABLE p AS SELECT * FROM pairs_df")
    con.execute("CREATE TABLE c AS SELECT * FROM counts_df")
    build_repo_sizes(con)
    return con


def test_max_gini_matches_extreme_case():
    n, total = 100, 250
    extreme = [1] * (n - 1) + [total - (n - 1)]
    assert abs(max_gini(n, total) - gini(extreme)) < 1e-12
    assert max_gini(5, 5) == 0  # every skill exactly once: no inequality possible


def test_baseline_reproduces_copy_counts():
    con = fixture()
    assert check_inputs(con) == 3
    assert scenario_counts(con).tolist() == [3, 1, 1]  # ordered by file_sha: a, b, c


def test_dropping_a_repo_floors_at_one_and_keeps_every_skill():
    con = fixture()
    cc = scenario_counts(con, "SELECT 'BIG'")
    assert cc.tolist() == [2, 1, 1]  # b lived only in BIG, still counted once


def test_bulk_threshold_uses_repo_size():
    con = fixture()
    # BIG and R1 hold 2 skills each, R2 holds 1
    cc = scenario_counts(con, "SELECT repo_full_name FROM r WHERE skills >= 2")
    assert cc.tolist() == [1, 1, 1]


def test_collapse_sets_template_to_one_copy():
    con = fixture()
    assert scenario_counts(con, collapse_shas=["a"]).tolist() == [1, 1, 1]
    assert isinstance(scenario_counts(con, collapse_shas=np.array([])), np.ndarray)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"{len(tests)} tests passed")
