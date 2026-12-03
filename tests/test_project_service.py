"""Tests for injected project persistence ports."""
def test_project_service_delegates_to_injected_repository():
    from awavesq.application.project_service import ProjectService

    class FakeRepository:
        def create_project(self, name, parent):
            return {"name": name, "parent": parent}

    service = ProjectService(FakeRepository())
    assert service.create_project("test", "/tmp") == {"name": "test", "parent": "/tmp"}
