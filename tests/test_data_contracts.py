"""Characterization tests for existing persisted project/workflow contracts.

These tests deliberately capture the current version-1 JSON shape and current
SpeakerWorkflowState serialization. They do not introduce a new schema.
"""
from __future__ import annotations

import json

from awavesq.projects import (
    PROJECT_MANIFEST,
    add_measurement,
    create_project,
    load_project,
    write_project_manifest,
)
from awavesq.speaker_workflow import SpeakerWorkflowState


def test_project_manifest_v1_shape_and_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profile"))
    parent = tmp_path / "projects"
    parent.mkdir()

    created = create_project("UNI-S SQ", parent)
    project_dir = parent / "UNI-S SQ"
    raw = json.loads((project_dir / PROJECT_MANIFEST).read_text(encoding="utf-8"))

    assert set(raw) == {
        "application", "project_format_version", "project_name",
        "folder_name", "created_at", "measurements",
    }
    assert raw["application"] == "AwaveSQ"
    assert raw["project_format_version"] == 1
    assert raw["project_name"] == "UNI-S SQ"
    assert raw["folder_name"] == "UNI-S SQ"
    assert isinstance(raw["created_at"], str) and raw["created_at"]
    assert raw["measurements"] == []

    loaded = load_project(project_dir)
    assert loaded["project_dir"] == str(project_dir.resolve())
    assert {key: value for key, value in loaded.items() if key != "project_dir"} == raw
    assert created == raw


def test_project_manifest_preserves_unknown_legacy_payload_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profile"))
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    original = {
        "application": "AwaveSQ",
        "project_format_version": 1,
        "project_name": "Legacy",
        "folder_name": "Legacy",
        "created_at": "2026-01-02T03:04:05+00:00",
        "measurements": [{"mode": "MMM", "custom_metadata": {"mic": "EM-01"}}],
        "legacy_extension": {"preserve": True},
    }

    write_project_manifest(project_dir, original)
    loaded = load_project(project_dir)
    assert loaded["legacy_extension"] == {"preserve": True}
    assert loaded["measurements"] == original["measurements"]

    add_measurement(project_dir, {"mode": "Sweep", "speaker": "wide_r"})
    saved = json.loads((project_dir / PROJECT_MANIFEST).read_text(encoding="utf-8"))
    assert saved["legacy_extension"] == {"preserve": True}
    assert saved["measurements"] == original["measurements"] + [
        {"mode": "Sweep", "speaker": "wide_r"}
    ]
    assert "project_dir" not in saved


def test_project_loader_rejects_unsupported_manifest_version(tmp_path):
    project_dir = tmp_path / "unsupported"
    project_dir.mkdir()
    (project_dir / PROJECT_MANIFEST).write_text(
        json.dumps({"application": "AwaveSQ", "project_format_version": 2}),
        encoding="utf-8",
    )
    import pytest
    with pytest.raises(ValueError, match="не поддерживается"):
        load_project(project_dir)


def test_speaker_workflow_serialized_field_contract_and_round_trip():
    state = SpeakerWorkflowState("wide_r", "CDT R")
    state.measurement = {
        "source": "REW",
        "frequencies_hz": [400.0, 1000.0],
        "response_db": [-1.0, 0.5],
        "extension": {"calibration": "EM-01"},
    }
    state.acoustic_crossover = {"hpf_enabled": True, "hpf_frequency_hz": 400}
    state.target = {"name": "Velvet Abyss", "level_db": -1.0}
    state.digital_crossover = {"hpf": {"type": "LR", "order": 4}}
    state.peq = [{"frequency_hz": 1200.0, "q": 1.1, "gain_db": -2.0}]
    state.validation_history = [{"passed": True, "bands": [{"name": "presence"}]}]
    state.transfer_status = {"dsp": "pending"}

    payload = state.to_dict()
    assert set(payload) == set(SpeakerWorkflowState.__dataclass_fields__)
    restored = SpeakerWorkflowState.from_dict(payload)
    assert restored.to_dict() == payload
    assert restored.measurement["extension"] == {"calibration": "EM-01"}


def test_speaker_workflow_from_dict_ignores_unknown_top_level_keys():
    payload = {
        "speaker_id": "wide_l",
        "display_name": "CDT L",
        "future_schema_field": {"ignored": True},
    }
    restored = SpeakerWorkflowState.from_dict(payload)
    assert restored.speaker_id == "wide_l"
    assert not hasattr(restored, "future_schema_field")
