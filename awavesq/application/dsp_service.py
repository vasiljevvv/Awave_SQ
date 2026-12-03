"""Application-facing facade for deterministic DSP and validation use cases.

This module is deliberately UI-framework independent. It coordinates the
existing numerical modules while preserving their established algorithms.
"""
from awavesq.advanced_eq import optimize_shelves_then_peq
from awavesq.autoeq import optimize_peq
from awavesq.filters import auto_select_acoustic_crossover
from awavesq.level_matching import calculate_common_level_matches
from awavesq.phase_optimizer import rank_phase_candidates
from awavesq.validation import compare_post_eq_response, reoptimize_from_validation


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
    def compare_post_eq_response(*args, **kwargs):
        return compare_post_eq_response(*args, **kwargs)

    @staticmethod
    def reoptimize_from_validation(*args, **kwargs):
        return reoptimize_from_validation(*args, **kwargs)


dsp_calculations = DspCalculationService()
