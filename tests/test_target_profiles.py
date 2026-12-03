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



def test_target_coverage_fit_lowers_curve_to_reach_85_percent():
    from awavesq.target_profiles import fit_target_level_coverage

    f = np.geomspace(200, 18000, 400)
    measured = np.zeros_like(f)
    target = np.full_like(f, 5.0)
    result = fit_target_level_coverage(
        f, measured, target, 200, 18000, 0.0,
        max_boost_db=3.0, max_cut_db=12.0,
        required_coverage_percent=85.0, step_db=0.1,
        minimum_offset_db=-20.0,
    )
    assert result.reached
    assert result.coverage_percent >= 85.0
    assert result.offset_db == pytest.approx(-2.0, abs=1e-8)
    assert result.step_count == 20


def test_target_coverage_fit_counts_unmeasured_band_as_uncovered():
    from awavesq.target_profiles import fit_target_level_coverage

    f = np.geomspace(500, 18000, 300)
    result = fit_target_level_coverage(
        f, np.zeros_like(f), np.zeros_like(f), 200, 18000, 0.0,
        required_coverage_percent=85.0,
    )
    assert not result.reached
    assert result.coverage_percent < 85.0


def test_target_coverage_fit_stops_at_minimum_level():
    from awavesq.target_profiles import fit_target_level_coverage

    f = np.geomspace(200, 18000, 300)
    result = fit_target_level_coverage(
        f, np.zeros_like(f), np.full_like(f, 30.0), 200, 18000, 0.0,
        max_boost_db=3.0, max_cut_db=12.0,
        required_coverage_percent=85.0,
        minimum_offset_db=-5.0,
    )
    assert not result.reached
    assert result.offset_db == pytest.approx(-5.0)



def test_target_coverage_fit_does_not_interpolate_across_internal_gap():
    from awavesq.target_profiles import fit_target_level_coverage

    low_band = np.geomspace(200, 1000, 100)
    high_band = np.geomspace(5000, 18000, 100)
    f = np.concatenate((low_band, high_band))
    result = fit_target_level_coverage(
        f, np.zeros_like(f), np.zeros_like(f), 200, 18000, 0.0,
        required_coverage_percent=85.0,
    )
    assert not result.reached
    assert result.measurement_coverage_percent < 85.0
    assert result.coverage_percent <= result.measurement_coverage_percent


def test_target_coverage_fit_rejects_invalid_gap_threshold():
    from awavesq.target_profiles import fit_target_level_coverage

    f = np.geomspace(200, 18000, 300)
    with pytest.raises(ValueError, match="разрыв"):
        fit_target_level_coverage(
            f, np.zeros_like(f), np.zeros_like(f), 200, 18000, 0.0,
            max_gap_octaves=0.0,
        )



def test_target_coverage_fit_reports_sparse_measurement_without_exception():
    from awavesq.target_profiles import fit_target_level_coverage

    f = np.array([200.0, 18000.0])
    result = fit_target_level_coverage(
        f, np.zeros(2), np.zeros(2), 200, 18000, 0.0,
    )
    assert not result.reached
    assert result.coverage_percent == 0.0
    assert result.measurement_coverage_percent == 0.0
    assert "Повторите измерение" in result.message


def test_target_coverage_fit_rejects_non_finite_level_parameters():
    from awavesq.target_profiles import fit_target_level_coverage

    f = np.geomspace(200, 18000, 300)
    with pytest.raises(ValueError, match="конечными"):
        fit_target_level_coverage(
            f, np.zeros_like(f), np.zeros_like(f), 200, 18000, float("nan"),
        )
