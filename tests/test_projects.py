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
