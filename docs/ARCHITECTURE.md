# AwaveSQ architecture and separation plan

## Target dependency direction

```text
UI (Qt widgets, presenters, view controllers)
              |
              v
Application (use cases, workflow orchestration, ports)
              |
       +------+------+
       |             |
       v             v
Domain           Core DSP
(models,        (deterministic
units, rules)   numerical algorithms)
       ^             ^
       |             |
       +------ Infrastructure
              (audio devices, files,
               projects, REW, DSP I/O)
```

The dependency rule is strict:

- `domain` and `core` must not import Qt, Matplotlib, `main.py`, or UI modules.
- `application` owns use-case orchestration and depends on domain/core contracts, not UI.
- `infrastructure` implements application ports for hardware and persistence.
- `ui` may depend on application interfaces and presentation DTOs. It must not own DSP mathematics.
- `main.py` is only the composition root: create the application, assemble the window and start the event loop.

## Current migration state

The first UI extraction pass is in progress:

- Qt shell and theme: `awavesq/ui/shell.py`, `theme.py`.
- Frequency plot presentation: `awavesq/ui/frequency_plot.py`.
- Async audio workers: `awavesq/ui/workers.py`.
- Project/device/calibration interactions: `project_controller.py`.
- Speaker workflow interaction: `speaker_controller.py`.
- MMM capture interaction: `measurement_controller.py`.
- EQ/crossover/DSP transfer interaction: `eq_controller.py`.
- Sweep/phase interaction: `phase_controller.py`.
- Absolute SPL alignment interaction: `level_alignment_controller.py`.
- Post-EQ validation interaction: `validation_controller.py`.

The former monolithic `main.py` has been reduced to the Qt composition root and navigation shell. This does **not** mean the architecture migration is complete: the extracted UI controllers still contain some workflow orchestration and call numerical modules directly.

## Required next migrations

1. Introduce application use cases for MMM capture, sweep capture, EQ optimization, crossover selection, post-EQ validation, SPL alignment and DSP export.
2. Move workflow state and immutable request/result DTOs into domain/application contracts.
3. Move remaining numerical modules into `awavesq/core` without changing their numerical behavior; keep compatibility wrappers until callers are migrated.
4. Keep hardware, project-file and DSP transport operations behind infrastructure adapters.
5. Add contract, parity and import-boundary tests before removing compatibility paths.

## Non-regression requirements

- Preserve current numerical algorithms during structural extraction.
- Prove numerical equivalence with deterministic synthetic fixtures and regression tests.
- Keep explicit units in public contracts and reject ambiguous or invalid measurement states.
- Do not interpret normalized MMM as absolute SPL, phase, impulse response or delay.
- Separate software unit tests, GUI tests, audio-device tests, DSP tests and in-vehicle validation.
- Never claim hardware or vehicle validation based only on CI.

## Data safety

No historical user recordings, microphone calibration files or measurement data are bundled in the repository. Structural refactoring must not delete user project folders or measurement data. Calibration parsers and calibration tests are source code and remain part of the application.

### Numerical core extraction progress

The following deterministic calculation modules now live under `awavesq/core`:

- `filters.py`, `autoeq.py`, `advanced_eq.py`
- `level_matching.py`, `validation.py`, `target_profiles.py`
- `phase_optimizer.py`

Legacy top-level module paths remain as compatibility re-exports so existing callers and tests continue to work while imports migrate. The application DSP service imports the new core modules directly. Sweep value objects (`SweepStimulus`, `TimingMarkers`, `SweepAnalysis`) now live in `awavesq/domain/sweep.py`; audio capture and file handling remain outside the domain model.

### Dependency-inversion progress

The application layer now defines `MeasurementPort` and `ProjectPort` in
`awavesq/application/ports.py`. `MeasurementService` and `ProjectService`
depend on these contracts rather than importing concrete device or project
adapters. Implementations are assembled by
`awavesq/infrastructure/bootstrap.py` and injected by the composition root.
UI workers receive the measurement service explicitly.

Sweep has been split into:
- immutable value objects in `awavesq/domain/sweep.py`;
- deterministic signal generation, analysis, phase and coherent-sum algorithms
  in `awavesq/core/sweep.py`;
- full-duplex sound-device capture in
  `awavesq/infrastructure/audio/sweep_capture.py`;
- saved-analysis loading in
  `awavesq/infrastructure/projects/sweep_repository.py`.

MMM result contracts and the speaker reference-band policy now live in
`awavesq/domain/mmm.py`. MMM spectral analysis remains in core, with hardware
capture and persistence behind infrastructure adapters.

Remaining work includes calibration-file parsing, DSP transfer/export,
remaining project and audio adapters, and migration of all legacy imports to
the new contracts. The architecture is therefore still in migration; the
compatibility modules are intentional and must not be removed until all
callers and regression tests have moved.
