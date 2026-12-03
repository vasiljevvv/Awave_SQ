"""Compatibility imports for the domain speaker workflow model.

New code should import from :mod:`awavesq.domain.speaker_workflow`.
"""
from awavesq.domain.speaker_workflow import SpeakerWorkflowState, default_crossover_settings

__all__ = ["SpeakerWorkflowState", "default_crossover_settings"]
