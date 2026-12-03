import pytest

from awavesq.speaker_workflow import SpeakerWorkflowState, default_crossover_settings


def test_each_speaker_keeps_independent_workflow_state():
    left = SpeakerWorkflowState("wide_l", "Широкополосник L")
    right = SpeakerWorkflowState("wide_r", "Широкополосник R")
    left.set_measurement({"source": "MMM", "path": "left.csv"})
    right.set_measurement({"source": "REW", "path": "right.frd"})
    assert left.measurement["path"] != right.measurement["path"]
    assert left.acoustic_crossover is None
    assert right.acoustic_crossover is None


def test_upstream_change_invalidates_only_dependent_stages():
    state = SpeakerWorkflowState("mid_l", "Мидбас L")
    state.set_measurement({"source": "MMM"})
    state.set_acoustic_crossover({"hpf_hz": 70, "lpf_hz": 400})
    state.set_target({"curve": "custom", "level_db": -1.0})
    state.set_digital_crossover({"hpf": "LR24", "lpf": "LR24"})
    state.set_equalization([{"frequency_hz": 120, "gain_db": 2.5}], -3.0)
    state.set_acoustic_crossover({"hpf_hz": 80, "lpf_hz": 400})
    assert state.measurement is not None
    assert state.target is not None
    assert state.digital_crossover is None
    assert state.peq == []
    assert state.preamp_db == 0.0


def test_per_filter_boost_ceiling_matches_a10d_six_db_limit():
    state = SpeakerWorkflowState("wide_r", "Широкополосник R")
    state.set_digital_crossover({"hpf": "LR24"})
    state.set_equalization([{"frequency_hz": 1000, "gain_db": 6.0}], -4.0)
    assert state.peq[0]["gain_db"] == 6.0
    try:
        state.set_equalization([{"frequency_hz": 1000, "gain_db": 6.1}], -4.0)
    except ValueError:
        pass
    else:
        raise AssertionError("Boosts above +6 dB must be rejected")


def test_speaker_state_round_trips_measurement_target_and_crossover_settings():
    state = SpeakerWorkflowState("rear_l", "Тыл L", model="не задан")
    state.set_measurement({
        "source": "REW",
        "frequencies_hz": [100.0, 200.0, 400.0],
        "response_db": [-2.0, 0.0, -1.0],
    })
    state.target = {
        "source_name": "Velvet Abyss",
        "frequencies_hz": [100.0, 200.0, 400.0],
        "response_db": [1.0, 0.0, -1.0],
    }
    state.acoustic_crossover = default_crossover_settings("rear_l")
    restored = SpeakerWorkflowState.from_dict(state.to_dict())
    assert restored.speaker_id == "rear_l"
    assert restored.model == "не задан"
    assert restored.measurement == state.measurement
    assert restored.target == state.target
    assert restored.acoustic_crossover == state.acoustic_crossover



def test_default_crossovers_match_configured_front_system_bands():
    wide = default_crossover_settings("wide_r")
    mid = default_crossover_settings("mid_l")
    sub = default_crossover_settings("sub")
    assert wide["hpf_enabled"] and wide["hpf_frequency_hz"] == 400
    assert not wide["lpf_enabled"]
    assert mid["hpf_frequency_hz"] == 70 and mid["lpf_frequency_hz"] == 400
    assert mid["hpf_enabled"] and mid["lpf_enabled"]
    assert sub["hpf_frequency_hz"] == 20 and sub["lpf_frequency_hz"] == 70
    assert sub["hpf_enabled"] and sub["lpf_enabled"]


def test_rear_fill_crossover_is_explicitly_a_provisional_starting_point():
    rear = default_crossover_settings("rear_l")
    assert rear["hpf_frequency_hz"] == 300
    assert rear["lpf_frequency_hz"] == 5000


def test_speaker_state_persists_absolute_spl_and_common_target():
    state = SpeakerWorkflowState("wide_l", "Широкополосник L")
    state.measured_spl_db = 78.4
    state.level_alignment_target_spl_db = 78.4
    state.level_trim_db = 0.0
    restored = SpeakerWorkflowState.from_dict(state.to_dict())
    assert restored.measured_spl_db == 78.4
    assert restored.level_alignment_target_spl_db == 78.4
    assert restored.level_trim_db == 0.0


def test_phase_rotation_accepts_only_6_degree_steps_and_invalidates_predictions():
    state = SpeakerWorkflowState("wide_l", "CDT L")
    state.transfer_status = {"phase_rotation": "calculated"}
    state.set_phase_rotation(354)
    assert state.phase_rotation_deg == 354
    assert state.transfer_status == {}
    with pytest.raises(ValueError, match="шагом 6"):
        state.set_phase_rotation(355)
    with pytest.raises(ValueError, match="0…360"):
        state.set_phase_rotation(366)


def test_setting_unchanged_phase_rotation_preserves_validation_history_and_status():
    state = SpeakerWorkflowState("wide_l", "CDT L")
    state.phase_rotation_deg = 0
    state.validation_history = [{"passed": True, "created_at": "synthetic"}]
    state.transfer_status = {"routing": "configured", "phase_rotation": "user_confirmed"}
    state.set_phase_rotation(0)
    assert state.validation_history == [{"passed": True, "created_at": "synthetic"}]
    assert state.transfer_status == {
        "routing": "configured",
        "phase_rotation": "user_confirmed",
    }
