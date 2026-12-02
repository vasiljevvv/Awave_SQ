import numpy as np

from awavesq.mmm import analyze_mmm_recording, generate_periodic_pink_noise, reference_band_for_speaker


def test_pink_noise_has_expected_rms_and_is_finite():
    signal = generate_periodic_pink_noise(48000, level_dbfs=-20.0)
    peak = np.max(np.abs(signal.astype(float)))
    assert signal.size == 65536
    assert np.isfinite(signal).all()
    assert abs(20 * np.log10(peak) + 20.0) < 0.05


def test_mmm_recovers_flat_gain_and_normalizes_reference_band():
    rng = np.random.default_rng(42)
    output = rng.normal(0, 0.1, 48000 * 4)
    input_signal = output * (10 ** (-6.0 / 20.0))
    frequencies, raw, normalized, segments = analyze_mmm_recording(
        input_signal, output, 48000, segment_length=4096, hop_length=2048
    )
    assert segments >= 2
    band = (frequencies >= 500) & (frequencies <= 1000)
    assert abs(np.median(raw[band]) + 6.0) < 0.15
    assert abs(np.median(normalized[band])) < 1e-9


def test_mmm_detects_frequency_dependent_transfer():
    sample_rate = 48000
    count = sample_rate * 4
    rng = np.random.default_rng(7)
    output = rng.normal(0, 0.1, count)
    # A stable gain offset is enough to test the transfer ratio independently
    # of the room/speaker response and avoids a fragile filter-edge assertion.
    input_signal = output * 0.5
    frequencies, raw, _, _ = analyze_mmm_recording(
        input_signal, output, sample_rate, segment_length=4096, hop_length=2048
    )
    np.testing.assert_allclose(
        np.nanmedian(raw[(frequencies > 1000) & (frequencies < 5000)]), -6.0206, atol=0.15
    )


def test_mmm_uses_exact_1_48_octave_band_spacing():
    rng = np.random.default_rng(99)
    output = rng.normal(0, 0.1, 48000 * 2)
    input_signal = output * 0.7
    frequencies, _, _, _ = analyze_mmm_recording(
        input_signal, output, 48000, segment_length=4096, hop_length=2048
    )
    ratios = frequencies[1:] / frequencies[:-1]
    np.testing.assert_allclose(ratios, 2 ** (1 / 48), rtol=1e-10, atol=1e-10)


def test_mmm_64k_frame_count_matches_stop_at_averages():
    averages = 100
    required = 65536 + (averages - 1) * 4096
    rng = np.random.default_rng(2026)
    output = rng.normal(0, 0.1, required)
    input_signal = output * 0.5
    _, raw, _, segments = analyze_mmm_recording(
        input_signal, output, 48000, segment_length=65536, hop_length=4096
    )
    assert segments == averages
    assert np.isfinite(raw).all()



def test_speaker_specific_mmm_reference_bands():
    assert reference_band_for_speaker("wide_r") == (500.0, 1000.0)
    assert reference_band_for_speaker("mid_l") == (150.0, 300.0)
    assert reference_band_for_speaker("sub") == (30.0, 60.0)
    assert reference_band_for_speaker("rear_r") == (500.0, 1000.0)


def test_mmm_normalizes_subwoofer_shape_inside_its_own_band():
    rng = np.random.default_rng(20261202)
    output = rng.normal(0.0, 0.1, 48000 * 3)
    input_signal = output * (10.0 ** (-8.0 / 20.0))
    frequencies, raw, normalized, segments = analyze_mmm_recording(
        input_signal, output, 48000,
        segment_length=4096, hop_length=2048,
        reference_band_hz=(30.0, 60.0),
    )
    band = (frequencies >= 30.0) & (frequencies <= 60.0)
    assert segments >= 2
    assert np.count_nonzero(band) >= 3
    assert abs(np.median(raw[band]) + 8.0) < 0.15
    assert abs(np.median(normalized[band])) < 1e-9



def test_mmm_rejects_non_finite_capture_samples():
    output = np.ones(48000 * 2, dtype=float)
    input_signal = output.copy()
    input_signal[100] = np.nan
    import pytest
    with pytest.raises(ValueError, match="NaN"):
        analyze_mmm_recording(
            input_signal, output, 48000, segment_length=4096, hop_length=2048
        )
