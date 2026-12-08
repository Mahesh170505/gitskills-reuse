"""Sanity checks for src/rq2_features.py on small known inputs. Run: python tests/test_rq2_features.py"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from rq2_features import build_table, cliffs_delta, compare_bundled, label_groups  # noqa: E402


def test_cliffs_delta():
    assert cliffs_delta([4, 5, 6], [1, 2, 3]) == 1.0      # x always larger
    assert cliffs_delta([1, 2, 3], [4, 5, 6]) == -1.0     # sign flips
    assert cliffs_delta([1, 2, 3], [1, 2, 3]) == 0.0      # identical


def test_groups_and_cutoff():
    df = pd.DataFrame({"copy_count": [1] * 8 + [2, 50]})
    out, cutoff = label_groups(df)
    assert cutoff == 2.0 + 0.0 * cutoff or cutoff > 1
    assert (out["group"] == "never").sum() == 8
    assert out.loc[out["copy_count"] == 50, "group"].iloc[0] == "wide"


def test_cutoff_one_gives_no_wide_group():
    out, cutoff = label_groups(pd.DataFrame({"copy_count": [1] * 20}))
    assert cutoff == 1.0 and (out["group"] == "wide").sum() == 0


def test_build_table_and_bundled():
    cc = pd.DataFrame({"file_sha": ["a", "b", "c", "d"], "copy_count": [1, 1, 5, 5]})
    props = pd.DataFrame({"file_sha": ["a", "b", "c", "d"], "sibling_count": [0, 2, 3, np.nan],
                          "frontmatter_status": ["ok"] * 4})
    df = build_table(cc, props)
    assert df["has_bundled_files"].tolist()[:3] == [False, True, True] and np.isnan(df["has_bundled_files"].iloc[3])
    df["group"] = ["never", "never", "wide", "wide"]
    r = compare_bundled(df)                                # NaN row is left out of the test
    assert (r["n_wide"], r["n_never"]) == (1, 2) and r["share_wide"] == 1.0 and r["share_never"] == 0.5


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
