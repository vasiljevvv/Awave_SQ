# Numerical regression baseline and coverage inventory

**Issue:** #5  
**Baseline branch:** `release/0.9.2-car-model`  
**Test type:** deterministic software-only tests using synthetic arrays and temporary text files

## Existing test coverage found in the repository

The initial issue inventory understated the existing coverage. The release branch already contains the following tests:

| Area | Existing tests | Existing coverage / remaining gaps |
|---|---|---|
| Biquads and crossover synthesis | `tests/test_filters.py` | Extensive coverage of LR/Butterworth/Bessel targets, HPF/LPF/bandpass synthesis, section Q topology, shelves, all-pass and phase rotation. Additional independent complex-response and invalid-input regression added in `test_numerical_baseline.py`. |
| AutoEQ | `tests/test_autoeq.py` | Covers PEQ optimization, boosts/cuts, frequency-dependent Q, smoothing, quantization and headroom. New tests add identity behavior, exact preamp/headroom relation and invalid/non-finite input checks. |
| Calibration | `tests/test_calibration.py` | Already covers file load, application, decimal-comma input and basic log interpolation. New tests cover log-midpoint interpolation, exact endpoints, no extrapolation, duplicate frequencies, malformed/non-finite/excessive correction and shape mismatch. |
| Response import and curves | `tests/test_curves.py` | Already covers REW import, decimal-comma input, median normalization and logarithmic interpolation. New tests cover endpoint hold, duplicate-bin averaging, short/unsorted/zero source axes and insufficient normalization-band points. |
| MMM, Sweep, validation, phase, projects and other workflows | Corresponding `tests/test_*.py` modules | Existing module-specific tests remain unchanged by this QA branch. They do not establish physical microphone, DSP, vehicle or acoustic-system validation. |

### Defect in the previous numerical baseline file

The old `tests/test_numerical_baseline.py` contained speculative API names and signatures (for example `sample_rate_hz`, `interpolate_curve`, and `normalize_curve`) that do not match the actual implementation. Because several real imports succeeded, some tests were not skipped and would fail with `TypeError`; other tests were silently skipped. The file has been replaced with tests against the actual public functions. No production calculation code was changed.

## New deterministic regression coverage

The replacement `tests/test_numerical_baseline.py` includes:

- RBJ complex response checked against SciPy `freqz` using the exact normalized coefficients.
- DC and Nyquist endpoint behavior for low-pass and high-pass sections.
- Invalid frequency, Q and gain rejection.
- Complex cascade response compared with the product of individual complex responses.
- Analytic Linkwitz–Riley golden magnitudes at Fc and at 0.5×/2× Fc; Butterworth -3.0103 dB at Fc.
- Calibration interpolation on a logarithmic frequency axis, no extrapolation, duplicate handling, malformed/non-finite data and shape validation.
- Response normalization, log interpolation, endpoint hold, duplicate import bins and invalid source axes.
- AutoEQ identity behavior, preamp/headroom formula and invalid/non-finite/Nyquist input rejection.
- A sensitivity check demonstrating that a small Q perturbation changes off-center response.

The new file contains **43 collected test cases** when parametrized cases are counted individually.

## Tolerances

| Comparison | Tolerance | Rationale |
|---|---:|---|
| Complex biquad response vs. SciPy `freqz` | relative/absolute 1e-10 | Same float64 normalized coefficients and direct-form transfer evaluation; tight enough to detect coefficient/response regressions while allowing floating-point roundoff. |
| Analytic crossover magnitudes | 0.002 dB | Closed-form values are evaluated in float64; this tolerance accommodates rounded decimal golden values only. |
| Log interpolation and calibration | 1e-12 dB | Synthetic points and midpoint are exactly specified in log-frequency coordinates. |
| AutoEQ headroom/preamp relation | 1e-10 dB | The assertion checks the returned formula, not a physical measurement. |

The tests intentionally do not assert undocumented acoustic tolerances or infer absolute SPL from normalized MMM.

## Software vs. physical validation

These tests validate deterministic calculations and file parsing only. They do not validate:

- USB microphone calibration accuracy or microphone orientation;
- REW timing-reference stability or laptop USB clock behavior;
- audio-device capture, DAC/ADC latency or soundcard loopback;
- DSP coefficient quantization against a connected Awave A10D;
- acoustic phase summation, in-car response or subjective sound quality.

Those require separate GUI, hardware and vehicle test records.

## Commands

Run focused numerical tests:

```bash
python -m pytest -q tests/test_numerical_baseline.py tests/test_filters.py tests/test_autoeq.py tests/test_calibration.py tests/test_curves.py
```

Run the complete software suite:

```bash
python -m pytest -q
```

Test counts and final pass/fail status must be taken from the CI run for the exact PR head commit; no CI result is implied by this document.
