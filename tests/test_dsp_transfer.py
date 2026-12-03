from pathlib import Path

import pytest

from awavesq.dsp_transfer import (
    build_dsp_transfer_package, export_dsp_transfer_package, format_peq_tsv, format_package_tsv,
)
from awavesq.speaker_workflow import SpeakerWorkflowState


def test_transfer_package_contains_channel_parameters_and_31_peq_bands():
    state = SpeakerWorkflowState("wide_r", "Правый CDT", driver_type="wideband")
    state.dsp_input_channel = "USB/Optical 1"
    state.dsp_output_channel = "OUT 2"
    state.level_trim_db = -2.5
    state.preamp_db = -3.0
    state.geometric_delay_ms = 1.25
    state.polarity_inverted = True
    state.digital_crossover = {
        "alignment": "highpass",
        "filters": [{"kind": "highpass", "frequency_hz": 400, "gain_db": 0, "q": 0.707}],
    }
    state.peq = [{"frequency_hz": 1000, "gain_db": 2.0, "q": 1.1}]
    package = build_dsp_transfer_package({"wide_r": state})
    channel = package["channels"][0]
    assert package["aec_independent"] is True
    assert package["dsp_model"] == "Awave A10D"
    assert channel["routing"]["output"] == "OUT 2"
    assert channel["gain_db"] == pytest.approx(-2.5)
    assert channel["delay_ms"] == pytest.approx(1.25)
    assert channel["polarity_inverted"] is True
    assert len(channel["peq"]) == 31
    assert channel["peq"][0]["frequency_hz"] == pytest.approx(1000)
    assert channel["peq"][1]["gain_db"] == 0.0


def test_peq_tsv_has_header_and_all_31_bands():
    tsv = format_peq_tsv([{"frequency_hz": 1000, "gain_db": 1.5, "q": 0.8}])
    rows = tsv.splitlines()
    assert rows[0] == "Frequency\tGain\tQ"
    assert len(rows) == 32
    assert rows[1] == "1000\t1.5\t0.80"
    assert rows[-1] == "0\t0.0\t0.00"


def test_transfer_package_rejects_filters_outside_a10d_limits():
    with pytest.raises(ValueError, match="ограничения Awave A10D"):
        format_peq_tsv([{"frequency_hz": 1000, "gain_db": 7.0, "q": 1.0}])


def test_transfer_export_writes_json_csv_tsv_and_html(tmp_path: Path):
    state = SpeakerWorkflowState("sub", "Сабвуфер")
    package = build_dsp_transfer_package({"sub": state})
    files = export_dsp_transfer_package(package, tmp_path)
    assert set(files) == {"json", "csv", "tsv", "xlsx", "html", "pdf"}
    assert all(path.exists() and path.stat().st_size > 0 for path in files.values())
    assert "aec_independent" in files["json"].read_text(encoding="utf-8")
    assert "PEQ" in files["tsv"].read_text(encoding="utf-8-sig")
    assert "AwaveSQ" in files["html"].read_text(encoding="utf-8")
    assert files["xlsx"].read_bytes()[:2] == b"PK"
    assert files["pdf"].read_bytes()[:4] == b"%PDF"


def test_transfer_package_exports_phase_rotation_separately_from_polarity():
    state = SpeakerWorkflowState("wide_r", "Правый CDT")
    state.phase_rotation_deg = 126
    state.polarity_inverted = True
    channel = build_dsp_transfer_package({"wide_r": state})["channels"][0]
    assert channel["phase_rotation_deg"] == 126
    assert channel["polarity_inverted"] is True


def test_transfer_package_rejects_non_quantized_phase_rotation():
    state = SpeakerWorkflowState("wide_r", "Правый CDT")
    state.phase_rotation_deg = 125
    with pytest.raises(ValueError, match="шагом 6"):
        build_dsp_transfer_package({"wide_r": state})


def test_package_tsv_uses_real_tab_delimiters_for_acoustic_crossover_rows():
    state = SpeakerWorkflowState("sub", "Сабвуфер")
    state.acoustic_crossover = {
        "hpf_enabled": True,
        "hpf_frequency_hz": 25,
        "hpf_order": 4,
        "lpf_enabled": False,
        "family": "Linkwitz-Riley",
    }
    package = build_dsp_transfer_package({"sub": state})
    rows = [
        line for line in format_package_tsv(package).splitlines()
        if "Acoustic crossover" in line
    ]
    assert len(rows) == 5
    assert all(len(line.split("\\t")) == 9 for line in rows)
    assert all("\\\\t" not in line for line in rows)
