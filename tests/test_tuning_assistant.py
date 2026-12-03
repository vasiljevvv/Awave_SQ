import pytest

from awavesq.tuning_assistant import evaluate_tuning_workflow


def ready_snapshot():
    return {
        "project_exists": True,
        "speaker_selected": True,
        "microphone_selected": True,
        "calibration_valid": True,
        "measurement_ready": True,
        "measurement_quality": {
            "clipped": False,
            "routing_valid": True,
            "calibration_coverage_valid": True,
            "snr_db": 32.0,
            "repeatability_p95_db": 0.4,
            "absolute_spl_available": False,
        },
        "target_and_crossover_ready": True,
        "autoeq_ready": True,
        "post_eq_validation_passed": True,
        "validation_repeatable": True,
        "level_alignment_ready": True,
        "sweep_integration_ready": True,
    }


@pytest.mark.parametrize(
    ("key", "stage", "page"),
    [
        ("project_exists", "project", 0),
        ("speaker_selected", "speaker", 1),
        ("microphone_selected", "microphone", 2),
        ("calibration_valid", "calibration", 2),
        ("measurement_ready", "mmm", 3),
        ("target_and_crossover_ready", "target_crossover", 4),
        ("autoeq_ready", "autoeq", 5),
        ("post_eq_validation_passed", "validation", 6),
        ("validation_repeatable", "validation_repeatability", 6),
        ("level_alignment_ready", "level_alignment", 7),
        ("sweep_integration_ready", "sweep", 8),
    ],
)
def test_assistant_selects_first_incomplete_stage(key, stage, page):
    snapshot = ready_snapshot()
    snapshot[key] = False
    advice = evaluate_tuning_workflow(snapshot)
    assert advice.stage_id == stage
    assert advice.page_index == page
    assert advice.status in ("blocked", "ready")


def test_assistant_marks_complete_only_when_all_stages_are_ready():
    advice = evaluate_tuning_workflow(ready_snapshot())
    assert advice.stage_id == "complete"
    assert advice.status == "complete"
    assert any("абсолютный SPL" in warning for warning in advice.warnings)


@pytest.mark.parametrize(
    ("quality", "expected_text"),
    [
        ({"clipped": True}, "клиппирование"),
        ({"routing_valid": False}, "Маршрутизация"),
        ({"calibration_coverage_valid": False}, "Калибровка"),
        ({"snr_db": 12.0}, "сигнал/шум"),
        ({"repeatability_p95_db": 1.8}, "нестабильны"),
    ],
)
def test_bad_measurement_quality_blocks_autoeq(quality, expected_text):
    snapshot = ready_snapshot()
    snapshot["measurement_quality"] = quality
    advice = evaluate_tuning_workflow(snapshot)
    assert advice.stage_id == "measurement_quality"
    assert advice.status == "blocked"
    assert any(expected_text.lower() in blocker.lower() for blocker in advice.blockers)


def test_missing_or_invalid_quality_metrics_do_not_crash():
    snapshot = ready_snapshot()
    snapshot["measurement_quality"] = {"snr_db": "not-a-number"}
    advice = evaluate_tuning_workflow(snapshot)
    assert advice.stage_id == "measurement_quality"
    assert advice.blockers


def test_invalid_snapshot_type_is_rejected():
    with pytest.raises(TypeError):
        evaluate_tuning_workflow(None)
