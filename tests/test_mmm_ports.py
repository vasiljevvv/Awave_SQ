from awavesq.core.mmm_ports import MmmAudioCapturePort, MmmCapturedAudio


class SyntheticCapture:
    def capture(self, request):
        return MmmCapturedAudio(
            input_samples=(0.0, 0.1),
            output_reference_samples=(0.0, 0.1),
            sample_rate_hz=request.analysis_config.sample_rate_hz,
            duration_seconds=2.0 / request.analysis_config.sample_rate_hz,
            input_peak=0.1,
            output_peak=0.1,
            input_rms=0.1 / 2**0.5,
        )


def test_audio_capture_port_is_structurally_implementable_without_hardware():
    from awavesq.core.mmm_contracts import MmmCaptureRequest

    adapter: MmmAudioCapturePort[tuple[float, ...]] = SyntheticCapture()
    request = MmmCaptureRequest("synthetic-mic", "synthetic-output", 1440000)
    captured = adapter.capture(request)
    assert captured.sample_rate_hz == 48000
    assert len(captured.input_samples) == len(captured.output_reference_samples)
