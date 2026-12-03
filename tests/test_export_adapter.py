"""Regression tests for the filesystem export adapter."""
from types import SimpleNamespace

import numpy as np

from awavesq.infrastructure.export_adapter import FileExportAdapter


def test_export_sweep_sum_writes_csv_and_npz(tmp_path):
    result = SimpleNamespace(
        frequencies_hz=np.array([50.0, 100.0, 200.0]),
        magnitude_db=np.array([-2.0, 0.0, -1.0]),
        phase_rad=np.array([0.1, 0.2, 0.3]),
    )
    paths = FileExportAdapter().export_sweep_sum(result, tmp_path / "nested" / "pair")

    assert paths["csv"].is_file()
    assert paths["npz"].is_file()
    csv_text = paths["csv"].read_text(encoding="utf-8")
    assert csv_text.splitlines()[0] == "frequency_hz,magnitude_db,phase_rad"
    loaded = np.load(paths["npz"])
    np.testing.assert_allclose(loaded["frequencies_hz"], result.frequencies_hz)
    np.testing.assert_allclose(loaded["magnitude_db"], result.magnitude_db)
    np.testing.assert_allclose(loaded["phase_rad"], result.phase_rad)
