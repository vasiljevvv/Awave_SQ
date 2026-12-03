"""Qt worker adapters for asynchronous audio capture and sweep analysis.

These classes are UI infrastructure: they coordinate background execution and
publish results through Qt signals. Numerical analysis remains in core modules.
"""
import json
import threading
from pathlib import Path

import numpy as np
from PySide6.QtCore import QThread, Signal



class MmmWorker(QThread):
    result_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, input_device, output_device, sample_rate, record_samples, averages_count, level_dbfs, calibration, output_dir, normalization_band_hz, measurement_service):
        super().__init__()
        import threading
        self.cancel_event = threading.Event()
        self.measurement_service = measurement_service
        self.args = (input_device, output_device, sample_rate, record_samples, averages_count, level_dbfs,
                     calibration, output_dir, self.cancel_event, normalization_band_hz)

    def run(self):
        try:
            self.result_ready.emit(self.measurement_service.capture_mmm(*self.args))
        except Exception as exc:
            self.failed.emit(str(exc))


class SweepWorker(QThread):
    result_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, input_device, output_device, sample_rate, stimulus,
                 output_directory, speaker_id, step_name, measurement_service):
        super().__init__()
        import threading
        self.cancel_event = threading.Event()
        self.measurement_service = measurement_service
        self.input_device = int(input_device)
        self.output_device = int(output_device)
        self.sample_rate = int(sample_rate)
        self.stimulus = stimulus
        self.output_directory = Path(output_directory)
        self.speaker_id = str(speaker_id)
        self.step_name = str(step_name)

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        try:
            import json
            self.output_directory.mkdir(parents=True, exist_ok=True)
            recording, wav_path = self.measurement_service.capture_sweep(
                self.input_device, self.output_device, self.stimulus,
                cancel_event=self.cancel_event,
                output_directory=self.output_directory,
            )
            analysis = self.measurement_service.analyze_sweep_recording(recording, self.stimulus)
            frequency_csv = self.output_directory / "frequency_response.csv"
            impulse_csv = self.output_directory / "impulse_response.csv"
            np.savetxt(
                frequency_csv,
                np.column_stack((
                    analysis.frequencies_hz, analysis.magnitude_db,
                    analysis.phase_rad, analysis.group_delay_ms,
                )),
                delimiter=",",
                header="frequency_hz,magnitude_db,phase_rad,group_delay_ms",
                comments="",
            )
            np.savetxt(
                impulse_csv,
                np.column_stack((analysis.impulse_time_seconds, analysis.impulse_response)),
                delimiter=",", header="time_seconds,amplitude", comments="",
            )
            np.savez_compressed(
                self.output_directory / "sweep_analysis.npz",
                frequencies_hz=analysis.frequencies_hz,
                magnitude_db=analysis.magnitude_db,
                phase_rad=analysis.phase_rad,
                group_delay_ms=analysis.group_delay_ms,
                impulse_response=analysis.impulse_response,
                impulse_time_seconds=analysis.impulse_time_seconds,
            )
            metadata = {
                "speaker_id": self.speaker_id,
                "step_name": self.step_name,
                "sample_rate": self.sample_rate,
                "sweep_channel": self.stimulus.sweep_channel,
                "reference_channel": self.stimulus.reference_channel,
                "arrival_delay_ms": analysis.arrival_delay_ms,
                "clock_drift_ppm": analysis.clock_drift_ppm,
                "marker_first_sample": analysis.timing_markers.first_sample,
                "marker_second_sample": analysis.timing_markers.second_sample,
                "marker_expected_separation_samples": analysis.timing_markers.expected_separation_samples,
                "marker_observed_separation_samples": analysis.timing_markers.observed_separation_samples,
                "marker_correlation_first": analysis.timing_markers.correlation_first,
                "marker_correlation_second": analysis.timing_markers.correlation_second,
                "wav_file": str(wav_path),
                "frequency_response_file": str(frequency_csv),
                "impulse_response_file": str(impulse_csv),
            }
            metadata_path = self.output_directory / "metadata.json"
            metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
            self.result_ready.emit({
                "metadata": metadata,
                "analysis": analysis,
                "folder": str(self.output_directory),
                "metadata_file": str(metadata_path),
            })
        except Exception as exc:
            self.failed.emit(str(exc))
