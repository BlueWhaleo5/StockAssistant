"""Công cụ phân phối: so theo cặp, kiểm định dấu, tóm tắt."""
import pandas as pd
import pytest

from src.research import distribution as dist


def _res(a, b):
    rows = [{"group": f"g{i}", "config": "A", "total_return": x, "max_drawdown": -0.1, "sharpe": 1.0, "ic": 0.04}
            for i, x in enumerate(a)]
    rows += [{"group": f"g{i}", "config": "B", "total_return": x, "max_drawdown": -0.2, "sharpe": 0.5, "ic": 0.04}
             for i, x in enumerate(b)]
    return pd.DataFrame(rows)


def test_sign_test():
    assert dist.sign_test(5, 10) == pytest.approx(1.0)
    assert dist.sign_test(10, 10) == pytest.approx(2 / 1024)
    assert dist.sign_test(0, 10) == pytest.approx(2 / 1024)
    assert dist.sign_test(8, 10) == pytest.approx(2 * (1 + 10 + 45) / 1024)


def test_paired_sees_consistent_edge_hidden_by_noise():
    # Nhiễu chung giữa các nhóm lớn (±80%), A luôn hơn B đúng 5%: so rời thì lẫn, so theo cặp thì rõ.
    common = [0.2, 1.8, 0.9, -0.3, 1.2, 0.6, 2.1, 0.1, 1.5, 0.4]
    res = _res([c + 0.05 for c in common], common)
    p = dist.paired(res, "A", "B")
    assert p["a_wins"] == 10 and p["median_diff"] == pytest.approx(0.05) and p["sign_test_p"] < 0.01


def test_summarize_with_random():
    res = _res([0.05, 0.2, 0.3], [0.0, 0.0, 0.0])
    rand = _res([0.0, 0.05, 0.1], [0.0, 0.0, 0.0])
    s = dist.summarize(res, rand)
    assert s["A"]["median"] == pytest.approx(0.2) and s["A"]["random_median"] == pytest.approx(0.05)
    assert s["A"]["share_groups_above_random_p90"] == pytest.approx(2 / 3)
    assert s["B"]["maxdd_median"] == pytest.approx(-0.2)


def test_group_seeds_disjoint():
    seen = [x for g in range(10) for x in dist.group_seeds(g)]
    assert len(seen) == len(set(seen)) == 30 and min(seen) > 6           # không trùng seed 1–6 đã dùng


def test_blend_ranks_and_neutral_fill():
    from src.research.p2b import blend
    data = pd.DataFrame({"date": ["d1"] * 3 + ["d2"] * 3, "ep": [0.1, 0.2, None, 0.3, 0.1, 0.2]})
    scores = pd.DataFrame({"g0": [3.0, 2.0, 1.0, None, 5.0, 4.0]})
    out = blend(data, scores, w=0.5)
    assert out["g0"].iloc[0] == pytest.approx(1.0 + 0.5 * 0.5)            # điểm cao nhất, ep hạng 1/2
    assert out["g0"].iloc[2] == pytest.approx(1 / 3 + 0.5 * 0.5)          # thiếu ep: hạng trung tính
    assert pd.isna(out["g0"].iloc[3])                                      # thiếu điểm mô hình: giữ NaN
