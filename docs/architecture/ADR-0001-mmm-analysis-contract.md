# ADR-0001: UI-independent MMM analysis contract

- **Status:** Partially implemented (MMM numerical analysis extracted; capture and persistence remain in the legacy adapter)
- **Date:** 2026-12-03
- **Scope:** First production extraction slice for MMM. The numerical analysis path now delegates to a UI- and hardware-independent core module; capture and persistence remain in the legacy adapter.

## Context and current implementation

The legacy facade in `awavesq/mmm.py` still combines capture and persistence responsibilities, but its numerical analysis has been extracted to `awavesq/core/mmm_analysis.py`:

- `list_output_devices()` calls `sounddevice.query_devices()` and `query_hostapis()`.
- `generate_periodic_pink_noise()` creates the deterministic 65536-sample stimulus.
- `awavesq/core/mmm_analysis.py:analyze_mmm_samples()` is now the pure calculation boundary. It consumes paired input/output sample arrays and an immutable `MmmAnalysisConfig`, calculates averaged power spectra, maps them to 1/48-octave centers, applies microphone calibration, and normalizes to the median in a reference band.
- `awavesq/mmm.py:analyze_mmm_recording()` remains as a compatibility wrapper. Its public arguments and four-item return tuple are preserved; it converts the legacy calibration object to config points and delegates to the core.
- `capture_mmm()` validates devices, opens a duplex `sounddevice.Stream`, runs callbacks, collects samples, invokes analysis, builds capture diagnostics, and writes WAV/CSV files.

The legacy module still imports `sounddevice`, `scipy.io.wavfile` and `pathlib` for capture and persistence, so importing the legacy facade still loads hardware dependencies. The extracted core module imports NumPy and the dependency-free DTOs only. It returns a validated `MmmAnalysisResult` including calibrated response and the median reference level. The legacy facade converts that result back to its original three-array-plus-count API.

## Current call graph

- `main.py` imports `capture_mmm`, `list_output_devices`, and `reference_band_for_speaker` from `awavesq.mmm`.
- `MmmWorker` in `main.py` calls `capture_mmm(...)` from a Qt worker thread.
- The MMM tab collects record sample limit, averaging count, selected sample rate, stimulus peak level, microphone calibration and speaker-specific normalization band.
- `start_mmm()` selects calibration and derives the normalization band using `reference_band_for_speaker()`; it stores a capture-context dictionary including calibration source/orientation, FFT length, window, overlap and normalization band.
- `awavesq/projects.py` persists a JSON manifest with `project_format_version: 1` and a `measurements` list.
- MMM WAV/CSV exports are separate files. The CSV columns are `Frequency_Hz,Raw_transfer_dB,Calibrated_transfer_dB,Normalized_response_dB`.
- `awavesq/validation.py` treats MMM as a reference-normalized magnitude response and does not establish absolute SPL.

## Dependency map for the measurement and DSP workflows

The current composition root is `main.py`. It imports the Qt UI, Matplotlib canvas, audio modules, project persistence and the calculation modules directly. This is the present call/dependency map (not the proposed target architecture):

| Workflow | Current entry/call path | Mixed responsibilities / boundary to extract |
|---|---|---|
| MMM | `main.py:MmmWorker` → `awavesq.mmm:capture_mmm` → `analyze_mmm_recording`; calibration via `awavesq.calibration:CalibrationCurve`; export via `awavesq.rew_export:export_mmm_rew`; manifest via `awavesq.projects:add_measurement` | `mmm.py` combines device discovery, playback/capture, numerical analysis and WAV/CSV persistence. The pure analysis function is currently inaccessible without importing `sounddevice` because the import is module-level. |
| Sweep | `main.py:SweepWorker` → `awavesq.sweep:capture_sweep` and `analyze_sweep_recording`; later phase/coherent-sum helpers from `sweep.py` | `sweep.py` combines stimulus construction, deconvolution/analysis, device capture, WAV/NPZ/JSON persistence and coherent-sum calculations. Split pure stimulus/analysis/phase math from capture and storage; preserve sweep timing/reference semantics. |
| AutoEQ | `main.py` calls `awavesq.autoeq:optimize_peq`; optimizer uses `awavesq.filters:Biquad`, `design_biquad` and `cascade_response` | Primarily numerical, but NumPy/SciPy-backed. Keep optimizer input/output models independent of UI; isolate DSP serialization/quantization at the application or adapter boundary. |
| Crossover | `main.py` calls `awavesq.filters:acoustic_crossover_target`, `synthesize_acoustic_crossover`, `synthesize_acoustic_bandpass` and `auto_select_acoustic_crossover` | Numerical synthesis and optimization currently live together in `filters.py`. The UI should pass explicit driver/crossover constraints and render returned solutions; no crossover formula changes are part of this contract task. |
| Post-EQ validation | `main.py` calls `awavesq.validation:compare_post_eq_response` and `reoptimize_from_validation`; the latter calls `autoeq.optimize_peq` | Validation currently depends directly on AutoEQ. Keep comparison/report DTOs independent and treat the measured response as reference-normalized MMM, not absolute SPL. |
| Calibration / response import | `awavesq.calibration:load_calibration` / `CalibrationCurve.correction_at`; `awavesq.curves:load_frequency_response`, `normalize_response`, `interpolate_response` | File parsing belongs at an import adapter; interpolation and correction are deterministic numerical operations. Preserve current log-frequency interpolation and zero correction outside calibration coverage unless a separately reviewed behavior change is approved. |
| Project persistence | `awavesq.projects:create_project`, `load_project`, `write_project_manifest`, `add_measurement` | Filesystem and JSON manifest operations belong behind a repository adapter. Current manifest format is version 1 and must remain compatible. |

Relevant import evidence: `main.py` directly imports all of the above modules and also imports PySide6 and Matplotlib. `sweep.py` imports NumPy, SciPy signal processing, WAV I/O, threading and filesystem modules. `filters.py` and `autoeq.py` use NumPy/SciPy optimization. `validation.py` imports AutoEQ. This confirms that the present code is not yet a layered application/core architecture.

## Decision

Use the dependency-free DTOs in `awavesq/core/mmm_contracts.py` as the stable boundary:

- `MmmAnalysisConfig` defines sample rate, segment length, hop length, reference band and optional calibration points.
- `MmmAnalysisResult` defines frequency and raw/calibrated/normalized magnitude arrays, segment count, sample rate, reference band and the calibrated median level used for normalization.
- `MmmCaptureRequest` defines device-agnostic input/output identifiers, record length, averaging count and stimulus peak level, and carries one `MmmAnalysisConfig` so capture and analysis cannot silently diverge on sample rate, segment length or hop length. Device identifiers are opaque to the core.

The contracts use Python scalars and immutable tuples, not Qt, NumPy, SciPy, sounddevice, Matplotlib, filesystem paths or UI widgets. Adapter ports are declared separately in `awavesq/core/mmm_ports.py`. The numerical engine in `awavesq/core/mmm_analysis.py` is permitted to use NumPy for deterministic array/FFT operations, but does not import UI, audio-device, plotting or persistence modules. `MmmCapturedAudio` is generic over the sample-buffer type, allowing a production adapter to supply NumPy arrays and a test adapter to supply synthetic tuples. This keeps the application boundary independent of a particular array library.

## Units and semantics

| Field | Unit / meaning |
|---|---|
| `sample_rate_hz` | Samples per second (Hz); current MMM minimum is 8000 Hz. |
| `segment_length_samples`, `hop_length_samples`, `record_samples` | Integer sample counts. |
| `frequencies_hz`, calibration-point frequency | Hz; positive and strictly increasing for response axes/calibration points. |
| Raw, calibrated, normalized response | dB magnitude transfer values, not phase or impulse response. |
| Calibration correction | dB added to raw transfer response; outside calibration coverage the current calibration implementation applies 0 dB correction (no extrapolation). |
| `stimulus_peak_dbfs` | Digital peak level in dBFS; current allowed range is -30.0 to -0.1 dBFS. |
| `normalization_band_hz` | Positive increasing frequency interval in Hz. Default 500–1000 Hz; speaker presets may select 150–300 Hz (midbass) or 30–60 Hz (subwoofer). |
| `normalization_reference_level_db` | Median calibrated response in the selected normalization band. |

Normalization is `calibrated_response_db - median(calibrated_response_db in reference band)`. A normalized MMM response describes spectral shape only; it is not absolute SPL and cannot establish absolute level matching between drivers.

The existing implementation uses a rectangular window, 65536-sample FFT segments, 4096-sample hop (93.75% overlap), power-spectrum ratio, 1/48-octave display centers, and median reference-band normalization. These are compatibility facts, not permission to change them during extraction.

## Adapter boundaries

1. **Audio capture adapter** implements `MmmAudioCapturePort.capture(MmmCaptureRequest)`. It owns device enumeration, host API compatibility checks, device settings validation, stimulus playback, duplex stream lifecycle, callbacks, cancellation and captured sample buffers. It returns `MmmCapturedAudio` with paired input/output-reference buffers and capture diagnostics.
2. **MMM analysis service** is implemented as `analyze_mmm_samples(input_signal, output_reference, config)`. It accepts captured buffers plus `MmmAnalysisConfig` and returns `MmmAnalysisResult`. It imports NumPy for FFT operations but does not import or call audio, UI, plotting or filesystem APIs.
3. **Project measurement repository** implements `MmmMeasurementRepository.save_mmm(...)`. It owns directory creation and persistence of WAV, CSV and manifest entries. The application service supplies measurement metadata and result data; the repository retains manifest version 1 and CSV/WAV compatibility.
4. **Qt worker/UI** owns user interaction and progress presentation only. It constructs application requests and renders result DTOs; it must not contain spectrum math.

Invalid configuration/data should raise domain-level `ValueError`. Hardware and persistence adapters translate their own failures into explicit capture/storage errors. Non-fatal callback warnings and capture diagnostics belong to the capture result, not the pure analysis result.

## Compatibility and migration

- Keep `capture_mmm(...)` callable as a compatibility facade during migration.
- Preserve the existing `MmmResult` fields, REW export expectations, WAV stereo channel order (output reference first, microphone input second), CSV column names, project manifest version 1 and measurement directory layout.
- Do not silently reinterpret normalized MMM as absolute SPL.
- Do not change pink-noise seed/level, FFT size, window, hop, frequency centers, calibration sign/interpolation, reference-band median or smoothing in the extraction PR.
- The proposed tuple-based result contract can be adapted to/from existing NumPy-based `MmmResult`; this ADR does not require an immediate rewrite of every consumer.

## Consequences

- The stable MMM analysis boundary is independent of the current Qt UI and audio backend.
- The extracted analysis module can be imported and tested without initializing an audio device or importing sounddevice.
- Existing UI, project and REW export code can migrate incrementally through a compatibility facade.
- A follow-up implementation PR must prove numerical equivalence with deterministic synthetic fixtures before changing the capture path.

## Verification status

The contract DTOs and pure MMM analysis extraction are implemented on the feature branch. Synthetic regression tests cover flat-gain recovery, 1/48-octave spacing, calibration interpolation/no-extrapolation, invalid buffers, legacy API compatibility and import boundaries. CI is the required execution gate; no local run is claimed. Capture lifecycle, persistence and Qt orchestration remain in the legacy module. No audio hardware, DSP or in-vehicle validation is claimed.
