import pytest
from awavesq.level_matching import calculate_level_match, pair_difference_db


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
