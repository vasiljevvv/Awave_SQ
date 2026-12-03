"""Ports separating MMM application flow from hardware and persistence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Mapping, Protocol, TypeVar

from .mmm_contracts import MmmAnalysisResult, MmmCaptureRequest


SampleBuffer_co = TypeVar("SampleBuffer_co", covariant=True)
SampleBuffer = TypeVar("SampleBuffer")


@dataclass(frozen=True)
class MmmCapturedAudio(Generic[SampleBuffer_co]):
    """Paired capture payload supplied by an audio adapter.

    Sample buffers are intentionally generic: the production adapter may use
    NumPy arrays while a test adapter can use tuples or synthetic buffers.
    """

    input_samples: SampleBuffer_co
    output_reference_samples: SampleBuffer_co
    sample_rate_hz: int
    duration_seconds: float
    input_peak: float
    output_peak: float
    input_rms: float
    callback_warnings: tuple[str, ...] = ()


class MmmAudioCapturePort(Protocol[SampleBuffer_co]):
    """Hardware boundary; implementations own device discovery and streams."""

    def capture(self, request: MmmCaptureRequest) -> MmmCapturedAudio[SampleBuffer_co]:
        """Capture paired microphone and output-reference samples."""
        ...


class MmmMeasurementRepository(Protocol[SampleBuffer]):
    """Persistence boundary; paths and file formats remain adapter details."""

    def save_mmm(
        self,
        captured_audio: MmmCapturedAudio[SampleBuffer],
        analysis: MmmAnalysisResult,
        metadata: Mapping[str, object],
    ) -> object:
        """Persist a completed MMM result and its source capture."""
        ...
