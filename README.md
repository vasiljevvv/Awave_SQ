# AwaveSQ

Windows desktop application for automotive audio measurement and tuning.

## Current development build: 0.7.0-alpha

This is an early measurement build. MMM capture is implemented as an experimental first end-to-end measurement mode; it is not yet a complete calibrated acoustic measurement or AutoEQ application.

### Implemented

- Enumerate audio input and output devices with host API and device information.
- Select a USB microphone input and an audio output device independently.
- Record a three-second raw WAV diagnostic capture and report peak/RMS levels and clipping.
- Load and validate two-column microphone calibration files for 0° and 90° orientation.
- Interpolate calibration corrections on a logarithmic frequency axis.
- Generate periodic pink noise and perform simultaneous mono duplex playback/capture.
- Calculate a power-spectrum transfer estimate from paired input/output data and average multiple spectral segments.
- Apply the selected microphone calibration to the MMM response.
- Display the normalized response and save the raw microphone recording as WAV plus frequency-response data as CSV.
- Store new diagnostic and measurement files under the stable per-user AwaveSQ data directory.
- Unit tests for calibration parsing/interpolation, pink-noise generation and synthetic MMM spectrum analysis.

### MMM limitations in this alpha

- The curve is normalized to the median 500–1000 Hz level. It is a relative response, not an absolute SPL measurement.
- MMM is magnitude-only. It does not produce impulse response, phase, group delay or acoustic delay.
- The first implementation uses one microphone input channel and one output channel.
- For duplex capture, input and output devices must use the same PortAudio Host API (for example, both WASAPI).
- It requires the user to keep the playback level fixed and move the microphone slowly through the listening-area region.
- The application does not yet calculate a trustworthy SNR or automatic repeatability score. A successful capture alone does not certify measurement quality.
- The acoustic transfer includes the playback chain, loudspeaker, cabin and microphone. Use the same playback route and system settings when comparing measurements.
- Physical validation against REW and repeated in-car measurements is still required before treating the MMM result as a reference-grade measurement.

### Not implemented yet

- Logarithmic sweep and acoustic timing-reference detection.
- Impulse response, phase, group delay and delay alignment.
- Experimental AutoEQ with up to 31 RBJ peaking filters, custom target-curve import, joint boost/cut fitting and a headroom estimate.
- Experimental magnitude-only acoustic crossover synthesis for Linkwitz–Riley and Butterworth targets (12–48 dB/oct), with automatic digital-section count/frequency/Q selection.
- Persistent measurement projects/session management.
- Awave A10D export and AEC diagnostics UI.

The planned sweep timing reference is the right CDT ES-02A, using an REW-style acoustic reference signal before each measurement sweep.

### First MMM test

1. Install and launch AwaveSQ.
2. Connect the Eversolo EM-01 (or another supported USB measurement microphone).
3. Open **Микрофон**, refresh devices and select the microphone input. Choose 48 kHz and one input channel.
4. Load the correct 0° or 90° calibration file.
5. Open **MMM** and select an output device using the same Host API as the microphone input (preferably WASAPI for both).
6. Set a conservative amplifier/system volume first. Start with the default digital noise level of -20 dBFS RMS.
7. Set the recording length in samples (default 1,440,000 = 30 s at 48 kHz) and the spectral averaging window in samples (default 8192), start MMM and slowly move the microphone through the listening-area region. Do not change volume or routing during the measurement.
8. Inspect the response graph. The curve is normalized to 500–1000 Hz. WAV and CSV files are saved under %LOCALAPPDATA%\AwaveSQ\Measurements\MMM.

If the input and output devices cannot be opened as a duplex pair, choose matching Host API entries for both devices. Do not increase the playback level to compensate for a weak input until the amplifier and speaker safety have been checked.

### Build

The Windows x64 installer is produced by GitHub Actions. Unit tests run before packaging.

### Export MMM for REW comparison

After a successful MMM measurement, use **Экспорт пакета для REW** to create a ZIP archive. The package contains:

- Synchronized stereo IEEE-float32 WAV: channel 1 is the exact digital stimulus sent to the output, channel 2 is the raw microphone input.
- Separate float32 WAV files for the stimulus and microphone input. Samples are not normalized, resampled, compressed or denoised during export.
- Three two-column frequency/magnitude text files (raw, microphone-calibrated and 500–1000 Hz normalized), limited to 20 Hz–20 kHz. They contain no phase column because MMM does not measure phase.
- `metadata.json` with device/host API, sample rate, duration, signal levels, calibration selection, segment count and capture warnings.
- The selected microphone calibration file, when its source file is still accessible.

In REW, import a response text file as a frequency response for magnitude comparison. The WAV files are source recordings, **not** impulse responses; do not load them as IRs or infer phase, group delay or acoustic delay from MMM. The stereo channel order is documented in metadata. For an algorithm comparison, analyze the same captured signal/reference pair with both systems; for a full system comparison, perform matched MMM measurements with unchanged playback routing, volume and microphone movement procedure.


### MMM sample-count controls

- Recording length is specified as an exact sample count (default 1,440,000 samples; 30 s at 48 kHz). The UI shows the equivalent duration for the selected sample rate.
- RTA-style time averaging is specified independently in samples (default 480,000 = 10 s at 48 kHz). The displayed/exported response is power-averaged over the most recent averaging interval; the complete recording remains preserved. The analysis uses a fixed 8192-sample FFT with 50% overlap, so the averaging-time control does not alter frequency resolution.
- The MMM WAV is synchronized stereo IEEE-float32: channel 1 is the digital output reference and channel 2 is the raw microphone input. The recording length is exact in samples.


### Experimental AutoEQ and acoustic crossover engine

The first calculation engine is now present and connected to the interface:

- Load an in-car response from MMM or import a REW-style FRD/TXT/CSV magnitude trace.
- Load a custom target response or use a flat 0 dB target. Curves are normalized to the median 500–1000 Hz level.
- Optimize up to 31 RBJ peaking sections. Positive and negative gains are both allowed and fitted as one cascade; the response is calculated from the complex product of the biquad transfer functions.
- Display the measured, target and predicted responses, the selected PEQ values, the residual RMS error, maximum EQ lift and a recommended preamp attenuation.
- For an acoustic crossover, select HPF/LPF, Linkwitz–Riley or Butterworth, acoustic frequency and 12/24/36/48 dB/oct. The solver selects the number of digital biquad sections and optimizes their digital frequency and Q against the measured driver response.

Important limits of this first iteration:

- Crossover synthesis currently optimizes magnitude only. It does not claim correct phase, group delay, acoustic polarity or multi-way summation. Those require the planned sweep/impulse-response engine and valid timing reference.
- Supported acoustic target families in the UI are Linkwitz–Riley and Butterworth. Bessel and other alignments are not implemented yet.
- Null rejection based on multi-position repeatability, advanced regularization, optimizer confidence scoring and direct DSP A10D export remain future work.
- The optimizer is experimental and requires matched REW comparisons and physical validation in the vehicle before relying on its filters for final tuning.
