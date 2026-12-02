# AwaveSQ — Automation Specification

Status: product requirements for implementation. This document describes intended behavior, not features already present in the beta.

## Product objective

Minimize manual operations while keeping measurement validity, acoustic correctness, and user control. The default workflow should guide a non-specialist from connecting a USB measurement microphone to a verified DSP-ready correction profile.

## 1. First-run setup and device management

- Enumerate audio input/output devices through the Windows audio stack; show device name, host API, channel count, sample rates, and current selection.
- Detect USB microphone connection/disconnection and refresh the device list automatically.
- Remember the last valid microphone, output device, sample rate, channel mapping, calibration file, and project-specific settings.
- Offer automatic matching of calibration files by microphone identity/filename, but require confirmation when the match is ambiguous.
- Parse supported calibration formats, validate frequency coverage and malformed data, and clearly show orientation (0°/90°).
- Never silently apply the wrong calibration or assume a missing calibration is flat.
- Provide a guided input-level test, clipping/SNR check, channel check, and short recording test before measurement.
- Detect sample-rate or device changes that could invalidate timing; warn and re-run the relevant checks.

## 2. Guided measurement workflow

Provide a single prominent **Start measurement session** action with an expert mode for manual control.

The guided flow should:
1. Check microphone, calibration, output routing, sample rate, channel assignment, and available headroom.
2. Run a short test signal and verify input level, clipping, noise floor, and usable SNR.
3. Explain microphone position/orientation and display a simple placement guide.
4. Capture the required sweeps and/or MMM sequence for the selected measurement task.
5. Repeat measurements automatically when quality checks fail, with a clear reason and a configurable retry limit.
6. Average only compatible measurements; preserve each raw capture separately.
7. Save the session and measurement metadata automatically.

Measurement types should include single-position sweep, multi-position spatial averaging, MMM, left/right channel measurements, individual driver measurements, and combined-system verification. The UI must clearly distinguish these methods; MMM data must not be presented as an impulse response or phase measurement unless a valid synchronized method produced that data.

## 3. Measurement quality gate

Before a measurement can be used for AutoEQ, calculate and display:
- clipping and input headroom;
- signal-to-noise ratio and noise-floor contamination;
- repeatability between repeated captures;
- timing-reference validity and clock-drift indicators where supported;
- calibration-file status and frequency coverage;
- channel/routing correctness;
- measurement range and confidence/quality flags.

Reject or flag unreliable captures instead of silently generating filters from them. Allow expert override, but record it in the project.

## 4. Target-curve automation

- Include built-in target profiles, including the AwaveSQ reference profiles (Velvet Abyss and vocal/air variants), plus editable user targets.
- Support independent target curves and crossover regions for subwoofer, midbass, and wideband drivers.
- Preserve explicit anchors, slopes, and crossover constraints; interpolate smoothly in log-frequency.
- Show the target and measured response together, including the correction demand.
- Let users select a target profile and a tuning strength (conservative / balanced / advanced) without requiring manual filter entry.

## 5. AutoEQ engine

AutoEQ must optimize the complete filter set jointly rather than greedily fitting isolated peaks.

- Support at least 31 parametric EQ filters per channel/band, matching the intended Awave A10D workflow.
- Optimize frequency, gain, and Q with RBJ biquad coefficients and verify the calculated response against an independent digital filter response implementation.
- Use robust, psychoacoustically sensible smoothing for optimization while retaining unsmoothed/raw data for diagnostics.
- Prioritize broad, repeatable response errors; avoid chasing narrow reflections, comb filtering, spatial nulls, and measurement noise.
- Apply configurable gain/Q limits, maximum boost, per-filter limits, total correction limits, and headroom reserve.
- Penalize excessive filter count, high-Q boosts, large boosts, and unnecessary phase/group-delay disturbance.
- Respect crossover and driver operating bands; do not generate filters outside the assigned acoustic range.
- Predict summed response and headroom, including interactions between filters and overlapping drivers.
- Report residual error, worst deviations, filter contribution, and confidence; explain why a correction was omitted.
- Provide a preview and A/B comparison before export. Never overwrite the source measurement.

## 6. Automatic L/R matching and multi-way integration

- Measure left and right independently with consistent routing and timing references.
- Separate common tonal correction from channel-specific correction.
- Match channel level and broad response while avoiding aggressive correction of seat-specific interference.
- For subwoofer/midbass integration, use synchronized impulse/phase data where available; estimate relative delay and polarity and show predicted summation.
- Treat phase alignment as a constrained optimization problem over the actual crossover band, not as a single-frequency phase match.
- Recommend delay, polarity, crossover, and (where justified) all-pass changes with predicted effects.
- Require a new verification measurement after applying changes.

## 7. One-click session and project management

- Autosave every raw measurement, calibration reference, target curve, device configuration, filter set, and processing decision.
- Create named measurement sessions and restore the last session after restart.
- Provide one-click export of a complete report: before/after response, target, filters, phase/impulse plots where valid, quality warnings, and settings.
- Keep a complete undo/history log for automated and manual edits.
- Support repeatable presets and comparisons between measurement sessions.

## 8. DSP export and safe application

- Generate an Awave A10D export only after validating channel mapping, filter count, coefficient format, gain/headroom, delays, and device limits.
- Show a human-readable change summary and require explicit user confirmation before writing/applying settings to hardware.
- Preserve a backup of the previous DSP configuration where the interface permits it.
- Read-back and compare settings after transfer where technically supported; never claim successful application without confirmation.

## 9. Automation levels

- **Guided (default):** automatic checks, capture sequence, quality control, averaging, AutoEQ, preview, and export, with clear prompts only when user action is required.
- **Expert:** exposes routing, sweep parameters, windows, averaging, smoothing, optimization constraints, and manual overrides.
- **Batch/repeat:** re-run a saved measurement recipe and compare results across sessions, while still stopping on device or quality failures.

## 10. Acceptance criteria

Automation is accepted only when tests demonstrate:
- reliable USB device discovery and reconnection on supported Windows versions;
- correct calibration application for 0° and 90° files;
- repeatable capture and timing behavior on supported hardware;
- automatic detection of clipping, poor SNR, routing mistakes, and invalid timing;
- deterministic AutoEQ output for the same input and settings;
- predicted filter response matching independently calculated biquad response within defined numerical tolerance;
- no correction outside configured driver/crossover limits;
- measurable improvement toward the selected target without excessive boosts or loss of headroom;
- reproducible before/after verification and recoverable project history.

## Implementation priority

1. USB microphone discovery, calibration, level/SNR checks, stable recording, and guided capture.
2. Measurement validity and repeatability gates.
3. Target-curve and 31-band AutoEQ engine with numerical tests.
4. Guided multi-driver and L/R workflow.
5. Phase/time alignment and verification.
6. DSP export, read-back, and one-click reporting.

Do not sacrifice measurement validity for a superficially one-click workflow. Automation must stop and explain when the input data are not trustworthy.
