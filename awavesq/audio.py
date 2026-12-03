"""Backward-compatible public API for audio input diagnostics."""
from awavesq.domain.audio import CaptureReport, InputDevice
from awavesq.infrastructure.audio.input_capture import (
    capture_input_test,
    list_input_devices,
    validate_input,
)

__all__ = [
    "InputDevice", "CaptureReport", "list_input_devices",
    "validate_input", "capture_input_test",
]
