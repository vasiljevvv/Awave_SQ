# AwaveSQ — redesign of the dark workspace

## Objective
Replace the legacy, dense application shell with a clear, modern measurement workspace while retaining existing measurement, analysis, optimization, validation, project and DSP-transfer workflows.

## Visual system
- Deep graphite/navy backgrounds with restrained cyan accent.
- Clear hierarchy: brand and navigation, active project, workspace heading, workflow canvas, persistent frequency-response dock.
- Consistent rounded panels, spacing, focus/hover/disabled states and readable contrast.
- Segoe UI on Windows with Arial fallback; Matplotlib uses DejaVu Sans with Unicode minus disabled.
- Russian-first labels and terminology.

## Architecture
- awavesq/ui/theme.py contains presentation tokens and stylesheet only.
- awavesq/ui/shell.py composes the application shell and exposes compatibility references required by existing workflow code.
- main.py remains the current workflow controller during this migration. It is not the final architecture: UI logic and state orchestration must continue moving behind stable application-layer interfaces.
- No DSP, MMM, sweep, crossover, EQ, phase, level-matching or validation formula is changed by this visual refactor.

## Acceptance checks
1. The application window constructs and renders offscreen in Windows CI.
2. Cyrillic glyph coverage is checked for Qt and Matplotlib fonts.
3. Existing automated tests remain green.
4. Installer compiles and the UI smoke screenshot is uploaded as a CI artifact.
5. Manual review on a real Windows display is still required for DPI scaling, text clipping, focus order and actual visual quality.

## Data retention
This redesign does not delete user projects, measurement WAV/CSV files, calibration files, DSP exports, project manifests, or Git history. Cleanup of generated caches and demonstrably obsolete UI assets is a separate, reviewable change.
