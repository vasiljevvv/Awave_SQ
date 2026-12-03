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



def test_export_sweep_sum_rejects_bad_arrays_without_touching_existing_files(tmp_path):
    import pytest

    prefix = tmp_path / "pair"
    csv_path = prefix.with_suffix(".csv")
    npz_path = prefix.with_suffix(".npz")
    csv_path.write_text("previous csv", encoding="utf-8")
    npz_path.write_bytes(b"previous npz")
    invalid = SimpleNamespace(
        frequencies_hz=np.array([50.0, 100.0]),
        magnitude_db=np.array([-2.0]),
        phase_rad=np.array([0.1, 0.2]),
    )
    with pytest.raises(ValueError, match="некорректные"):
        FileExportAdapter().export_sweep_sum(invalid, prefix)
    assert csv_path.read_text(encoding="utf-8") == "previous csv"
    assert npz_path.read_bytes() == b"previous npz"
