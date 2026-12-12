"""Known-answer tests for src/rq3_scripts.py. Run: python tests/test_rq3_scripts.py (or pytest)."""
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))
import rq3_scripts as r  # noqa: E402

EXT_MAP = r.load_extension_map(os.path.join(REPO, "docs", "extension_map.csv"))


def test_extension_map_is_clean():
    m = pd.read_csv(os.path.join(REPO, "docs", "extension_map.csv"), dtype=str)
    assert m.extension.is_unique
    assert set(m.category) <= {"script", "documentation", "other"}
    assert all(e.startswith(".") or e in ("(shebang)", "(none)") for e in m.extension)
    assert all(e == e.lower() for e in m.extension)


def test_classify_file():
    assert r.classify_file("scripts/run.py", None, EXT_MAP)[1] == "script"
    assert r.classify_file("scripts/RUN.SH", None, EXT_MAP)[1] == "script"  # case-insensitive
    assert r.classify_file("references/guide.md", None, EXT_MAP)[1] == "documentation"
    assert r.classify_file("assets/logo.png", None, EXT_MAP)[1] == "other"
    assert r.classify_file("bin/tool", "#!", EXT_MAP)[:2] == ("(shebang)", "script")
    assert r.classify_file("LICENSE", "Co", EXT_MAP)[:2] == ("(none)", "other")
    assert r.classify_file(".gitignore", None, EXT_MAP)[:2] == ("(none)", "other")
    assert r.classify_file("x.unknownext", None, EXT_MAP) == (".unknownext", "other", "unmapped")


def test_label_skills():
    # (n_files, n_script, n_doc) -> label
    cases = [((0, 0, 0), "none"), ((3, 1, 2), "scripts"), ((2, 0, 2), "docs_only"),
             ((2, 0, 1), "other_no_scripts"), ((1, 0, 0), "other_no_scripts")]
    got = r.label_skills(*zip(*[c for c, _ in cases]))
    assert list(got) == [want for _, want in cases]


def test_cliffs_delta():
    assert r.cliffs_delta([4, 5, 6], [1, 2, 3]) == 1.0
    assert r.cliffs_delta([1, 2, 3], [4, 5, 6]) == -1.0
    assert r.cliffs_delta([1, 2], [1, 2]) == 0.0
    # matches the pairwise definition on a mixed case
    a, b = [1, 3, 5, 7], [2, 3, 4]
    pairwise = sum((x > y) - (x < y) for x in a for y in b) / (len(a) * len(b))
    assert abs(r.cliffs_delta(a, b) - pairwise) < 1e-12
    assert r.magnitude(-0.05) == "negligible" and r.magnitude(0.2) == "small"


def test_holm():
    # textbook example: p = 0.01, 0.04, 0.03, 0.005 with m = 4
    got = r.holm([0.01, 0.04, 0.03, 0.005])
    assert np.allclose(got, [0.03, 0.06, 0.06, 0.02])
    assert r.holm([0.9, 0.8]) == [1.0, 1.0]  # 2 x 0.8 capped at 1, then monotone
    assert np.allclose(r.holm([0.01, 0.5]), [0.02, 0.5])


def test_report_table():
    df = pd.DataFrame({"rq3_label": ["scripts", "scripts", "none", "docs_only"],
                       "copy_count": [1, 3, 1, 2]})
    t = r.report_table(df).set_index("label")
    assert t.loc["Scripts", "skills"] == 2 and t.loc["Scripts", "share_copied_2plus"] == 0.5
    assert t.loc["Other files", "skills"] == 0
    assert t.skills.sum() == 4 and t.occurrences.sum() == 7


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")
