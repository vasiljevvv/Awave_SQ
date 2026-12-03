from __future__ import annotations

import json
from pathlib import Path

import pytest

from awavesq.projects import (
    add_measurement, create_project, load_project, safe_folder_name,
)


def test_safe_folder_name_replaces_windows_reserved_characters():
    assert safe_folder_name('Car: "SQ"/Tune?') == "Car_ _SQ__Tune_"


def test_create_project_builds_standard_tree_and_manifest(tmp_path, monkeypatch):
    local = tmp_path / "local"
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    parent = tmp_path / "projects"
    parent.mkdir()

    manifest = create_project("UNI-S SQ", parent)
    project_dir = parent / "UNI-S SQ"

    assert manifest["project_name"] == "UNI-S SQ"
    assert (project_dir / "awavesq-project.json").is_file()
    for folder in (
        "Measurements/MMM", "Measurements/REW", "Measurements/Sweep",
        "Exports", "Targets", "Calibration", "Diagnostics", "Reports",
    ):
        assert (project_dir / folder).is_dir()
    assert (local / "AwaveSQ" / "current_project.json").is_file()


def test_failed_project_activation_removes_partial_project(tmp_path, monkeypatch):
    import awavesq.infrastructure.projects.repository as projects

    parent = tmp_path / "projects"
    parent.mkdir()
    monkeypatch.setattr(
        projects, "set_current_project",
        lambda _path: (_ for _ in ()).throw(OSError("simulated profile write failure")),
    )
    with pytest.raises(OSError):
        projects.create_project("Broken project", parent)
    assert not (parent / "Broken project").exists()


def test_existing_project_folder_is_not_overwritten(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    parent = tmp_path / "projects"
    parent.mkdir()
    create_project("Test", parent)

    with pytest.raises(FileExistsError):
        create_project("Test", parent)


def test_load_and_append_measurement(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    parent = tmp_path / "projects"
    parent.mkdir()
    create_project("Test", parent)
    project_dir = parent / "Test"

    loaded = load_project(project_dir)
    assert loaded["project_name"] == "Test"
    add_measurement(project_dir, {"mode": "MMM", "driver": "Wideband R"})

    data = json.loads((project_dir / "awavesq-project.json").read_text(encoding="utf-8"))
    assert len(data["measurements"]) == 1
    assert data["measurements"][0]["driver"] == "Wideband R"


def test_reserved_windows_device_names_are_prefixed():
    assert safe_folder_name("CON") == "_CON"
    assert safe_folder_name("LPT1.txt") == "_LPT1.txt"


def test_create_project_creates_missing_parent_directories(tmp_path, monkeypatch):
    local = tmp_path / "local"
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    parent = tmp_path / "new" / "nested" / "projects"

    manifest = create_project("New project", parent)

    assert (parent / manifest["folder_name"] / "awavesq-project.json").is_file()


def test_update_project_manifest_fields_and_protects_identity(tmp_path, monkeypatch):
    from awavesq.infrastructure.projects.repository import update_project_manifest_fields

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    parent = tmp_path / "projects"
    parent.mkdir()
    manifest = create_project("Update test", parent)
    project_dir = parent / manifest["folder_name"]

    updated = update_project_manifest_fields(
        project_dir, {"speaker_workflows": {"wide_r": {"gain_db": 0.5}}}
    )
    assert updated["speaker_workflows"]["wide_r"]["gain_db"] == 0.5
    assert load_project(project_dir)["project_name"] == "Update test"
    with pytest.raises(ValueError, match="system|системные"):
        update_project_manifest_fields(project_dir, {"project_name": "changed"})


def test_append_validation_history_keeps_latest_limit(tmp_path, monkeypatch):
    from awavesq.infrastructure.projects.repository import append_validation_history

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    parent = tmp_path / "projects"
    parent.mkdir()
    manifest = create_project("Validation history", parent)
    project_dir = parent / manifest["folder_name"]

    for index in range(4):
        append_validation_history(project_dir, "wide_r", {"iteration": index}, limit=2)
    loaded = load_project(project_dir)
    assert loaded["validation_history"]["wide_r"] == [
        {"iteration": 2}, {"iteration": 3}
    ]


def test_append_sweep_measurement_updates_progress_atomically(tmp_path, monkeypatch):
    from awavesq.infrastructure.projects.repository import append_sweep_measurement

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    parent = tmp_path / "projects"
    parent.mkdir()
    manifest = create_project("Sweep history", parent)
    project_dir = parent / manifest["folder_name"]

    updated = append_sweep_measurement(
        project_dir, "wide_r", {"step_name": "Wide R"},
        completed_steps=[2, 0, 2], step_index=2,
    )
    assert updated["sweep_measurements"]["wide_r"] == [{"step_name": "Wide R"}]
    assert updated["sweep_completed_steps"] == [0, 2]
    assert updated["sweep_step_index"] == 2



def test_storage_directory_owns_layout_and_rejects_unknown_areas(tmp_path, monkeypatch):
    from awavesq.infrastructure.projects.repository import storage_directory

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    parent = tmp_path / "projects"
    parent.mkdir()
    manifest = create_project("Storage test", parent)
    project_dir = parent / manifest["folder_name"]

    mmm_dir = storage_directory(project_dir, "Measurements/MMM", "Wideband R")
    assert mmm_dir == project_dir / "Measurements" / "MMM" / "Wideband R"
    assert mmm_dir.is_dir()
    with pytest.raises(ValueError, match="Недопустимый"):
        storage_directory(project_dir, "../outside")
    with pytest.raises(ValueError, match="Без проекта"):
        storage_directory(None, "Exports")



def test_project_manifest_rejects_non_object_and_corrupt_measurement_list(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    manifest_path = project / "awavesq-project.json"
    manifest_path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON-объект"):
        load_project(project)

    manifest_path.write_text(json.dumps({
        "application": "AwaveSQ", "project_format_version": 1,
        "measurements": {},
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="Повреждён список"):
        add_measurement(project, {"mode": "MMM"})


def test_manifest_updates_cannot_override_project_directory(tmp_path, monkeypatch):
    from awavesq.infrastructure.projects.repository import update_project_manifest_fields

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    parent = tmp_path / "projects"
    parent.mkdir()
    manifest = create_project("Protect path", parent)
    project_dir = parent / manifest["folder_name"]
    with pytest.raises(ValueError, match="Нельзя изменять"):
        update_project_manifest_fields(project_dir, {"project_dir": str(tmp_path)})


def test_sweep_manifest_rejects_invalid_progress_and_mismatched_speaker(tmp_path, monkeypatch):
    from awavesq.infrastructure.projects.repository import append_sweep_measurement

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    parent = tmp_path / "projects"
    parent.mkdir()
    manifest = create_project("Sweep integrity", parent)
    project_dir = parent / manifest["folder_name"]
    with pytest.raises(ValueError, match="не совпадает"):
        append_sweep_measurement(
            project_dir, "wide_r", {"speaker_id": "wide_l"}, [0], 0
        )
    with pytest.raises(ValueError, match="должен присутствовать"):
        append_sweep_measurement(
            project_dir, "wide_r", {"speaker_id": "wide_r"}, [0], 1
        )


def test_storage_directory_requires_a_valid_project_manifest(tmp_path):
    from awavesq.infrastructure.projects.repository import storage_directory

    project = tmp_path / "not-a-project"
    project.mkdir()
    (project / "awavesq-project.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Формат проекта"):
        storage_directory(project, "Exports")
