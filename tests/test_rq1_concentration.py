"""Checks for the RQ1 metrics on small inputs with known answers.

Run from the repo root:  python tests/test_rq1_concentration.py
(also works with pytest, if it's installed)
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from rq1_concentration import distribution, gini, lorenz, top_share  # noqa: E402


def close(a, b, tol=1e-12):
    return math.isclose(a, b, abs_tol=tol)


def test_gini_equal_values_is_zero():
    assert close(gini([3, 3, 3, 3]), 0.0)


def test_gini_one_holds_everything():
    # one of n items holds everything: G = (n - 1) / n
    assert close(gini([0, 0, 0, 1]), 0.75)
    assert close(gini([0] * 99 + [5]), 0.99)


def test_gini_ignores_order_and_scale():
    assert close(gini([1, 2, 3, 10]), gini([10, 3, 1, 2]))
    assert close(gini([1, 2, 3, 10]), gini([5, 10, 15, 50]))


def test_gini_hand_computed():
    # x = 1, 2, 3, 4: sum (2i - n - 1) x_i = -3 - 2 + 3 + 12 = 10; G = 10 / (4 * 10) = 0.25
    assert close(gini([4, 1, 3, 2]), 0.25)


def test_top_share():
    values = [1] * 90 + [10] * 10  # 100 skills, 190 occurrences
    share, k, cutoff = top_share(values, 0.10)
    assert (k, cutoff) == (10, 10) and close(share, 100 / 190)
    share, k, cutoff = top_share(values, 0.01)
    assert (k, cutoff) == (1, 10) and close(share, 10 / 190)


def test_top_share_rounds_k_up():
    share, k, _ = top_share([1, 1, 1, 7], 0.01)  # 1% of 4 skills -> at least 1 skill
    assert k == 1 and close(share, 0.7)


def test_lorenz_endpoints():
    skills, occ = lorenz([1, 1, 2, 6])
    assert close(skills[0], 0) and close(occ[0], 0)
    assert close(skills[-1], 1) and close(occ[-1], 1)
    assert close(occ[2], 0.2)  # the two least-copied skills hold 2 of 10 occurrences


def test_distribution_totals():
    d = distribution([1, 1, 1, 2, 5])
    assert d["copy_count"].tolist() == [1, 2, 5]
    assert d["skills"].tolist() == [3, 1, 1]
    assert d["occurrences"].tolist() == [3, 2, 5]
    assert d["share_of_skills_at_least"].tolist() == [1.0, 0.4, 0.2]


if __name__ == "__main__":
    tests = [f for name, f in sorted(globals().items()) if name.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS  {t.__name__}")
    print(f"{len(tests)} tests passed")
