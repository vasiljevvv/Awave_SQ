"""Application-facing facade for deterministic DSP and validation use cases.

This module is deliberately UI-framework independent. It coordinates the
existing numerical modules while preserving their established algorithms.
"""
from awavesq.core.advanced_eq import optimize_shelves_then_peq
from awavesq.core.autoeq import effective_eq_band, optimize_peq
from awavesq.core.filters import (CrossoverSolution, acoustic_crossover_target, auto_select_acoustic_crossover, synthesize_acoustic_bandpass, synthesize_acoustic_crossover)
from awavesq.core.level_matching import calculate_common_level_matches
from awavesq.core.phase_optimizer import rank_phase_candidates
from awavesq.core.curves import interpolate_response, normalize_response
from awavesq.core.validation import compare_post_eq_response, compare_repeatability, reoptimize_from_validation
from awavesq.core.target_profiles import fit_target_level_coverage, recommend_target_level, resolve_target_profile, target_profile_from_payload, target_profile_payload
from awavesq.core.sweep import (build_sweep_stimulus, calculate_phase_alignment, coherent_sum_crossover_pair, phase_at_frequency)
from awavesq.core.eq_preparation import (prepare_eq_data, acoustic_crossover_target_db, crossover_passband_mask, compose_target_curve, bypass_crossover_solution)


class DspCalculationService:
    """Stable application boundary for DSP optimization and validation."""

    @staticmethod
    def interpolate_response(*args, **kwargs):
        return interpolate_response(*args, **kwargs)

    @staticmethod
    def normalize_response(*args, **kwargs):
        return normalize_response(*args, **kwargs)

    @staticmethod
    def effective_eq_band(*args, **kwargs):
        return effective_eq_band(*args, **kwargs)

    @staticmethod
    def acoustic_crossover_target(*args, **kwargs):
        return acoustic_crossover_target(*args, **kwargs)

    @staticmethod
    def synthesize_acoustic_bandpass(*args, **kwargs):
        return synthesize_acoustic_bandpass(*args, **kwargs)

    @staticmethod
    def synthesize_acoustic_crossover(*args, **kwargs):
        return synthesize_acoustic_crossover(*args, **kwargs)

    @staticmethod
    def fit_target_level_coverage(*args, **kwargs):
        return fit_target_level_coverage(*args, **kwargs)

    @staticmethod
    def recommend_target_level(*args, **kwargs):
        return recommend_target_level(*args, **kwargs)

    @staticmethod
    def resolve_target_profile(*args, **kwargs):
        return resolve_target_profile(*args, **kwargs)

    @staticmethod
    def target_profile_from_payload(*args, **kwargs):
        return target_profile_from_payload(*args, **kwargs)

    @staticmethod
    def target_profile_payload(*args, **kwargs):
        return target_profile_payload(*args, **kwargs)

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
    def prepare_eq_data(*args, **kwargs):
        return prepare_eq_data(*args, **kwargs)

    @staticmethod
    def acoustic_crossover_target_db(*args, **kwargs):
        return acoustic_crossover_target_db(*args, **kwargs)

    @staticmethod
    def crossover_passband_mask(*args, **kwargs):
        return crossover_passband_mask(*args, **kwargs)

    @staticmethod
    def compose_target_curve(*args, **kwargs):
        return compose_target_curve(*args, **kwargs)

    @staticmethod
    def bypass_crossover_solution(*args, **kwargs):
        return bypass_crossover_solution(*args, **kwargs)

    @staticmethod
    def compare_repeatability(*args, **kwargs):
        return compare_repeatability(*args, **kwargs)

    @staticmethod
    def compare_post_eq_response(*args, **kwargs):
        return compare_post_eq_response(*args, **kwargs)

    @staticmethod
    def reoptimize_from_validation(*args, **kwargs):
        return reoptimize_from_validation(*args, **kwargs)


dsp_calculations = DspCalculationService()
