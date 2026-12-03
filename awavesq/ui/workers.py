"""Qt worker adapters for asynchronous audio capture and sweep analysis.

These classes are UI infrastructure: they coordinate background execution and
publish results through Qt signals. Numerical analysis remains in core modules.
"""
import threading
from pathlib import Path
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
            recording, wav_path = self.measurement_service.capture_sweep(
                self.input_device, self.output_device, self.stimulus,
                cancel_event=self.cancel_event,
                output_directory=self.output_directory,
            )
            analysis = self.measurement_service.analyze_sweep_recording(recording, self.stimulus)
            payload = self.measurement_service.save_sweep_analysis(
                self.output_directory, self.speaker_id, self.step_name,
                self.sample_rate, self.stimulus, wav_path, analysis,
            )
            self.result_ready.emit(payload)
        except Exception as exc:
            self.failed.emit(str(exc))
