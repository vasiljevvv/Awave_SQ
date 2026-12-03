"""Application service for DSP and measurement export use cases."""
from __future__ import annotations
from awavesq.application.ports import ExportPort

class ExportService:
    def __init__(self, port: ExportPort):
        self._port = port

    def build_dsp_transfer_package(self, *args, **kwargs):
        return self._port.build_dsp_transfer_package(*args, **kwargs)

    def export_dsp_transfer_package(self, *args, **kwargs):
        return self._port.export_dsp_transfer_package(*args, **kwargs)

    def format_peq_tsv(self, *args, **kwargs):
        return self._port.format_peq_tsv(*args, **kwargs)

    def export_mmm_rew(self, *args, **kwargs):
        return self._port.export_mmm_rew(*args, **kwargs)

    def export_sweep_sum(self, *args, **kwargs):
        return self._port.export_sweep_sum(*args, **kwargs)
