"""Compatibility facade for Sweep algorithms and infrastructure adapters."""
from awavesq.domain.sweep import (
    PhaseAlignment, SweepAnalysis, SweepStimulus, SweepSumResponse, TimingMarkers,
)
from awavesq.core.sweep import (
    analyze_sweep_recording, build_sweep_stimulus, calculate_phase_alignment,
    coherent_sum_crossover_pair, coherent_sum_responses, correct_clock_drift,
    deconvolve_sweep, detect_timing_markers, phase_at_frequency,
)
from awavesq.infrastructure.audio.sweep_capture import capture_sweep
from awavesq.infrastructure.projects.sweep_repository import load_sweep_analysis

__all__ = [
    "PhaseAlignment", "SweepAnalysis", "SweepStimulus", "SweepSumResponse",
    "TimingMarkers", "analyze_sweep_recording", "build_sweep_stimulus",
    "calculate_phase_alignment", "capture_sweep", "coherent_sum_crossover_pair",
    "coherent_sum_responses", "correct_clock_drift", "deconvolve_sweep",
    "detect_timing_markers", "load_sweep_analysis", "phase_at_frequency",
]
