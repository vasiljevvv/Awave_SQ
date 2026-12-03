"""Filesystem export adapter implementing the application export port."""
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
