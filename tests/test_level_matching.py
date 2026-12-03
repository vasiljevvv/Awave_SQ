import pytest

from awavesq.level_matching import (
    calculate_common_level_matches, calculate_level_match, pair_difference_db,
)


def test_trim_moves_measured_level_to_target():
    result = calculate_level_match("wide_l", 83.4, 85.0)
    assert result.trim_db == pytest.approx(1.6)


def test_trim_can_attenuate_speaker():
    result = calculate_level_match("mid_r", 87.0, 85.0)
    assert result.trim_db == pytest.approx(-2.0)


def test_pair_difference_is_signed():
    assert pair_difference_db(84.5, 83.8) == pytest.approx(0.7)


def test_invalid_spl_is_rejected():
    with pytest.raises(ValueError):
        calculate_level_match("sub", 150, 85)


def test_common_target_uses_quietest_component_and_only_attenuates_others():
    result = calculate_common_level_matches({
        "wide_l": 78.4, "wide_r": 79.1, "mid_l": 82.0, "sub": 85.3,
    })
    assert result.reference_speaker_id == "wide_l"
    assert result.target_spl_db == pytest.approx(78.4)
    matches = {item.speaker_id: item for item in result.matches}
    assert matches["wide_l"].trim_db == pytest.approx(0.0)
    assert matches["wide_r"].trim_db == pytest.approx(-0.7)
    assert matches["mid_l"].trim_db == pytest.approx(-3.6)
    assert matches["sub"].trim_db == pytest.approx(-6.9)
    assert all(item.trim_db <= 0 for item in result.matches)


def test_common_target_can_be_lower_but_not_higher_than_quietest():
    result = calculate_common_level_matches(
        {"wide_l": 78.0, "wide_r": 80.0}, target_spl_db=76.0
    )
    assert all(item.trim_db < 0 for item in result.matches)
    with pytest.raises(ValueError, match="выше самого тихого"):
        calculate_common_level_matches(
            {"wide_l": 78.0, "wide_r": 80.0}, target_spl_db=79.0
        )


def test_common_target_requires_two_finite_measurements():
    with pytest.raises(ValueError, match="минимум двух"):
        calculate_common_level_matches({"wide_l": 78.0})
    with pytest.raises(ValueError, match="конечным"):
        calculate_common_level_matches({"wide_l": 78.0, "wide_r": float("nan")})
