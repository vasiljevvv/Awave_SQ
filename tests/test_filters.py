import numpy as np
import pytest

from awavesq.filters import (
    acoustic_crossover_target,
    cascade_response,
    design_biquad,
    biquad_response,
    phase_rotation_response,
    synthesize_acoustic_crossover,
    synthesize_acoustic_bandpass,
    auto_select_acoustic_crossover,
)



def test_linkwitz_riley_24_uses_two_fixed_q_sections_at_one_cutoff():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1600)
    solution = synthesize_acoustic_crossover(
        frequencies, np.zeros_like(frequencies), fs, 400, 4, "highpass", "Linkwitz-Riley"
    )
    assert solution.success
    assert len(solution.filters) == 2
    assert all(section.kind == "highpass" for section in solution.filters)
    assert all(section.q == pytest.approx(1 / np.sqrt(2), abs=0.005) for section in solution.filters)
    assert solution.filters[0].frequency_hz == pytest.approx(solution.filters[1].frequency_hz, abs=1.0)
    assert solution.error_rms_db < 0.35


def test_linkwitz_riley_bandpass_uses_one_logical_filter_per_edge_and_fixed_q():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1800)
    solution = synthesize_acoustic_bandpass(
        frequencies, np.zeros_like(frequencies), fs,
        highpass_frequency_hz=70, highpass_order=4,
        lowpass_frequency_hz=400, lowpass_order=4,
        family="Linkwitz-Riley",
    )
    assert solution.success
    hp = [section for section in solution.filters if section.kind == "highpass"]
    lp = [section for section in solution.filters if section.kind == "lowpass"]
    assert len(hp) == 2 and len(lp) == 2
    for sections in (hp, lp):
        assert all(section.q == pytest.approx(1 / np.sqrt(2), abs=0.005) for section in sections)
        assert sections[0].frequency_hz == pytest.approx(sections[1].frequency_hz, abs=1.0)


def test_rbj_peaking_boost_and_cut_are_inverse_at_center():
    fs = 48000
    boost = design_biquad("peaking", fs, 1000, q=1.0, gain_db=6.0)
    cut = design_biquad("peaking", fs, 1000, q=1.0, gain_db=-6.0)
    frequencies = np.array([1000.0])
    response = cascade_response([boost, cut], frequencies, fs)
    assert abs(20 * np.log10(abs(response[0]))) < 1e-8


def test_cascade_uses_complex_product_and_lowpass_is_unity_at_dc():
    fs = 48000
    sections = [
        design_biquad("lowpass", fs, 400, q=1 / np.sqrt(2)),
        design_biquad("lowpass", fs, 400, q=1 / np.sqrt(2)),
    ]
    response = cascade_response(sections, np.array([0.0, 400.0]), fs)
    assert abs(abs(response[0]) - 1.0) < 1e-10
    assert abs(20 * np.log10(abs(response[1])) + 6.0206) < 0.08


def test_lr24_acoustic_target_is_minus_six_db_at_crossover():
    target = acoustic_crossover_target(
        np.array([100.0, 400.0, 800.0]), 400.0, 4, "lowpass", "Linkwitz-Riley"
    )
    assert abs(20 * np.log10(target[1]) + 6.0206) < 1e-6
    assert abs(20 * np.log10(target[2]) + 24.61) < 0.08


@pytest.mark.parametrize("alignment", ["lowpass", "highpass"])
def test_synthesizer_recovers_lr24_from_flat_acoustic_response(alignment):
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1200)
    solution = synthesize_acoustic_crossover(
        frequencies, np.zeros_like(frequencies), fs, 400, 4, alignment
    )
    assert solution.success
    assert solution.error_rms_db < 0.35
    assert len(solution.filters) == 2
    assert all(f.kind == alignment for f in solution.filters)


def test_hpf_only_crossover_does_not_create_lpf_or_attenuate_upper_octaves():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1800)
    solution = synthesize_acoustic_crossover(
        frequencies, np.zeros_like(frequencies), fs,
        acoustic_frequency_hz=400, acoustic_order=4, alignment="highpass",
    )
    assert solution.success
    assert solution.filters
    assert all(section.kind == "highpass" for section in solution.filters)
    response_db = 20 * np.log10(np.maximum(
        np.abs(cascade_response(solution.filters, frequencies, fs)), 1e-12
    ))
    upper_band = (frequencies >= 5000) & (frequencies <= 20000)
    # A high-pass-only cascade is asymptotically unity above its transition;
    # it must not behave like a hidden low-pass.
    assert np.min(response_db[upper_band]) > -0.15
    assert abs(np.median(response_db[upper_band])) < 0.05


def test_bandpass_synthesizer_jointly_fits_hpf_and_lpf():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1600)
    measured = np.zeros_like(frequencies)
    solution = synthesize_acoustic_bandpass(
        frequencies, measured, fs,
        highpass_frequency_hz=70, highpass_order=4,
        lowpass_frequency_hz=400, lowpass_order=4,
    )
    assert solution.success
    assert solution.alignment == "bandpass"
    assert solution.error_rms_db < 0.5
    assert sum(section.kind == "highpass" for section in solution.filters) == 2
    assert sum(section.kind == "lowpass" for section in solution.filters) == 2


@pytest.mark.parametrize(
    "alignment,passband",
    [
        ("highpass", lambda f: (f >= 800) & (f <= 2000)),
        ("lowpass", lambda f: (f >= 60) & (f <= 180)),
    ],
)
def test_single_crossover_target_has_zero_median_gain_in_passband(alignment, passband):
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1600)
    solution = synthesize_acoustic_crossover(
        frequencies, np.full_like(frequencies, -6.0), fs, 400, 4, alignment
    )
    mask = passband(frequencies)
    assert np.count_nonzero(mask) >= 5
    assert np.median(solution.target_db[mask]) == pytest.approx(0.0, abs=1e-10)
    assert np.median((solution.predicted_db - (-6.0))[mask]) == pytest.approx(0.0, abs=0.15)


def test_bandpass_crossover_target_has_zero_median_gain_in_combined_passband():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1800)
    solution = synthesize_acoustic_bandpass(
        frequencies, np.full_like(frequencies, -9.0), fs,
        highpass_frequency_hz=70, highpass_order=4,
        lowpass_frequency_hz=400, lowpass_order=4,
    )
    passband = (frequencies >= 105) & (frequencies <= 280)
    assert np.count_nonzero(passband) >= 5
    assert np.median(solution.target_db[passband]) == pytest.approx(0.0, abs=1e-10)
    # The physical digital cascade can retain modest edge attenuation in
    # the nominal passband. This is not a target-level shift: target_db remains
    # anchored at 0 dB and AutoEQ sees the absolute post-crossover response.
    assert -1.0 < np.median((solution.predicted_db - (-9.0))[passband]) < 0.1



def test_crossover_fit_is_local_and_uses_fixed_reference_anchor():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1600)
    clean = np.zeros_like(frequencies)
    outside_local_window = clean.copy()
    outside_local_window[frequencies > 3000] = 18.0

    kwargs = dict(
        sample_rate=fs,
        acoustic_frequency_hz=400,
        acoustic_order=4,
        alignment="highpass",
        fit_band_hz=(200, 18000),
        reference_band_hz=(500, 1000),
    )
    first = synthesize_acoustic_crossover(frequencies, clean, **kwargs)
    second = synthesize_acoustic_crossover(frequencies, outside_local_window, **kwargs)

    assert first.success and second.success
    assert len(first.filters) == len(second.filters)
    for a, b in zip(first.filters, second.filters):
        assert a.frequency_hz == pytest.approx(b.frequency_hz, abs=1e-6)
        assert a.q == pytest.approx(b.q, abs=1e-6)

    reference = (frequencies >= 500) & (frequencies <= 1000)
    assert np.median(first.target_db[reference]) == pytest.approx(0.0, abs=1e-10)


def test_bandpass_prediction_equals_absolute_measurement_plus_real_filter_cascade():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1600)
    measured = np.full_like(frequencies, -7.5)
    solution = synthesize_acoustic_bandpass(
        frequencies, measured, fs,
        highpass_frequency_hz=70, highpass_order=4,
        lowpass_frequency_hz=400, lowpass_order=4,
    )
    assert solution.success
    cascade_db = 20 * np.log10(np.maximum(
        np.abs(cascade_response(solution.filters, frequencies, fs)), 1e-12
    ))
    # The predicted trace must include the intended filter attenuation but
    # must not silently remove or add the source measurement's absolute offset.
    np.testing.assert_allclose(solution.predicted_db, measured + cascade_db, atol=1e-9)


@pytest.mark.parametrize("alignment", ["lowpass", "highpass"])
def test_single_crossover_prediction_equals_measurement_plus_filter_response(alignment):
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1200)
    input_level_db = -8.0
    measured = np.full_like(frequencies, input_level_db)
    solution = synthesize_acoustic_crossover(
        frequencies, measured, fs, 400, 4, alignment
    )
    assert solution.success
    cascade_db = 20 * np.log10(np.maximum(
        np.abs(cascade_response(solution.filters, frequencies, fs)), 1e-12
    ))
    np.testing.assert_allclose(solution.predicted_db, measured + cascade_db, atol=1e-9)


def test_synthesizer_compensates_existing_natural_rolloff():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1200)
    target = acoustic_crossover_target(frequencies, 400, 4, "highpass")
    # Simulate a loudspeaker already rolling off at 12 dB/oct below 400 Hz.
    natural = 1.0 / np.sqrt(1.0 + (400.0 / np.maximum(frequencies, 1e-9)) ** 4)
    measured_db = 20 * np.log10(np.maximum(natural, 1e-9))
    solution = synthesize_acoustic_crossover(
        frequencies, measured_db, fs, 400, 4, "highpass"
    )
    assert solution.success
    assert np.isfinite(solution.error_rms_db)
    assert len(solution.filters) == 1
    assert solution.error_rms_db < 0.5



def test_lr36_uses_canonical_section_q_topology():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1800)
    solution = synthesize_acoustic_crossover(
        frequencies, np.zeros_like(frequencies), fs, 400, 6,
        "highpass", "Linkwitz-Riley",
    )
    assert solution.success
    assert len(solution.filters) == 3
    assert sorted(round(section.q, 2) for section in solution.filters) == [0.5, 1.0, 1.0]
    assert len({round(section.frequency_hz) for section in solution.filters}) == 1


def test_hpf_local_fit_uses_only_the_octave_below_cutoff():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1800)
    baseline = np.zeros_like(frequencies)
    changed_above_transition = baseline.copy()
    changed_above_transition[(frequencies > 410) & (frequencies < 800)] = 12.0
    kwargs = dict(
        sample_rate=fs, acoustic_frequency_hz=400, acoustic_order=4,
        alignment="highpass", fit_band_hz=(200, 18000),
        reference_band_hz=(1000, 1600),
    )
    a = synthesize_acoustic_crossover(frequencies, baseline, **kwargs)
    b = synthesize_acoustic_crossover(frequencies, changed_above_transition, **kwargs)
    assert a.success and b.success
    np.testing.assert_allclose(
        [section.frequency_hz for section in a.filters],
        [section.frequency_hz for section in b.filters],
        atol=1e-5,
    )


def test_automatic_crossover_search_returns_one_logical_hpf_design():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1400)
    measured = np.zeros_like(frequencies)
    solution = auto_select_acoustic_crossover(
        frequencies, measured, fs,
        hpf_enabled=True, hpf_frequency_hint_hz=400,
        lpf_enabled=False,
        fit_band_hz=(200, 18000),
        reference_band_hz=(1000, 1600),
    )
    assert solution.success
    assert solution.acoustic_family in ("Linkwitz-Riley", "Butterworth", "Bessel")
    assert solution.filters
    assert all(section.kind == "highpass" for section in solution.filters)
    assert all(100 <= section.frequency_hz <= 1600 for section in solution.filters)
    assert solution.error_rms_db <= 3.0



@pytest.mark.parametrize("order", [2, 4, 6, 8])
def test_linkwitz_riley_targets_are_minus_six_db_at_crossover(order):
    target = acoustic_crossover_target(
        np.array([400.0]), 400.0, order, "lowpass", "Linkwitz-Riley"
    )
    expected_db = -3.0103 if order == 2 else -6.0206
    assert 20.0 * np.log10(target[0]) == pytest.approx(expected_db, abs=1e-4)



def test_bessel_target_is_magnitude_normalized_and_uses_canonical_sections():
    target = acoustic_crossover_target(
        np.array([400.0]), 400.0, 4, "lowpass", "Bessel"
    )
    assert 20.0 * np.log10(target[0]) == pytest.approx(-3.0103, abs=0.02)

    fs = 48000
    frequencies = np.geomspace(20, 20000, 1800)
    solution = synthesize_acoustic_crossover(
        frequencies, np.zeros_like(frequencies), fs, 400, 4,
        "highpass", "Bessel",
    )
    assert solution.success
    assert len(solution.filters) == 2
    assert sorted(round(section.q, 3) for section in solution.filters) == [0.52, 0.81]

def test_allpass_has_unity_magnitude_and_frequency_dependent_phase():
    fs = 48000
    f = np.geomspace(20, 20000, 1200)
    response = biquad_response(design_biquad("allpass", fs, 1000, q=0.707), f, fs)
    np.testing.assert_allclose(np.abs(response), 1.0, atol=1e-10)
    assert np.ptp(np.unwrap(np.angle(response))) > 1.0


@pytest.mark.parametrize("kind", ["lowshelf", "highshelf"])
def test_shelf_filter_has_expected_low_and_high_frequency_gains(kind):
    fs = 48000
    f = np.array([10.0, 20000.0])
    response = biquad_response(design_biquad(kind, fs, 1000, gain_db=6.0), f, fs)
    db = 20 * np.log10(np.abs(response))
    if kind == "lowshelf":
        assert db[0] == pytest.approx(6.0, abs=0.02)
        assert abs(db[1]) < 0.02
    else:
        assert abs(db[0]) < 0.02
        assert db[1] == pytest.approx(6.0, abs=0.02)


def test_phase_rotation_is_0_to_360_in_six_degree_steps():
    f = np.array([70.0, 400.0, 1000.0])
    response = phase_rotation_response(f, 126)
    np.testing.assert_allclose(np.angle(response, deg=True), 126.0, atol=1e-10)
    with pytest.raises(ValueError, match="шагом 6"):
        phase_rotation_response(f, 5)
    with pytest.raises(ValueError, match="0…360"):
        phase_rotation_response(f, 366)



def test_linkwitz_riley_12_uses_two_first_order_branches_equivalent_to_q_half():
    fs = 48000
    frequencies = np.geomspace(20, 20000, 1600)
    solution = synthesize_acoustic_crossover(
        frequencies, np.zeros_like(frequencies), fs, 400, 2, "highpass", "Linkwitz-Riley"
    )
    assert solution.success
    assert len(solution.filters) == 1
    assert solution.filters[0].kind == "highpass"
    assert solution.filters[0].q == pytest.approx(0.5, abs=0.005)
    at_fc = acoustic_crossover_target(
        np.array([400.0]), 400.0, 2, "highpass", "Linkwitz-Riley"
    )[0]
    assert 20.0 * np.log10(at_fc) == pytest.approx(-6.0205999133, abs=1e-9)
