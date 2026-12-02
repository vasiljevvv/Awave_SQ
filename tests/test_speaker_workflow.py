from awavesq.speaker_workflow import SpeakerWorkflowState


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


def test_speaker_state_round_trips_as_json_compatible_dict():
    state = SpeakerWorkflowState("rear_l", "Тыл L", model="не задан")
    state.set_measurement({"source": "REW"})
    restored = SpeakerWorkflowState.from_dict(state.to_dict())
    assert restored.speaker_id == "rear_l"
    assert restored.model == "не задан"
    assert restored.measurement == {"source": "REW"}
