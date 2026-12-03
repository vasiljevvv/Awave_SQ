# Architecture

## Layering

AwaveSQ is being migrated toward strict separation of presentation, application use cases, domain models, deterministic calculations and external-system adapters.

- awavesq/ui: Qt presentation, view state and user interaction.
- awavesq/application: use cases and ports; no Qt or concrete infrastructure dependencies.
- awavesq/domain: application data models and invariants.
- awavesq/core: deterministic calculations independent of hardware, files and UI.
- awavesq/infrastructure: audio devices, filesystem persistence, import/export and external adapters.
- main.py: composition root; it creates concrete services and injects them into UI controllers.

## Calibration boundary

Microphone calibration is now split into:
- awavesq/domain/calibration.py: calibration curve value object;
- awavesq/core/calibration.py: log-frequency interpolation and spectrum correction;
- awavesq/infrastructure/calibration_files.py: TXT/CSV/FRD parsing;
- awavesq/application/calibration_service.py: application use case over an injected port;
- awavesq/infrastructure/calibration_adapter.py: concrete filesystem adapter.

The old awavesq/calibration.py path remains as a compatibility facade. UI code uses the injected calibration service rather than importing a parser or numerical function directly.

## Dependency inversion

The application layer defines ports for measurement, calibration and project persistence. Concrete implementations are created in awavesq/infrastructure/bootstrap.py and injected by the composition root. UI workers receive the measurement service explicitly.

Sweep is split into domain value objects, deterministic core signal processing, infrastructure audio capture and infrastructure persistence. MMM result contracts and speaker reference-band policy are in the domain layer; spectral calculations remain in core.

## Migration status

The separation is in progress, not complete. Legacy compatibility modules and some direct infrastructure dependencies remain intentionally until all callers and regression tests are migrated. Remaining areas include project repository internals, audio capture, DSP transfer/export and REW export. Numerical algorithms must retain regression parity during extraction.

## Input audio infrastructure

The short input diagnostic and PortAudio input-device enumeration live in
`awavesq/infrastructure/audio/input_capture.py`. Public device and capture
report contracts are defined in `awavesq/domain/audio.py`. The historical
`awavesq/audio.py` path remains a compatibility facade. The application
adapter depends directly on the infrastructure implementation rather than
routing through that facade. Device access and WAV writing are kept outside
the domain and deterministic calculation core.

## UI module ownership

Qt presentation components now live under `awavesq/ui`, including the
interactive vehicle speaker map and the Windows DSP paste worker. Their former
top-level modules remain compatibility facades only. UI controllers import
these components from the UI package directly; neither widget belongs to the
domain, application or infrastructure layers.

## MMM stimulus generation

Periodic pink-noise generation is deterministic and lives in
`awavesq/core/mmm_stimulus.py`. The PortAudio capture adapter consumes this
function but no longer owns signal-generation mathematics. The historical
`awavesq/mmm.py` API re-exports the generator for compatibility.
