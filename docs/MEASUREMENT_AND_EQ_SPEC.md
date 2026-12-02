# AwaveSQ — measurement and equalization specification

Status: product requirements / implementation plan. This document does not claim that the listed features are already implemented.

## Product objective

AwaveSQ is an accuracy-first acoustic measurement and tuning system for automotive audio. It must not be reduced to a graphic equalizer with a measurement screen. Its core loop is:

1. Acquire a repeatable measurement from a USB measurement microphone.
2. Apply the microphone's calibration data and preserve measurement metadata.
3. Derive magnitude, phase, impulse-response and timing information where the measurement method supports them.
4. Compare the measured response with a selectable target curve.
5. Calculate a constrained, numerically stable EQ solution.
6. Predict the combined response and expose risks/limitations.
7. Measure again and verify the actual result.

USB microphone support is the first implementation priority. A user must not need an external audio interface merely to get started with a supported USB microphone.

## USB microphone subsystem — highest priority

- Enumerate audio input and output devices and show stable device names, host API, channel count, supported sample rates and formats.
- Explicitly select microphone input and playback/output device independently. Never silently switch devices during a project.
- Support USB microphones such as Eversolo EM-01 and UMIK-1 class devices, plus other Windows recording devices exposed by the OS.
- Read microphone calibration files, retain the original file, parse frequency/level corrections, interpolate in log-frequency space and apply the correction to measurement data. Support 0-degree and 90-degree calibration profiles and make the selected orientation visible.
- Support optional SPL sensitivity calibration. Do not invent absolute SPL when no sensitivity calibration is available.
- Handle sample-rate negotiation, channel selection, device disconnect/reconnect, permissions, buffer underruns and clock drift with actionable diagnostics.
- Record device identity, sample rate, sweep settings, calibration file/hash, microphone orientation, input level and date/time with every measurement.
- Provide input-level and clipping checks before acquisition. A green device indicator alone is not proof of adequate signal-to-noise ratio.
- Provide a repeatability test: consecutive captures of the same signal, level/latency stability, noise floor and variance report.
- Keep microphone acquisition independent of the measurement algorithm so new USB microphones can be added without rewriting the analysis engine.

### Measurement modes

- Logarithmic swept-sine measurement with deconvolution to obtain impulse response, frequency response and phase when a valid timing reference is available.
- Acoustic timing reference support, including a selectable reference channel/speaker and clear indication of which channel carries the reference.
- MMM / spatially averaged pink-noise RTA mode for in-car response evaluation. Clearly distinguish MMM magnitude response from a phase-capable transfer-function measurement.
- Repeated measurements, trace averaging and position/seat-point averaging with explicit averaging method and count.
- Import REW measurement data as a supported workflow; retain source data and metadata. Do not silently reinterpret imported traces.
- Save raw captures as well as processed traces so calibration or analysis can be repeated later.

## Measurement and analysis methods

Use established, documented principles found in tools such as REW, Smaart and Open Sound Meter as technical references, not as code or interface to copy.

- Frequency response with selectable smoothing (including psychoacoustic and fractional-octave options) while retaining access to unsmoothed data.
- Impulse response, ETC, phase, excess/group delay and coherence/quality indicators where mathematically valid.
- Windowing/gating and low-frequency resolution limitations must be visible to the user.
- Separate measurement uncertainty/noise from the response itself. Flag low SNR, poor coherence, clipping, timing-reference loss and non-repeatable captures.
- Do not claim meaningful absolute phase from an MMM magnitude-only capture.
- Preserve unwrapped and wrapped phase representations as appropriate; document reference and delay conventions.
- Provide left/right comparison, level matching, response difference and spatial consistency views.

## Target curves and system profiles

Target curves are first-class project objects, not hard-coded EQ presets. Users can create, import, edit, average and version target curves. Each target stores frequency/level points, interpolation method, smoothing/display settings, intended listening profile and applicable driver band.

Include selectable starter profiles, including the project's existing Velvet Abyss direction, plus neutral/reference, vocal-presence and user-defined profiles. The target editor must make bass, vocal presence and high-frequency air adjustments explicit and reversible. Do not force one target on every vehicle or cabin.

Provide a vehicle-system template with independently configurable bands and acoustic crossover targets. Initial reference layout for this project:
- Subwoofer: approximately 20–70 Hz.
- Midbass: approximately 70–400 Hz.
- CDT ES-02A wideband: from approximately 400 Hz upward, without an assumed high-frequency low-pass.
These are editable starting points, not universal defaults. The initial acoustic crossover target is Linkwitz-Riley 24 dB/octave where selected by the user; the application must work from measured acoustic slopes and phase, not assume that electrical filter labels guarantee acoustic LR24.

## AutoEQ — accuracy over filter count

- Support at least 31 parametric EQ bands per processing channel; do not cap the design at 8 filters.
- Calculate standard RBJ biquad coefficients for supported filter types and verify coefficient stability and frequency response numerically.
- Optimize frequency, gain and Q against the selected target using the actual filter transfer functions, not a visual curve-fitting shortcut.
- Use constrained optimization with configurable gain/Q limits, maximum boost, frequency range, filter count, minimum useful filter contribution and regularization.
- Penalize excessive boost, narrow/high-Q filters, unnecessary filter interactions and large cumulative phase rotation. Provide a user override with warnings.
- Never attempt to fill deep, narrow cancellation/nulls with large boosts. Detect likely spatial nulls, low-coherence regions and unstable features; mark them as not safely correctable.
- Separate broad tonal correction from narrow resonance correction. Avoid chasing fine-grained measurement noise.
- Optimize L/R channels independently first, then offer controlled matching to a shared target. Do not force identical filters when the acoustic responses differ.
- Include headroom prediction from the sum of filter gains and worst-case response; recommend preamp attenuation when required.
- Show predicted response, residual error, filter contribution and confidence/limitations before export.
- Re-measure after EQ and calculate target error from the new capture. A predicted curve is not proof of achieved acoustic response.
- Export filters in a documented, device-specific format only after verifying Awave A10D parameter ranges and coefficient conventions.

## Phase, timing and crossover integration

- Provide explicit relative-delay tools for L/R, subwoofer/midbass and multi-way integration.
- Estimate delay from valid impulse/transfer-function measurements and allow manual fine adjustment.
- Show phase traces, predicted vector sum and measured sum around crossover regions.
- Support all-pass filters only where justified by measured phase behavior and where the DSP supports them; show their magnitude/phase effect.
- Distinguish delay alignment from polarity, crossover slope and all-pass phase rotation.
- Never infer a unique delay from magnitude-only MMM data.

## Validation and engineering quality

- Unit-test calibration parsing/interpolation, FFT/deconvolution, windowing, phase/delay calculations, RBJ coefficients and EQ prediction.
- Use synthetic signals and known filter responses to test numerical accuracy, then validate with physical loopback and acoustic measurements.
- Compare imported REW traces and AwaveSQ analysis on the same source data. Document tolerances and known differences.
- Keep raw measurement data immutable; processed traces and EQ proposals are derived objects with provenance.
- Every automatic result must be explainable: show which trace, target, calibration, constraints and algorithm produced it.
- Do not advertise a feature as implemented until it has a working end-to-end test and has been verified on real Windows hardware.

## Implementation order

1. Reliable Windows USB audio device enumeration, selection, recording, calibration-file application and diagnostics.
2. Repeatable swept-sine acquisition with acoustic timing reference; then MMM and trace management.
3. Correct frequency/phase/impulse analysis and REW import.
4. Target-curve editor and system-band profiles.
5. 31-band constrained AutoEQ with numerical validation and post-EQ verification.
6. Phase, delay and crossover integration tools.
7. Awave A10D export and Android companion functionality.

The first milestone is not an impressive EQ graph. It is a trustworthy USB-microphone measurement whose calibration, timing, repeatability and limitations are known.
