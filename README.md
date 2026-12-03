# AwaveSQ

Windows desktop application for automotive audio measurement and tuning.

## Current development build: 0.9.2-alpha

This development build includes per-speaker measurement and AutoEQ, independent post-EQ MMM validation, corrective PEQ re-optimization, two-marker dual-channel Sweep capture, reference-relative impulse/phase/group-delay analysis, crossover-phase delay recommendations, and an AEC-independent export package for the stock Awave DSP PC Tool. Physical validation in the vehicle and direct DSP protocol/AEC decoding remain outstanding; normalized MMM still does not replace absolute SPL calibration.

### Implemented

- Enumerate audio input and output devices with host API and device information.
- Select a USB microphone input and an audio output device independently.
- Record a three-second raw WAV diagnostic capture and report peak/RMS levels and clipping.
- Load and validate two-column microphone calibration files for 0° and 90° orientation.
- Interpolate calibration corrections on a logarithmic frequency axis.
- Generate periodic pink noise and perform simultaneous mono duplex playback/capture.
- Calculate a power-spectrum transfer estimate from paired input/output data and average multiple spectral segments.
- Apply the selected microphone calibration to the MMM response.
- Display the normalized response and save the raw microphone recording as WAV plus frequency-response data as CSV.
- Create/open named measurement projects in a user-selected parent directory; maintain a project manifest and persist the active project between launches.
- Save MMM WAV/CSV captures in speaker-specific subfolders inside the active project; archive imported REW response files with explicit speaker assignment.
- Save diagnostic recordings and REW export packages inside the active project when one is selected.
- Use a compact left-side workflow navigator with nine page-aligned stages: project, vehicle/speakers, microphone, source measurements, target/crossover, AutoEQ/DSP transfer, post-EQ validation, level alignment, and sweep summation. Navigation gates follow the actual QTabWidget page order and unlock only after prerequisites are met.
- Select one of the configured loudspeakers directly on a detailed, scalable top-view passenger-car illustration. The vehicle has a tapered body silhouette, bonnet, windscreen, cabin glazing, seats, console, wheels, mirrors, lights and rear section. Seven independent speaker hotspots support hover highlighting, click selection and visible selected state: left/right A-pillar widebands, left/right front-door midbass drivers, provisional left/right rear-door positions (rear models not specified), and the trunk subwoofer.
- Associate each MMM or imported REW response with the selected speaker and prevent accidental reuse of a response or stale MMM export after switching speakers or projects.
- Experimental AutoEQ with up to 31 RBJ peaking filters, 1/12-octave smoothing before fitting, frequency-dependent Q ceilings (6 below 80 Hz, 5 from 80–200 Hz, 4 from 200–2000 Hz, 3 above 2 kHz), joint boost/cut fitting, per-filter limits of +6/−15 dB and conservative preamp attenuation based on the complete cascade peak. Default input-peak assumption is 0 dBFS with 1 dB clipping margin.
- Independent post-EQ validation stage: capture a new physical MMM after transferring the complete crossover and PEQ set to the DSP; compare the measured response with the locked target using 1/12-octave smoothing and band tolerances (20–200 Hz ±1.5 dB, 200 Hz–10 kHz ±1 dB, 10–20 kHz ±1.5 dB). Acceptance uses the 95th percentile of absolute residual error in each covered band, not isolated narrow peaks. If the first control fails, a second MMM is required; the P95 difference between repeated measurements must be ≤1 dB before corrective PEQ is enabled. Unstable repeat measurements block correction.
- If validation fails, reconstruct the estimated pre-PEQ response from the independent measurement and currently applied PEQ cascade, then re-optimize the complete PEQ bank (up to 31 filters) as a replacement set. The user must transfer the new full set to the DSP and repeat the physical validation; no automatic pass is declared from the predicted curve.
- Validation MMM records are stored in the project measurement log and per-speaker validation history. A clipped input or missing microphone calibration blocks acceptance. Because MMM is normalized to a fixed speaker reference band, this stage validates relative frequency-response shape only; it does not certify absolute SPL or a constant overall level offset, which remain separate SPL/gain-matching tasks.
- Experimental magnitude-only acoustic crossover synthesis with automatic candidate comparison across supported Linkwitz–Riley, Butterworth and Bessel targets (12–48 dB/oct). The engine searches family, order and cutoff; fits only the one-octave transition slope (HPF: Fc/2–Fc; LPF: Fc–2Fc); quantizes the selected biquad cascade and rejects candidates whose local RMS error exceeds 3 dB. Canonical Linkwitz–Riley section Q topology is used for LR2/LR4/LR6/LR8. Digital sections are grouped into logical HPF/LPF results in the UI.
- Unit tests for calibration parsing/interpolation, pink-noise generation, synthetic MMM spectrum analysis, project management and vehicle speaker mapping.

MMM measures the complete active signal path. If the goal is to calculate replacement HPF/LPF/PEQ settings from the driver's acoustic response, bypass the existing DSP filters on that channel while measuring, retaining only necessary protection. If existing filters remain active, the calculated sections are incremental to that measured chain and must not be treated as replacements.

### Per-speaker tuning state and level matching

- Measurement traces, target curves and crossover settings are stored separately for each selected speaker in the project manifest. Switching speakers restores that speaker's own measurement and target; derived crossover and PEQ results must be recalculated after switching.
- Initial crossover settings are speaker-specific: CDT ES-02A HPF 400 Hz with LPF disabled; front midbass 70–400 Hz; subwoofer 20–70 Hz. Rear-fill 300 Hz–5 kHz is a provisional starting point only.
- Common level matching requires absolute SPL readings for all five primary components (right/left CDT, right/left midbass and subwoofer) measured with the same master volume, test signal and microphone position. The quietest component defines the attainable common target; the other channels are attenuated only, never boosted. Normalized MMM is not used to infer absolute SPL.

### MMM limitations in this alpha

- The displayed MMM curve is normalized to a driver-appropriate reference band (wideband/rear: 500–1000 Hz; midbass: 150–300 Hz; subwoofer: 30–60 Hz). It is a relative response, not an absolute SPL measurement.
- MMM is magnitude-only. It does not produce impulse response, phase, group delay or acoustic delay.
- The first implementation uses one microphone input channel and one output channel.
- For duplex capture, input and output devices must use the same PortAudio Host API (for example, both WASAPI).
- It requires the user to keep the playback level fixed and move the microphone slowly through the listening-area region.
- The application does not yet calculate a trustworthy SNR or automatic repeatability score. A successful capture alone does not certify measurement quality.
- The acoustic transfer includes the playback chain, loudspeaker, cabin and microphone. Use the same playback route and system settings when comparing measurements.
- Physical validation against REW and repeated in-car measurements is still required before treating the MMM result as a reference-grade measurement.

### Guided automation assistant

The left workflow sidebar includes a rule-based Tuning Assistant. It evaluates project, speaker, microphone/calibration, source MMM, target/crossover, AutoEQ, independent validation, level alignment and Sweep completion. It points to the earliest incomplete stage and surfaces known blockers. Missing information is treated as incomplete rather than successful.

The assistant does not change DSP settings, start audio capture, or infer measurement quality metrics that are not available. The current UI quality gate checks recorded input clipping and audio callback warnings; full SNR estimation, automatic retry orchestration, calibration identity matching, and DSP-state read-back remain future work.

### Crossover-local acoustic summation

Sweep summation is calculated as four independent two-driver pairs: left wideband/midbass, right wideband/midbass, left midbass/subwoofer, and right midbass/subwoofer. Each curve is restricted to one octave centered on its acoustic crossover. Left and right channels and unrelated driver bands are never combined into a single full-range sum. The result remains a prediction based on the captured stationary measurements and is not a substitute for post-adjustment verification.

### Remaining work and limits

- Full cross-band acoustic summation prediction/optimization and automatic global delay solving across all channels.
- Persistent measurement-history browser and advanced project/session editing.
- Direct DSP communication protocol and verified decode/encode of the proprietary `UserPreset.aec` container. The independent parameter export and clipboard/keyboard fallback do not depend on AEC reverse-engineering.
- Physical validation of the sweep timing and phase results with the Awave A10D, EM-01 and the installed loudspeakers.

### Sweep, acoustic timing reference and phase analysis

The Sweep engine uses the fixed seven-step order: right CDT ES-02A, left CDT ES-02A, front midbass L→R, rear speakers L→R, then subwoofer. The right CDT remains the acoustic reference on output R. The measured sweep is sent on L for steps 2–7; for the first right-CDT measurement both sweep and markers use R. Before advancing, the UI requires confirmation that previously measured L-channel speakers are muted. Repeats are allowed; steps cannot be skipped.

Two identical acoustic markers are placed before and after each sweep. Their separation estimates playback/capture clock drift; the recording is resampled to the output timebase before deconvolution. The project stores the input WAV, frequency response, impulse response, phase, group delay, arrival delay relative to the right CDT and drift estimate. If the two markers cannot be detected within the configured tolerance, the measurement is rejected rather than reported as fully time-corrected.

Phase recommendations compare the measured drivers at their crossover frequencies: wideband/midbass around 400 Hz and subwoofer/midbass around 70 Hz by default. The phase-cycle solution is selected using the measured arrival-time difference. Recommendations are relative (delay reference or measured channel); they are not automatically written to the DSP.

### First MMM test

1. Install and launch AwaveSQ.
2. Open **01 Проект**, enter a project name, choose the parent folder and create the project (or open an existing AwaveSQ project).
3. Open **02 Автомобиль и динамики** and click the exact loudspeaker on the vehicle map. The selected speaker is then carried into MMM and measurement metadata.
4. Connect the Eversolo EM-01 (or another supported USB measurement microphone).
5. Open **03 Микрофон**, refresh devices and select the microphone input. Choose 48 kHz and one input channel.
6. Load the correct 0° or 90° calibration file.
7. Open **04 Измерение MMM**, select the active output device. The speaker selection is already applied from the vehicle map.
8. Set a conservative amplifier/system volume first. The periodic test signal defaults to -3 dBFS peak; check safe speaker and amplifier limits.
9. Select the speaker preset (100/80/50 averages) or enter a custom average count. The record-sample value is a safety limit; capture stops automatically after the selected number of averages. Start MMM and slowly move the microphone between the ears. Do not change volume or routing during the measurement.
10. Inspect the response graph. The MMM display uses the speaker-specific reference band listed above. WAV and CSV files are saved in the active project under `Measurements/MMM/<speaker>`.

The selected speaker determines the project subfolder and is recorded in the project measurement log. Rear speaker positions are provisional on the schematic and rear speaker models remain user-configurable; do not infer their exact model or mounting position. It does not automatically mute or isolate other DSP outputs. Mute all non-target speakers manually before capture. If the input and output devices cannot be opened as a duplex pair, choose matching Host API entries for both devices.

### Build

The Windows x64 installer is produced by GitHub Actions. Unit tests run before packaging.

### Export MMM for REW comparison

After a successful MMM measurement, use **Экспорт пакета для REW** to create a ZIP archive. The package contains:

- Synchronized stereo IEEE-float32 WAV: channel 1 is the exact digital stimulus sent to the output, channel 2 is the raw microphone input.
- Separate float32 WAV files for the stimulus and microphone input. Samples are not normalized, resampled, compressed or denoised during export.
- Three two-column frequency/magnitude text files (raw, microphone-calibrated and speaker-band normalized), limited to 20 Hz–20 kHz. They contain no phase column because MMM does not measure phase.
- `metadata.json` with device/host API, sample rate, duration, signal levels, calibration selection, segment count and capture warnings.
- The selected microphone calibration file, when its source file is still accessible.

In REW, import a response text file as a frequency response for magnitude comparison. The WAV files are source recordings, **not** impulse responses; do not load them as IRs or infer phase, group delay or acoustic delay from MMM. The stereo channel order is documented in metadata. For an algorithm comparison, analyze the same captured signal/reference pair with both systems; for a full system comparison, perform matched MMM measurements with unchanged playback routing, volume and microphone movement procedure.


### MMM RTA profile (GD Projects / REW method)

- Periodic pink-noise sequence: exactly 65,536 samples (64k), non-uncorrelated mono sequence.
- Analysis FFT: 65,536 samples (64k); rectangular window; hop 4,096 samples, equivalent to 93.75% overlap.
- Averaging stops after the selected number of valid FFT frames: 100 for tweeters/widebands, 80 for midbass/midrange and 50 for subwoofer. The user can select a custom count from 2 to 500.
- The UI displays the expected acquisition time calculated from FFT length, hop size, averaging count and sample rate. The record-sample setting is a safety limit; capture ends automatically when the requested averages have been acquired.
- Stimulus level is specified as peak dBFS (default -3 dBFS as in the source methodology). Set the vehicle system volume conservatively first; the software cannot infer acoustic SPL from digital dBFS.
- Microphone procedure: driver seated in listening position, microphone pointed upward with the matching 90-degree calibration, slowly moved between ears with circular movement around each ear. Measure one active loudspeaker at a time; mute all other outputs.
- The application stores synchronized stereo IEEE-float32 WAV: channel 1 is the digital output reference and channel 2 is raw microphone input. MMM remains magnitude-only and cannot provide phase or delay.


### Experimental AutoEQ and acoustic crossover engine

The first calculation engine is now present and connected to the interface:

- Load an in-car response from MMM or import a REW-style FRD/TXT/CSV magnitude trace.
- Load a custom target response or use a flat 0 dB target. Measured and target shapes are re-normalized inside the active speaker passband before target-level selection and AutoEQ.
- Optimize up to 31 RBJ peaking sections. Positive and negative gains are both allowed and fitted as one cascade; each positive PEQ gain is capped at +6 dB. The response is calculated from the complex product of the biquad transfer functions. Preamp attenuation is sized against the maximum magnitude gain of the complete cascade on a dense logarithmic frequency grid.
- Display the measured, target and predicted responses, the selected PEQ values, the residual RMS error, maximum EQ lift and a recommended preamp attenuation.
- For an acoustic crossover, enable the required HPF and/or LPF and set an approximate starting frequency. The application automatically compares supported families and slopes and optimizes the cutoff. When both HPF and LPF are enabled, their digital sections are jointly optimized against the combined acoustic target rather than sequentially fitted.
- AutoEQ operates only between the enabled crossover boundaries. Its target includes the intended acoustic crossover magnitude, so PEQ does not try to flatten or undo the designed transition. An unchecked LPF does not limit the high-frequency edge.
- The user-confirmed target level is locked before crossover synthesis. Changing HPF/LPF invalidates only crossover and downstream PEQ calculations; it does not recalculate or shift the target level.
- The ideal acoustic crossover curve is normalized to 0 dB median gain in its defined passband before digital-filter optimization. The crossover may add frequency-dependent roll-off at band edges, but it may not introduce a constant gain offset in the passband. A regression check rejects any residual passband shift greater than 0.10 dB.

Important limits of this first iteration:

- Acoustic crossover synthesis itself still optimizes magnitude only. The separate Sweep engine now measures phase, group delay and arrival relative to the acoustic reference; phase-based delay recommendations are calculated at crossover points, but full multi-way summation optimization is not implemented.
- Automatic candidate search currently covers Linkwitz–Riley, Butterworth and Bessel. Other alignments are not implemented. Phase alignment is evaluated by the Sweep stage, not by the magnitude-only crossover optimizer.
- Null rejection based on multi-position repeatability, advanced regularization, optimizer confidence scoring and direct DSP A10D export remain future work.
- The optimizer is experimental and requires matched REW comparisons and physical validation in the vehicle before relying on its filters for final tuning.


### Acoustic timing reference and impulse-response measurements

The sweep/impulse-response workflow must use a dedicated acoustic reference output, separate from the measurement output. The default reference is the **right channel (R)** routed only to the right reference wideband driver (the right CDT ES-02A in the default car-audio profile). The reference output remains active during every measurement and reproduces the acoustic timing marker. The **left channel (L)** carries the measurement sweep and is routed in the DSP input matrix to the ordinary speaker outputs.

DSP routing for this measurement mode:

- DSP input R → reference-driver output only.
- DSP input L → all measurement-capable speaker outputs; never route L to the reference-driver output.
- During an individual-driver measurement, unmute only the selected measurement driver plus the reference driver. Mute every other speaker output in the DSP.
- To measure the reference driver itself, send its sweep on R (or the documented combined output mode) while all other speaker outputs remain muted.
- For every other driver, send the sweep on L and the timing marker on R. Keep the reference driver active throughout.
- Disable DSP noise gates or other signal-dependent muting that could alter the marker or impulse response.

The application should expose the reference output and reference driver as explicit project settings, defaulting to R / right CDT ES-02A, and show the required routing/mute state before each sweep. It must not silently assume that the DSP matrix matches the requested routing: until a supported DSP control protocol exists, the user confirms the routing in the DSP software.

For USB microphones, the sweep engine should support acoustic-reference clock-drift correction using markers before and after the sweep, when the selected measurement method and marker detector support it. The two markers allow estimation and correction of the playback/capture clock-rate mismatch; a single marker only establishes the time origin and does not by itself correct clock drift. The UI must report when drift correction was unavailable or unreliable rather than presenting the resulting timing as fully corrected.

This timing-reference procedure applies to **sweep / impulse-response / phase / delay measurements**, not to MMM. MMM is a long-term magnitude measurement and must not be used to infer impulse timing, phase or group delay. MMM routing remains a separate workflow; its one-driver-at-a-time rule still applies, but it does not need the acoustic timing marker.

The planned alignment analysis should retain each driver's impulse response and timing relative to the same reference. It should support comparing impulse start/peak, polarity and phase around crossover regions, and calculating relative delay suggestions. Delay recommendations must distinguish time alignment from phase alignment: for mid/high drivers evaluate arrival-time alignment and crossover phase; for subwoofer-to-midbass alignment prioritize phase agreement around the crossover rather than assuming physical distance or impulse-start alignment is sufficient.

Reference methodology: [GD Projects — настройка задержек и согласование ФЧХ с USB-микрофоном](https://gdprojects.ru/caraudio-tuning-process-time-alignment-usb/).

## Build validation

The Windows beta workflow validates the test suite before packaging the application. The AutoEQ headroom regression test verifies the per-filter boost ceiling and estimated output peak independently of the optimizer convergence status.


## Руководство пользователя

Русскоязычное руководство находится в [docs/USER_MANUAL_RU.md](docs/USER_MANUAL_RU.md). Это рабочая редакция, которая обновляется по мере стабилизации функций и интерфейса. PDF-версия будет подготовлена после завершения проверки последовательности операций.


### Target-level coverage safeguards

Automatic target-level fitting evaluates a fixed logarithmic frequency grid. It reports both measurement coverage and the percentage that fits the configured PEQ gain limits. Interpolation is restricted to adjacent measurement points no more than 1/6 octave apart; internal gaps and unsupported edges count as unmeasured. The 85% threshold is a level-feasibility gate, not a guarantee of final PEQ fit.


### Workflow and quality assurance

See [docs/WORKFLOW_AND_QA_SPEC.md](docs/WORKFLOW_AND_QA_SPEC.md) for the nine-stage setup sequence, result invalidation rules, measurement protocol, and pre-release QA checklist.
