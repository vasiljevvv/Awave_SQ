"""Application service for DSP and measurement export use cases."""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from awavesq.application.ports import ExportPort
from awavesq.domain.mmm import MmmResult
from awavesq.domain.sweep import SweepSumResponse


class ExportService:
    def __init__(self, port: ExportPort):
        self._port = port

    def build_dsp_transfer_package(
        self, speaker_states: Mapping[str, Any], *, dsp_model: str = "Awave A10D"
    ) -> dict[str, Any]:
        return self._port.build_dsp_transfer_package(speaker_states, dsp_model=dsp_model)

    def export_dsp_transfer_package(
        self, package: dict[str, Any], directory: str | Path
    ) -> dict[str, Path]:
        return self._port.export_dsp_transfer_package(package, directory)

    def format_peq_tsv(
        self, filters: list[dict[str, Any]], total_bands: int = 31
    ) -> str:
        return self._port.format_peq_tsv(filters, total_bands)

    def export_mmm_rew(
        self, result: MmmResult, destination: str | Path,
        metadata: dict[str, Any] | None = None,
        calibration_file: str | Path | None = None,
    ) -> Path:
        return self._port.export_mmm_rew(result, destination, metadata, calibration_file)

    def export_sweep_sum(
        self, result: SweepSumResponse, destination_prefix: str | Path
    ) -> dict[str, Path]:
        return self._port.export_sweep_sum(result, destination_prefix)
