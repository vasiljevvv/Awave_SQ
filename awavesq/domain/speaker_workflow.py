"""Independent, serializable tuning state for each loudspeaker.

The state machine keeps measurements and derived stages isolated per speaker.
Changing an upstream stage invalidates only dependent results for that speaker.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


def default_crossover_settings(speaker_id: str) -> dict[str, Any]:
    """Conservative starting crossovers for the known AwaveSQ vehicle layout."""
    defaults = {
        "wide_l": (True, 4, 400, False, 4, 20000),
        "wide_r": (True, 4, 400, False, 4, 20000),
        "mid_l": (True, 4, 70, True, 4, 400),
        "mid_r": (True, 4, 70, True, 4, 400),
        "sub": (True, 4, 20, True, 4, 70),
        # Rear-fill starting point only; confirm against the installed rear
        # drivers and measured response before using it.
        "rear_l": (True, 4, 300, True, 4, 5000),
        "rear_r": (True, 4, 300, True, 4, 5000),
    }
    hpf_on, hpf_order, hpf_hz, lpf_on, lpf_order, lpf_hz = defaults.get(
        str(speaker_id), (False, 4, 20, False, 4, 20000)
    )
    return {
        "hpf_enabled": hpf_on, "hpf_order": hpf_order, "hpf_frequency_hz": hpf_hz,
        "lpf_enabled": lpf_on, "lpf_order": lpf_order, "lpf_frequency_hz": lpf_hz,
        "family": "Linkwitz-Riley",
    }


@dataclass
class SpeakerWorkflowState:
    speaker_id: str
    display_name: str
    driver_type: str = "custom"
    model: str = ""
    measurement: dict[str, Any] | None = None
    acoustic_crossover: dict[str, Any] | None = None
    target: dict[str, Any] | None = None
    digital_crossover: dict[str, Any] | None = None
    peq: list[dict[str, Any]] = field(default_factory=list)
    preamp_db: float = 0.0
    level_trim_db: float = 0.0
    measured_spl_db: float | None = None
    level_alignment_target_spl_db: float | None = None
    target_level_db: float | None = None
    validation_history: list[dict[str, Any]] = field(default_factory=list)
    dsp_input_channel: str = ""
    dsp_output_channel: str = ""
    polarity_inverted: bool = False
    phase_rotation_deg: int = 0
    transfer_status: dict[str, str] = field(default_factory=dict)
    rear_profile: str = "off"
    geometric_delay_ms: float = 0.0
    rear_fill_delay_ms: float = 0.0

    def set_phase_rotation(self, degrees: int) -> None:
        value = int(degrees)
        if value < 0 or value > 360 or value % 6:
            raise ValueError("Phase Rotation должен быть 0…360° с шагом 6°.")
        if value != self.phase_rotation_deg:
            self.phase_rotation_deg = value
            self.validation_history = []
            self.transfer_status = {}

    def _clear_level_match(self) -> None:
        self.level_trim_db = 0.0
        self.measured_spl_db = None
        self.level_alignment_target_spl_db = None

    def set_measurement(self, measurement: dict[str, Any]) -> None:
        self.measurement = dict(measurement)
        self.acoustic_crossover = None
        self.digital_crossover = None
        self.peq = []
        self.preamp_db = 0.0
        self._clear_level_match()
        self.target_level_db = None
        self.validation_history = []
        self.transfer_status = {}

    def set_acoustic_crossover(self, crossover: dict[str, Any]) -> None:
        self.acoustic_crossover = dict(crossover)
        self.digital_crossover = None
        self.peq = []
        self.preamp_db = 0.0
        self._clear_level_match()
        self.validation_history = []
        self.transfer_status = {}

    def set_target(self, target: dict[str, Any]) -> None:
        self.target = dict(target)
        self.digital_crossover = None
        self.peq = []
        self.preamp_db = 0.0
        self.target_level_db = None
        self._clear_level_match()
        self.validation_history = []
        self.transfer_status = {}

    def set_digital_crossover(self, crossover: dict[str, Any]) -> None:
        self.digital_crossover = dict(crossover)
        self.peq = []
        self.preamp_db = 0.0
        self._clear_level_match()
        self.validation_history = []
        self.transfer_status = {}

    def set_equalization(self, filters: list[dict[str, Any]], preamp_db: float) -> None:
        if self.digital_crossover is None:
            raise ValueError("Сначала необходимо рассчитать цифровой кроссовер.")
        if any(float(item.get("gain_db", 0.0)) > 6.000001 for item in filters):
            raise ValueError("Усиление отдельного PEQ-фильтра не может превышать +6 дБ.")
        if any(float(item.get("gain_db", 0.0)) < -15.000001 for item in filters):
            raise ValueError("Срез отдельного PEQ-фильтра не может превышать −15 дБ.")
        self.peq = [dict(item) for item in filters]
        self.preamp_db = min(0.0, float(preamp_db))
        self._clear_level_match()
        self.validation_history = []
        self.transfer_status = {}

    def invalidate_from(self, stage: str) -> None:
        order = ("measurement", "acoustic_crossover", "target", "digital_crossover", "peq")
        if stage not in order:
            raise ValueError(f"Неизвестный этап: {stage}")
        index = order.index(stage)
        for name in order[index:]:
            if name == "measurement":
                self.measurement = None
            elif name == "peq":
                self.peq = []
                self.preamp_db = 0.0
            else:
                setattr(self, name, None)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "SpeakerWorkflowState":
        allowed = cls.__dataclass_fields__.keys()
        values = {key: value for key, value in payload.items() if key in allowed}
        return cls(**values)
