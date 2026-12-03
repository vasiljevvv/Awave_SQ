"""Application-facing facade for deterministic DSP and validation use cases.

This module is deliberately UI-framework independent. It coordinates the
existing numerical modules while preserving their established algorithms.
"""
from awavesq.core.advanced_eq import optimize_shelves_then_peq
from awavesq.core.autoeq import optimize_peq
from awavesq.core.filters import auto_select_acoustic_crossover
from awavesq.core.level_matching import calculate_common_level_matches
from awavesq.phase_optimizer import rank_phase_candidates
from awavesq.core.validation import compare_post_eq_response, reoptimize_from_validation
from awavesq.sweep import (build_sweep_stimulus, calculate_phase_alignment, coherent_sum_crossover_pair, phase_at_frequency)


class DspCalculationService:
    """Stable application boundary for DSP optimization and validation."""

    @staticmethod
    def optimize_peq(*args, **kwargs):
        return optimize_peq(*args, **kwargs)

    @staticmethod
    def optimize_shelves_then_peq(*args, **kwargs):
        return optimize_shelves_then_peq(*args, **kwargs)

    @staticmethod
    def auto_select_acoustic_crossover(*args, **kwargs):
        return auto_select_acoustic_crossover(*args, **kwargs)

    @staticmethod
    def calculate_common_level_matches(*args, **kwargs):
        return calculate_common_level_matches(*args, **kwargs)

    @staticmethod
    def rank_phase_candidates(*args, **kwargs):
        return rank_phase_candidates(*args, **kwargs)

    @staticmethod
    def build_sweep_stimulus(*args, **kwargs):
        return build_sweep_stimulus(*args, **kwargs)

    @staticmethod
    def calculate_phase_alignment(*args, **kwargs):
        return calculate_phase_alignment(*args, **kwargs)

    @staticmethod
    def coherent_sum_crossover_pair(*args, **kwargs):
        return coherent_sum_crossover_pair(*args, **kwargs)

    @staticmethod
    def phase_at_frequency(*args, **kwargs):
        return phase_at_frequency(*args, **kwargs)

    @staticmethod
    def compare_post_eq_response(*args, **kwargs):
        return compare_post_eq_response(*args, **kwargs)

    @staticmethod
    def reoptimize_from_validation(*args, **kwargs):
        return reoptimize_from_validation(*args, **kwargs)


dsp_calculations = DspCalculationService()
