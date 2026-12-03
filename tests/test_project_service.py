"""Tests for injected project persistence ports."""
def test_project_service_delegates_to_injected_repository():
    from awavesq.application.project_service import ProjectService

    class FakeRepository:
        def create_project(self, name, parent):
            return {"name": name, "parent": parent}

    service = ProjectService(FakeRepository())
    assert service.create_project("test", "/tmp") == {"name": "test", "parent": "/tmp"}



def test_project_service_delegates_manifest_transactions():
    from awavesq.application.project_service import ProjectService

    class FakeRepository:
        def update_project_manifest_fields(self, project_dir, updates):
            return {"project_dir": project_dir, **updates}

        def append_validation_history(self, project_dir, speaker_id, item, limit=50):
            return {"speaker_id": speaker_id, "item": item, "limit": limit}

        def append_sweep_measurement(self, project_dir, speaker_id, metadata, completed_steps, step_index):
            return {"speaker_id": speaker_id, "metadata": metadata,
                    "completed_steps": completed_steps, "step_index": step_index}

    service = ProjectService(FakeRepository())
    assert service.update_project_manifest_fields("/project", {"a": 1})["a"] == 1
    assert service.append_validation_history("/project", "wide_r", {"passed": True})["limit"] == 50
    sweep = service.append_sweep_measurement("/project", "wide_r", {"step": 1}, [0], 0)
    assert sweep["completed_steps"] == [0]
