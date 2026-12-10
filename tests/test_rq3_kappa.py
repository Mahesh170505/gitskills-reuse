"""Known-answer tests for src/rq3_kappa.py. Run: python tests/test_rq3_kappa.py (or pytest)."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))
from rq3_kappa import cohens_kappa, landis_koch  # noqa: E402


def test_kappa_textbook():
    # 50 items: both Y 20, A=Y/B=N 5, A=N/B=Y 10, both N 15 -> po 0.7, pe 0.5, kappa 0.4
    a = ["Y"] * 20 + ["Y"] * 5 + ["N"] * 10 + ["N"] * 15
    b = ["Y"] * 20 + ["N"] * 5 + ["Y"] * 10 + ["N"] * 15
    assert abs(cohens_kappa(a, b) - 0.4) < 1e-12


def test_kappa_edges():
    assert cohens_kappa(["DOC", "TEST", "DOC"], ["DOC", "TEST", "DOC"]) == 1.0
    assert cohens_kappa(["DOC", "DOC"], ["DOC", "DOC"]) == 1.0
    assert cohens_kappa(["DOC", "TEST"], ["TEST", "DOC"]) == -1.0
    assert landis_koch(0.4) == "fair" and landis_koch(0.7) == "substantial"


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")
