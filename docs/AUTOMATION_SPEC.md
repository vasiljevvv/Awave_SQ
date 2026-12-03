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

## 2. Measurement methods and guided workflow

Provide a single prominent **Start measurement session** action with an expert mode for manual control. The application must treat MMM and logarithmic sweep as distinct methods with different purposes, data models, and validity rules.

### 2.1 MMM — primary method for frequency-response work

MMM (Moving Microphone Measurement) is the default and primary method for measuring in-car frequency response and performing tonal-balance correction.

- Play a suitable continuous test signal, normally periodic pink noise, while the microphone is moved through the defined listening-area measurement region.
- Capture and accumulate multiple spectral observations over the measurement interval; calculate the averaged response using a documented, repeatable averaging method.
- Provide configurable measurement duration, averaging/settling behavior, spectrum resolution, and display/analysis smoothing.
- Preserve the raw or minimally processed spectral observations and each individual pass; never retain only the final smoothed curve.
- Support repeated MMM passes, comparison of pass-to-pass repeatability, and averaging of compatible passes.
- Provide separate measurements for left, right, individual drivers, and combined system, with explicit routing and channel labels.
- Include microphone-position guidance and a visual description of the recommended movement region. Where supported, monitor input level and movement consistency; do not claim precise position tracking unless suitable sensors or validated tracking are available.
- Use MMM as the primary input for target-curve comparison and AutoEQ. It may also verify tonal balance after crossover and delay changes.
- Do not derive impulse response, absolute arrival time, acoustic phase, or inter-driver timing from moving-microphone averaged data.

### 2.2 Logarithmic sweep — timing, phase, and integration

A stationary-microphone logarithmic sweep is the primary method for impulse-response, phase, delay, crossover, and multi-way integration work.

- Capture each driver or DSP output separately with a fixed microphone position.
- Preserve the complete synchronized recording and metadata required to calculate impulse response, frequency response, phase, and group delay.
- Support sweep length, level, frequency range, repetitions, timing-reference mode, and appropriate impulse-response windowing.
- Use identical microphone position, sample rate, routing, and timing-reference configuration for measurements intended for direct phase/time comparison.
- A sweep measurement may provide a frequency response, but MMM remains the default reference for spatially averaged in-car tonal-balance AutoEQ.
- Require a new sweep verification after changing delay, polarity, crossover, or all-pass filters.

### 2.3 Acoustic timing reference — default right CDT ES-02A

Use an REW-style acoustic timing reference as the default timing-reference method. The factory default reference speaker is the **right CDT ES-02A**.

- Provide a dedicated setting showing the selected reference output and speaker name; default it to the right CDT ES-02A.
- For each sweep capture, play a recognizable short acoustic timing-reference signal through the reference speaker before the measurement sweep, then capture the measurement sweep through the selected test driver. Do not assume the reference speaker must emit a continuous simultaneous reference signal during the test sweep.
- Detect the reference event in the microphone recording and use it to establish a common acoustic time origin for the measurement.
- Keep the reference speaker, its DSP output routing, delay, polarity, crossover/EQ state, and physical position unchanged throughout a phase-comparison measurement series.
- Record reference identity and configuration in every sweep measurement's metadata.
- Validate reference detection quality, signal-to-noise ratio, timing consistency, and ambiguity from reflections/noise. Reject or flag captures with unreliable reference detection; offer a controlled retry.
- Warn if the reference speaker is muted, disconnected, clipped, rerouted, or its DSP settings have changed.
- Allow an expert to select another reference speaker when necessary, but never silently change the reference in an existing measurement series.
- If the reference is changed, clearly mark measurements made with different references as not directly comparable until a valid time-origin conversion or new measurement series is performed.
- Do not require an electrical loopback input for the acoustic-reference workflow. An optional electrical loopback mode may be supported separately when hardware provides it.

### 2.4 Session workflow

The guided flow should:
1. Check microphone, calibration, output routing, sample rate, channel assignment, and available headroom.
2. Run a short test signal and verify input level, clipping, noise floor, and usable SNR.
3. Explain microphone position/orientation and display a simple placement guide appropriate to MMM or stationary sweep.
4. Select the correct measurement method automatically from the task: MMM for response/AutoEQ; sweep for phase, impulse, timing, and crossover integration.
5. For sweep tasks, verify the right CDT ES-02A acoustic timing reference before capturing the test driver.
6. Repeat measurements automatically when quality checks fail, with a clear reason and a configurable retry limit.
7. Average only compatible measurements; preserve each raw capture separately.
8. Save the session and measurement metadata automatically.

Measurement types should include MMM, single-position sweep, left/right channel measurements, individual driver measurements, and combined-system verification. The UI must clearly distinguish these methods; MMM data must not be presented as an impulse response or phase measurement.

## 3. Measurement quality gate

Before a measurement can be used for AutoEQ or phase/time analysis, calculate and display:
- clipping and input headroom;
- signal-to-noise ratio and noise-floor contamination;
- repeatability between repeated captures;
- timing-reference validity and clock-drift indicators where supported;
- calibration-file status and frequency coverage;
- channel/routing correctness;
- measurement range and confidence/quality flags;
- for acoustic-reference sweeps: reference-event detection confidence and consistency.

Reject or flag unreliable captures instead of silently generating filters or timing recommendations from them. Allow expert override, but record it in the project.

## 4. Target-curve automation

- Include built-in target profiles, including the AwaveSQ reference profiles (Velvet Abyss and vocal/air variants), plus editable user targets.
- Support independent target curves and crossover regions for subwoofer, midbass, and wideband drivers.
- Preserve explicit anchors, slopes, and crossover constraints; interpolate smoothly in log-frequency.
- Show the target and measured response together, including the correction demand.
- Let users select a target profile and a tuning strength (conservative / balanced / advanced) without requiring manual filter entry.
- Use MMM as the default measurement source for in-car target-curve matching and AutoEQ. Permit sweep-derived response for diagnostic/verification use, clearly labeling its measurement conditions.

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
- Use MMM for left/right tonal-response matching and sweep measurements with the same acoustic timing reference for relative arrival-time and phase comparisons.
- Separate common tonal correction from channel-specific correction.
- Match channel level and broad response while avoiding aggressive correction of seat-specific interference.
- For subwoofer/midbass integration, use synchronized impulse/phase data from stationary sweeps referenced to the same right CDT ES-02A acoustic timing signal; estimate relative delay and polarity and show predicted summation.
- Treat phase alignment as a constrained optimization problem over the actual crossover band, not as a single-frequency phase match.
- Recommend delay, polarity, crossover, and (where justified) all-pass changes with predicted effects.
- Recommend delay and polarity first; treat all-pass filters as an advanced option only when measurements justify them.
- Require a new sweep verification after applying changes, followed by MMM to verify the resulting in-car tonal balance.

## 7. Loudness / equal-loudness compensation

- Provide a separate loudness-compensation module based on ISO 226:2023 equal-loudness contours, not a replacement for the acoustic target curve.
- Apply compensation as an optional layer over the selected target profile; preserve the original target unchanged.
- Support fixed listening-level profiles first and leave the architecture ready for dynamic compensation when a trustworthy SPL estimate is available.
- Provide configurable compensation strength, frequency range, maximum boost/cut, and headroom protection.
- Do not infer actual SPL from the volume-control position alone.
- Re-run AutoEQ calculation with the compensated target when the user explicitly requests a filter set for that profile.

## 8. One-click session and project management

- Autosave every raw measurement, calibration reference, target curve, device configuration, filter set, and processing decision.
- Store measurement method (MMM or sweep), microphone position/movement mode, acoustic timing-reference identity/configuration, sample rate, routing, and quality metrics with every capture.
- Create named measurement sessions and restore the last session after restart.
- Provide one-click export of a complete report: before/after response, target, filters, phase/impulse plots where valid, quality warnings, and settings.
- Keep a complete undo/history log for automated and manual edits.
- Support repeatable presets and comparisons between measurement sessions.
- Mark measurements stale when relevant DSP routing, filters, delay, polarity, crossover, microphone, sample rate, or reference configuration changes; request only the measurements needed to revalidate the affected result.

## 9. DSP export and safe application

- Generate an Awave A10D export only after validating channel mapping, filter count, coefficient format, gain/headroom, delays, and device limits.
- Show a human-readable change summary and require explicit user confirmation before writing/applying settings to hardware.
- Preserve a backup of the previous DSP configuration where the interface permits it.
- Read-back and compare settings after transfer where technically supported; never claim successful application without confirmation.

## 9.1 Tuning Assistant decision engine

The default workflow exposes a persistent assistant in the navigation sidebar. It consumes an explicit project snapshot and returns one next action, its page, blockers, warnings, status, and confidence. The decision engine is pure and deterministic so it can be tested independently of Qt.

- Missing project, speaker, microphone, calibration, measurement, crossover/target, AutoEQ, validation, repeatability, level alignment, or Sweep prerequisites are surfaced in workflow order.
- Known invalid MMM conditions (clipping, invalid routing, inadequate calibration coverage, low SNR when measured, or poor repeatability when measured) block downstream AutoEQ.
- Normalized MMM is explicitly labelled as insufficient for absolute SPL.
- The assistant navigates to the required page but does not silently start playback, alter DSP, or confirm a physical action.
- A recommendation must never be treated as evidence that the underlying measurement or DSP change has succeeded.

Initial UI integration is intentionally conservative. Automatic retries, USB reconnection orchestration, automatic device/calibration matching, live SNR estimation, and hardware read-back are not claimed as implemented until separately tested.

## 9.2 Crossover-local summation

Do not sum all loudspeakers into one full-range complex response. Calculate adjacent two-driver pairs independently around each actual crossover: left/right wideband-to-midbass and left/right midbass-to-subwoofer. Restrict each displayed prediction to the local one-octave crossover region and require measurements from the same microphone position, level, DSP state, sample rate, and acoustic timing reference. The predicted sum is invalidated after any relevant DSP change and must be re-measured after applying a delay/polarity/crossover adjustment.

## 10. Automation levels

- **Guided (default):** automatic checks, method selection, capture sequence, quality control, averaging, AutoEQ, preview, and export, with clear prompts only when user action is required.
- **Expert:** exposes routing, sweep parameters, windows, averaging, smoothing, optimization constraints, timing-reference selection, and manual overrides.
- **Batch/repeat:** re-run a saved measurement recipe and compare results across sessions, while still stopping on device or quality failures.

## 11. Acceptance criteria

Automation is accepted only when tests demonstrate:
- reliable USB device discovery and reconnection on supported Windows versions;
- correct calibration application for 0° and 90° files;
- repeatable MMM capture and averaging behavior;
- repeatable sweep capture and acoustic timing-reference detection using the right CDT ES-02A default;
- stable relative timing across supported hardware and explicit detection of invalid timing;
- automatic detection of clipping, poor SNR, routing mistakes, and invalid timing;
- deterministic AutoEQ output for the same input and settings;
- predicted filter response matching independently calculated biquad response within defined numerical tolerance;
- no correction outside configured driver/crossover limits;
- measurable improvement toward the selected target without excessive boosts or loss of headroom;
- reproducible before/after verification and recoverable project history.


## 8.1 AEC preset diagnostics and report export

Provide a dedicated **AEC Diagnostics** utility in a future Windows build so users can prepare consistent diagnostic packages for analysis of Awave DSP preset files.

- Allow importing one or multiple `.aec` files and assigning optional human-readable labels/notes to each file.
- Preserve every imported original byte-for-byte. Diagnostics must never modify or overwrite source files.
- Generate a ZIP report package containing:
  - original AEC files, with their original filenames;
  - a UTF-8 JSON manifest with file names, byte sizes, SHA-256 hashes, import timestamps, user labels, and application/report version;
  - format-detection results, clearly distinguishing confirmed structure from hypotheses;
  - safe textual metadata and any fields that the parser can reliably decode;
  - when useful, Base64-decoded or decompressed candidate payloads, each clearly labelled with the transformation applied and its validation status;
  - binary comparison results for selected file pairs, including common-prefix/suffix lengths, changed byte ranges, offsets, and concise hex context;
  - optional normalized comparison output that separates likely variable metadata from repeatable structural changes, but only when the classification is evidence-based.
- Support comparison of multiple preset versions and user-defined change descriptions (for example: one PEQ gain changed, delay changed, filter enabled/disabled).
- Include a clear report of parser limitations, unknown regions, checksum/signature uncertainty, and any transformations that failed validation. Never label encrypted, compressed, or unknown data as decoded settings without proof.
- Provide both a human-readable HTML or PDF summary and a machine-readable JSON manifest/diff so the analysis can be continued programmatically.
- Offer a single **Create AEC diagnostic report** action; let the user choose files and destination, then package the results automatically.
- Exclude passwords, account credentials, device identifiers not needed for analysis, and unrelated personal data. Do not attempt to bypass access controls or password protection.
- Keep diagnostic reporting separate from DSP preset writing. Report generation is read-only and must not imply that an AEC file can be edited or safely rewritten.
- Add synthetic test fixtures for identical files, one-byte changes, known field changes, reordered/variable metadata, malformed Base64, and truncated files. Verify hashes and byte offsets against independent test calculations.

This report feature is intended to make future reverse-engineering sessions reproducible: the same source files and report should provide the same hashes, byte-level differences, and parser observations across application versions.

## Implementation priority

1. USB microphone discovery, calibration, level/SNR checks, stable recording, and guided capture.
2. Distinct, validated MMM and sweep capture pipelines; acoustic timing reference with right CDT ES-02A as the default.
3. Measurement validity and repeatability gates.
4. Target-curve and 31-band AutoEQ engine with numerical tests, plus optional ISO 226:2023 loudness compensation.
5. Guided multi-driver and L/R workflow.
6. Phase/time alignment and verification.
7. DSP export, read-back, and one-click reporting.

Do not sacrifice measurement validity for a superficially one-click workflow. Automation must stop and explain when the input data are not trustworthy.


### Phase/polarity optimization

The phase candidate stage is a separate complex-domain operation after Sweep capture. It ranks the four same-side crossover pairs independently and applies quality gates for marker correlation, clock drift, common measured bandwidth, and deep-null exclusion. It does not derive phase from MMM magnitude traces. The search enumerates the A10D's user-confirmed 0–360° Phase Rotation range in 6° steps and evaluates polarity separately. Delay and All Pass remain outside this optimizer. The current constant-phase model has an unavoidable 180° Rotation/polarity equivalence; the UI warns about this. No DSP write or hardware-validated claim is made.
