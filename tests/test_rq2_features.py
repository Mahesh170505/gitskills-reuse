"""Sanity checks for src/rq2_features.py on small known inputs. Run: python tests/test_rq2_features.py"""
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from rq2_features import (  # noqa: E402
    build_table, clean_prose, cliffs_delta, compare_bundled, effect_label, final_table,
    flesch_score, holm_adjust, in_fraction, label_groups, looks_english, mock_table,
    split_body, text_features,
)

ENGLISH = ("Use this skill when you need to review a pull request. The reviewer should read the "
           "description and check that the tests are passing before the change is merged. "
           "If the change is large, ask the author to split it into smaller parts that are "
           "easier to read and to test.")


def test_cliffs_delta():
    assert cliffs_delta([4, 5, 6], [1, 2, 3]) == 1.0      # x always larger
    assert cliffs_delta([1, 2, 3], [4, 5, 6]) == -1.0     # sign flips
    assert cliffs_delta([1, 2, 3], [1, 2, 3]) == 0.0      # identical


def test_effect_label():
    assert [effect_label(d) for d in (0.0, -0.146, 0.2, -0.4, 0.9)] == \
        ["negligible", "negligible", "small", "medium", "large"]


def test_holm_known_values():
    # classic example: p = 0.01, 0.04, 0.03, 0.005 with m = 4
    adj = holm_adjust([0.01, 0.04, 0.03, 0.005])
    assert np.allclose(adj, [0.03, 0.06, 0.06, 0.02])
    assert np.allclose(holm_adjust([0.5, 0.9]), [1.0, 1.0])   # capped at 1


def test_groups_and_cutoff():
    df = pd.DataFrame({"copy_count": [1] * 8 + [2, 50]})
    out, cutoff = label_groups(df)
    assert cutoff > 1 and (out["group"] == "never").sum() == 8
    assert out.loc[out["copy_count"] == 50, "group"].iloc[0] == "wide"
    out, cutoff = label_groups(df, min_copies=2)             # explicit cutoff wins
    assert cutoff == 2.0 and (out["group"] == "wide").sum() == 2


def test_cutoff_one_gives_no_wide_group():
    out, cutoff = label_groups(pd.DataFrame({"copy_count": [1] * 20}))
    assert cutoff == 1.0 and (out["group"] == "wide").sum() == 0


def test_structure_counts():
    content = ("---\nname: x\ndescription: y\n---\n# Title\n\n- one\n- two\n1. three\n\n"
               "```bash\n# not a heading\n- not a list\n```\n\n## Second\n\n~~~\ncode\n~~~\n")
    f = text_features(content, with_readability=False)
    assert (f["heading_count"], f["list_item_count"], f["code_block_count"]) == (2, 3, 2)
    assert np.isnan(f["flesch_reading_ease"])
    assert split_body("no frontmatter") == "no frontmatter"
    assert text_features(None, True)["heading_count"] != text_features(None, True)["heading_count"]  # NaN


def test_unterminated_fence_counts_once():
    f = text_features("# A\n```\ncode that never closes\n- not a list\n", with_readability=False)
    assert (f["heading_count"], f["list_item_count"], f["code_block_count"]) == (1, 0, 1)


def test_clean_prose_and_english():
    text = clean_prose("# Title\n- see [the docs](http://x.io) and `code` now\n")
    assert "http" not in text and "`" not in text and text.splitlines()[-1].endswith(".")
    assert looks_english(clean_prose(ENGLISH))
    assert not looks_english(clean_prose("日本語のテキスト " * 40))
    assert not looks_english(clean_prose("def f(x): return x " * 5))      # too few words


def test_flesch_known_ordering():
    easy = clean_prose("The cat sat on the mat. The dog ran to the man. " * 8)
    hard = clean_prose("Notwithstanding considerable organisational complexity, interdepartmental "
                       "communication necessitates comprehensive documentation. " * 8)
    import textstat
    assert textstat.flesch_reading_ease(easy) > textstat.flesch_reading_ease(hard)
    assert np.isnan(flesch_score("日本語のテキスト " * 40))


def test_in_fraction_is_deterministic():
    shas = [hashlib.sha1(str(i).encode()).hexdigest() for i in range(2000)]
    picked = [s for s in shas if in_fraction(s, 0.25)]
    assert picked == [s for s in shas if in_fraction(s, 0.25)]
    assert 0.15 < len(picked) / len(shas) < 0.35 and all(in_fraction(s, 1.0) for s in shas)


def test_build_table_and_bundled():
    cc = pd.DataFrame({"file_sha": ["a", "b", "c", "d"], "copy_count": [1, 1, 5, 5]})
    props = pd.DataFrame({"file_sha": ["a", "b", "c", "d"], "sibling_count": [0, 2, 3, np.nan],
                          "body_chars": [1, 2, 3, 4], "description_length": [1, 2, 3, 4],
                          "frontmatter_status": ["ok"] * 4})
    df = build_table(cc, props)
    assert df["has_bundled_files"].tolist()[:3] == [False, True, True] and np.isnan(df["has_bundled_files"].iloc[3])
    df["group"] = ["never", "never", "wide", "wide"]
    r = compare_bundled(df)                                # NaN row is left out of the test
    assert (r["n_wide"], r["n_never"]) == (1, 2) and r["share_wide"] == 1.0 and r["share_never"] == 0.5


def test_final_table_holm_family():
    df, _ = label_groups(mock_table(), min_copies=3)
    res = final_table(df)
    family = res[res["property"] != "has_bundled_files_excl_truncated"]
    assert len(family) == 7 and (family["p_holm"] >= family["p_value"] - 1e-12).all()
    assert res["p_holm"].iloc[-1] != res["p_holm"].iloc[-1]   # sensitivity row is outside the family


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
