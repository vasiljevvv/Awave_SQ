# Architecture

## Target dependency direction

AwaveSQ is being migrated to a strict layered architecture. Dependencies point inward:

`UI → Application → Domain/Core`

Infrastructure implements application ports and may depend on domain/core:

`Composition root → Application services + Infrastructure adapters`

- `awavesq/ui`: Qt presentation, view state and user interaction.
- `awavesq/application`: use cases and ports; no Qt or concrete infrastructure dependencies.
- `awavesq/domain`: application data models and invariants; no UI, device or filesystem dependencies.
- `awavesq/core`: deterministic calculations independent of hardware, files and UI.
- `awavesq/infrastructure`: audio devices, filesystem persistence, import/export and external adapters.
- `main.py`: composition root; it creates concrete services and injects them into UI controllers.

UI controllers must use application services for persistence, audio capture, calibration loading and exports. They may use domain models and deterministic calculation services, but must not import infrastructure modules or historical top-level compatibility facades.

## Application ports and adapters

The application layer defines explicit ports for:
- measurement capture, device discovery and sweep persistence;
- project lifecycle and manifest persistence;
- microphone calibration loading;
- DSP, REW and sweep-sum exports.

Concrete adapters live under `awavesq/infrastructure`. The composition helpers in `awavesq/infrastructure/bootstrap.py` construct services and adapters. The composition root in `main.py` injects the services into the window/controller layer.

The application services must not import concrete adapters. Adapter implementations must satisfy the corresponding port contracts. Port methods should be narrow and explicit; avoid catch-all dependencies on concrete repository or device modules.

## Calibration boundary

Microphone calibration is split into:
- `awavesq/domain/calibration.py`: calibration curve value object;
- `awavesq/core/calibration.py`: log-frequency interpolation and spectrum correction;
- `awavesq/infrastructure/calibration_files.py`: TXT/CSV/FRD parsing;
- `awavesq/application/calibration_service.py`: application use case over an injected port;
- `awavesq/infrastructure/calibration_adapter.py`: concrete filesystem adapter.

The old `awavesq/calibration.py` path remains as a compatibility facade. UI code uses the injected calibration service rather than importing a parser or numerical function directly.

## Measurement boundaries

Sweep is split into domain value objects, deterministic core signal processing, infrastructure audio capture and infrastructure persistence. MMM result contracts and speaker reference-band policy are in the domain layer; spectral calculations and periodic pink-noise stimulus generation are in core. PortAudio capture and MMM orchestration remain in infrastructure.

The historical `awavesq/audio.py`, `awavesq/mmm.py` and `awavesq/sweep.py` modules are compatibility facades. They may temporarily expose old public names, but new application/UI code must not depend on them.

## Project and export boundaries

Project repository operations live in `awavesq/infrastructure/projects/repository.py`; the project adapter implements `ProjectPort`. Project controllers should call `ProjectService` for project reads and writes. Manifest mutations (speaker state, validation history and Sweep progress) are explicit repository transactions exposed through the project port; UI code does not read or write project JSON.

DSP transfer and REW export implementations live under `awavesq/infrastructure/exports`; `FileExportAdapter` implements `ExportPort`. Sweep-sum file writing also belongs to this adapter, not to the UI or numerical core.

Historical `awavesq/projects.py`, `awavesq/dsp_transfer.py` and `awavesq/rew_export.py` remain compatibility facades only.

## UI ownership

Qt presentation components live under `awavesq/ui`, including workflow controllers, workers, shell/theme, frequency plotting, vehicle speaker map and DSP paste assistant. Their former top-level modules remain compatibility facades only.

`main.py` is the composition root and only creates the Qt application, concrete services and the injected UI window. The window lives in `awavesq/ui/window.py` and receives measurement, project, calibration and export services through its constructor. The UI package has no concrete infrastructure imports. The tuning workflow assistant is a pure application-layer policy with a legacy top-level facade.

## Migration status

The separation is **not yet complete**. The architecture tests currently enforce:
- no Qt/Matplotlib/UI imports from core, domain or application;
- main.py imports infrastructure only through bootstrap;
- UI modules do not import infrastructure or known legacy top-level facades.

Remaining work includes tightening port method signatures, auditing every adapter against its protocol, removing compatibility facades after all external callers are migrated, and reviewing the remaining UI-to-application interactions. Numerical algorithms must retain regression parity during extraction.

## Compatibility policy

Keep legacy top-level modules as thin re-export facades until repository callers, tests and documented public imports have migrated. Do not duplicate calculations or persistence implementations in these facades. Removing a facade is a separate compatibility change and must not be mixed with internal layer extraction.
