# AwaveSQ

Windows desktop application for automotive audio measurement and tuning.

## Current test build: 0.6.0-alpha

This is an early measurement-foundation build. It is not yet a complete acoustic measurement or AutoEQ application.

### Implemented in this build

- Enumerate audio input devices and display host API, input-channel count, and default sample rate.
- Select an input device, sample rate, and one or two input channels.
- Record a three-second raw WAV diagnostic capture.
- Report peak and RMS input levels in dBFS and flag near-full-scale clipping.
- Load and validate two-column microphone calibration files (frequency in Hz, correction in dB), separately for 0° and 90° orientation.
- Interpolate microphone correction data for later spectrum processing; calibration is not applied to the diagnostic WAV capture.
- Unit tests for calibration parsing and correction interpolation.

### Not implemented yet

- MMM capture and spatial averaging.
- Logarithmic sweep capture and acoustic timing-reference detection.
- Impulse response, phase, group delay, and delay alignment.
- AutoEQ optimization and calculated 31-band PEQ.
- Persistent project/session storage and Awave A10D transfer.

The planned sweep timing reference is the right CDT ES-02A, using an REW-style acoustic reference signal before each measurement sweep.

### Test procedure

1. Install and launch the application.
2. Connect the Eversolo EM-01 (or another supported USB measurement microphone).
3. Open **Микрофон**, refresh the device list, and select the microphone input.
4. Select 48 kHz and one input channel initially.
5. Load the matching 0° or 90° calibration file. The file is validated and its frequency coverage is shown.
6. Run the three-second input test. The app saves a raw WAV file and displays peak/RMS levels and clipping status.
7. Repeat at another supported sample rate only if the device supports it.

The input test does not estimate SNR: no known acoustic test signal is generated in this build. A WAV recording and level report do not constitute a calibrated acoustic measurement.

### Build

Windows x64 installer is produced by GitHub Actions. Unit tests run before packaging.
