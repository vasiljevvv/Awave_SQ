"""Tests for the application export-service boundary."""

def test_export_service_delegates_to_injected_port():
    from awavesq.application.export_service import ExportService

    class FakePort:
        def build_dsp_transfer_package(self, value, *, dsp_model="Awave A10D"):
            return ("package", value, dsp_model)
        def export_dsp_transfer_package(self, package, folder):
            return (package, folder)
        def format_peq_tsv(self, filters, bands):
            return f"{len(filters)}:{bands}"
        def export_mmm_rew(self, *args):
            return args

    service = ExportService(FakePort())
    package = service.build_dsp_transfer_package({"ch": 1})
    assert package == ("package", {"ch": 1}, "Awave A10D")
    assert service.export_dsp_transfer_package(package, "out") == (package, "out")
    assert service.format_peq_tsv([1, 2], 31) == "2:31"
    assert service.export_mmm_rew("result", "zip") == ("result", "zip", None, None)

def test_export_service_delegates_sweep_sum_persistence():
    from awavesq.application.export_service import ExportService

    marker = object()

    class FakePort:
        def export_sweep_sum(self, result, destination_prefix):
            assert result == "result"
            assert destination_prefix == "export/pair"
            return marker

    assert ExportService(FakePort()).export_sweep_sum("result", "export/pair") is marker
