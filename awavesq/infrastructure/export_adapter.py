"""Filesystem export adapter implementing the application export port."""
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from awavesq.domain.mmm import MmmResult
from awavesq.domain.sweep import SweepSumResponse
from awavesq.infrastructure.exports.dsp_transfer import (
    build_dsp_transfer_package, export_dsp_transfer_package, format_peq_tsv,
)
from awavesq.infrastructure.exports.rew_export import export_mmm_rew


class FileExportAdapter:
    def build_dsp_transfer_package(
        self, speaker_states: Mapping[str, Any], *, dsp_model: str = "Awave A10D"
    ) -> dict[str, Any]:
        return build_dsp_transfer_package(speaker_states, dsp_model=dsp_model)

    def export_dsp_transfer_package(
        self, package: dict[str, Any], directory: str | Path
    ) -> dict[str, Path]:
        return export_dsp_transfer_package(package, directory)

    def format_peq_tsv(
        self, filters: list[dict[str, Any]], total_bands: int = 31
    ) -> str:
        return format_peq_tsv(filters, total_bands)

    def export_mmm_rew(
        self, result: MmmResult, destination: str | Path,
        metadata: dict[str, Any] | None = None,
        calibration_file: str | Path | None = None,
    ) -> Path:
        return export_mmm_rew(result, destination, metadata, calibration_file)

    def export_sweep_sum(
        self, result: SweepSumResponse, destination_prefix: str | Path
    ) -> dict[str, Path]:
        import numpy as np

        prefix = Path(destination_prefix)
        prefix.parent.mkdir(parents=True, exist_ok=True)
        csv_path = prefix.with_suffix(".csv")
        npz_path = prefix.with_suffix(".npz")
        np.savetxt(
            csv_path,
            np.column_stack((result.frequencies_hz, result.magnitude_db, result.phase_rad)),
            delimiter=",",
            header="frequency_hz,magnitude_db,phase_rad",
            comments="",
        )
        np.savez_compressed(
            npz_path,
            frequencies_hz=result.frequencies_hz,
            magnitude_db=result.magnitude_db,
            phase_rad=result.phase_rad,
        )
        return {"csv": csv_path, "npz": npz_path}
