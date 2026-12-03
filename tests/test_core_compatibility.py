"""Compatibility tests for the extracted numerical core."""
import awavesq.core.autoeq as core_autoeq
import awavesq.core.filters as core_filters
import awavesq.core.phase_optimizer as core_phase
import awavesq.autoeq as legacy_autoeq
import awavesq.filters as legacy_filters
import awavesq.phase_optimizer as legacy_phase


def test_legacy_modules_reexport_core_implementations():
    assert legacy_autoeq.optimize_peq is core_autoeq.optimize_peq
    assert legacy_filters.design_biquad is core_filters.design_biquad
    assert legacy_phase.rank_phase_candidates is core_phase.rank_phase_candidates


def test_sweep_value_objects_are_domain_contracts():
    from awavesq.domain.sweep import SweepAnalysis, SweepStimulus, TimingMarkers
    from awavesq.sweep import SweepAnalysis as LegacyAnalysis
    assert LegacyAnalysis is SweepAnalysis
    assert SweepStimulus.__module__ == "awavesq.domain.sweep"
    assert TimingMarkers.__module__ == "awavesq.domain.sweep"


def test_mmm_result_is_a_domain_contract():
    from awavesq.domain.mmm import MmmResult as DomainMmmResult
    from awavesq.mmm import MmmResult as CompatibilityMmmResult
    assert CompatibilityMmmResult is DomainMmmResult
