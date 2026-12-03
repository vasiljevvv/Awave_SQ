"""Filesystem export adapter implementing the application export port."""
from pathlib import Path

import numpy as np

from awavesq.infrastructure.exports.dsp_transfer import (
    build_dsp_transfer_package, export_dsp_transfer_package, format_peq_tsv,
)
from awavesq.infrastructure.exports.rew_export import export_mmm_rew


class FileExportAdapter:
    def build_dsp_transfer_package(self, *args, **kwargs):
        return build_dsp_transfer_package(*args, **kwargs)

    def export_dsp_transfer_package(self, *args, **kwargs):
        return export_dsp_transfer_package(*args, **kwargs)

    def format_peq_tsv(self, *args, **kwargs):
        return format_peq_tsv(*args, **kwargs)

    def export_mmm_rew(self, *args, **kwargs):
        return export_mmm_rew(*args, **kwargs)

    def export_sweep_sum(self, result, destination_prefix):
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
