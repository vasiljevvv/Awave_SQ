# AwaveSQ agent instructions

These instructions apply to every human or AI contributor working in this repository.

## Product and engineering priorities

1. Preserve measurement correctness and numerical reproducibility.
2. Keep the calculation/domain core independent of the UI framework and presentation.
3. Treat physical measurement, predicted results, and DSP-applied settings as distinct states.
4. Prefer documented signal-processing methods, explicit units, deterministic algorithms, and tests over assumptions.
5. Never claim that a feature is physically validated unless a documented in-vehicle test was actually performed.

## Repository workflow

- Read `docs/AGENT_TEAM_WORKFLOW.md` before starting a multi-file or cross-layer task.
- Read the relevant role brief in `agents/roles/` before performing specialist work.
- Start from the designated integration branch stated in the task. Do not assume `main` is the integration branch.
- Use one task per branch and one focused pull request per independently reviewable change.
- Do not commit directly to `main` or a release branch.
- Do not merge a pull request unless the repository owner explicitly authorizes it.
- Before editing, inspect the current implementation, tests, and recent history. Do not overwrite another contributor's work.
- If a task overlaps another active branch, stop and coordinate rather than editing the same files concurrently.

## Architecture boundaries

- Domain and calculation modules must not import PySide6/PyQt, Qt widgets, Matplotlib UI backends, `main.py`, or `awavesq.ui`.
- UI code collects user input, invokes application/use-case APIs, and renders returned data. It must not duplicate calculation algorithms.
- Measurement and calculation inputs/outputs must use UI-independent data structures.
- Store physical units explicitly in names or documentation (for example `frequency_hz`, `delay_ms`, `level_db`).
- Keep file/device/network access behind infrastructure adapters. Pure calculation code must not open audio devices or access user directories.
- Keep colors, widget labels, graph formatting, and display strings out of domain result models.
- Preserve existing numerical behavior unless a task explicitly changes the algorithm and includes rationale, reference cases, and regression tests.

## Measurement and DSP safety

- Do not infer absolute SPL from normalized MMM data.
- Do not describe magnitude-only MMM as phase, impulse-response, or delay measurement.
- Do not treat predicted crossover/AutoEQ curves as proof of the physical DSP result.
- Never silently change master volume, DSP routing, filter polarity, delay, or phase rotation.
- Any proposed filter set must report limits, headroom/preamp implications, and the assumptions used.
- Keep the measured source, target, predicted response, validated response, and DSP-exported values distinguishable.

## Required checks

- Add or update focused unit tests for every changed calculation or state transition.
- Add regression tests for numerical changes and document expected tolerances.
- Run the relevant tests and the full test suite when feasible; report exact commands and outcomes.
- A successful package build is not proof of correct audio behavior.
- If Windows GUI, audio hardware, DSP hardware, or in-car validation was not available, state that explicitly.

## Pull request requirements

Every PR must include:
- purpose and scope;
- files/layers changed;
- algorithm or architecture rationale;
- tests run and exact outcomes;
- known limitations and unverified behavior;
- migration or compatibility notes, if applicable.

Never mark a PR ready while required tests are failing or while its behavior is materially unverified.
