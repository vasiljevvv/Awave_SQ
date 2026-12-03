import numpy as np
import pytest

from awavesq.target_profiles import (
    recommend_target_level, target_profile_from_payload, target_profile_payload,
    weighted_median, resolve_target_profile,
)


def test_weighted_median():
    assert weighted_median(np.array([0.0, 10.0, 100.0]), np.array([1.0, 2.0, 1.0])) == 10.0


def test_recommend_level_ignores_isolated_outlier():
    f = np.geomspace(200, 18000, 300)
    target = 2.0 * np.log10(f / 1000.0)
    measured = target + 3.0
    measured[150] += 18.0
    result = recommend_target_level(
        f, measured, target, 200, 18000, max_boost_db=3, max_cut_db=12
    )
    assert result.offset_db == pytest.approx(3.0, abs=0.15)
    assert result.inlier_count < result.point_count
    assert result.coverage_octaves > 6
    assert result.confidence in {"Высокая", "Средняя"}


def test_recommend_level_requires_sufficient_coverage():
    f = np.geomspace(200, 220, 20)
    with pytest.raises(ValueError, match="покрытие"):
        recommend_target_level(f, np.zeros(20), np.zeros(20), 200, 220)


def test_profile_round_trip():
    f = np.array([20.0, 100.0, 1000.0])
    y = np.array([17.0, 8.0, 0.0])
    payload = target_profile_payload(f, y, "test")
    restored = target_profile_from_payload(payload)
    assert restored is not None
    np.testing.assert_allclose(restored[0], f)
    np.testing.assert_allclose(restored[1], y)
    assert restored[2] == "test"


def test_profile_rejects_duplicate_frequency():
    with pytest.raises(ValueError, match="уникальными"):
        target_profile_payload([20, 20, 100], [1, 2, 3], "bad")


def test_individual_profile_overrides_global():
    global_curve = {"source_name": "global"}
    individual = {"source_name": "wideband"}
    assert resolve_target_profile(
        global_curve, {"wideband": individual}, "wideband"
    ) is individual


def test_missing_individual_profile_inherits_global():
    global_curve = {"source_name": "global"}
    assert resolve_target_profile(
        global_curve, {"midbass": {"source_name": "mid"}}, "wideband"
    ) is global_curve


def test_cleared_global_does_not_remove_individual_profile():
    individual = {"source_name": "sub"}
    assert resolve_target_profile(
        None, {"subwoofer": individual}, "subwoofer"
    ) is individual
