"""Digital biquad primitives and magnitude-domain acoustic crossover synthesis.

The requested crossover describes the acoustic target. The returned digital
biquads are only a candidate implementation; phase summation still requires
valid complex measurements of every acoustic way.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Sequence

import numpy as np
from scipy.optimize import least_squares
from scipy.signal import besselap

FilterKind = Literal["peaking", "lowpass", "highpass", "lowshelf", "highshelf", "allpass"]
Alignment = Literal["lowpass", "highpass"]


@dataclass(frozen=True)
class Biquad:
    """Normalized digital biquad coefficients and descriptive parameters."""
    b0: float
    b1: float
    b2: float
    a0: float
    a1: float
    a2: float
    kind: str
    frequency_hz: float
    q: float
    gain_db: float = 0.0
    slope: float = 1.0

    @property
    def normalized(self) -> tuple[np.ndarray, np.ndarray]:
        return (
            np.asarray([self.b0, self.b1, self.b2], dtype=float) / self.a0,
            np.asarray([1.0, self.a1 / self.a0, self.a2 / self.a0], dtype=float),
        )


@dataclass(frozen=True)
class CrossoverSolution:
    alignment: str
    acoustic_family: str
    acoustic_order: int
    acoustic_frequency_hz: float
    filters: tuple[Biquad, ...]
    frequencies_hz: np.ndarray
    target_db: np.ndarray
    predicted_db: np.ndarray
    error_rms_db: float
    success: bool
    message: str
    highpass_order: int | None = None
    lowpass_order: int | None = None


def _validate_design(sample_rate: int, frequency_hz: float, q: float) -> None:
    if sample_rate < 8000:
        raise ValueError("Частота дискретизации должна быть не ниже 8 кГц.")
    if not np.isfinite(frequency_hz) or not 0 < frequency_hz < sample_rate / 2:
        raise ValueError("Частота фильтра должна находиться между 0 и Nyquist.")
    if not np.isfinite(q) or q <= 0:
        raise ValueError("Добротность Q должна быть положительной.")


def design_biquad(
    kind: FilterKind,
    sample_rate: int,
    frequency_hz: float,
    q: float = 1 / np.sqrt(2),
    gain_db: float = 0.0,
    slope: float = 1.0,
) -> Biquad:
    """Design RBJ low/high-pass, peaking, shelf or all-pass biquads."""
    _validate_design(sample_rate, frequency_hz, q)
    if kind not in ("peaking", "lowpass", "highpass", "lowshelf", "highshelf", "allpass"):
        raise ValueError(f"Неподдерживаемый тип biquad: {kind}")
    if not np.isfinite(gain_db) or not -24 <= gain_db <= 24:
        raise ValueError("Gain должен находиться в диапазоне от -24 до +24 дБ.")
    if not np.isfinite(slope) or not 0.1 <= slope <= 2.0:
        raise ValueError("Shelf slope S должен находиться в диапазоне 0,1…2,0.")

    omega = 2.0 * np.pi * frequency_hz / sample_rate
    cosine = np.cos(omega)
    alpha = np.sin(omega) / (2.0 * q)

    if kind == "lowpass":
        b0 = (1.0 - cosine) / 2.0
        b1 = 1.0 - cosine
        b2 = (1.0 - cosine) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cosine
        a2 = 1.0 - alpha
    elif kind == "highpass":
        b0 = (1.0 + cosine) / 2.0
        b1 = -(1.0 + cosine)
        b2 = (1.0 + cosine) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cosine
        a2 = 1.0 - alpha
    elif kind == "peaking":
        amplitude = 10.0 ** (gain_db / 40.0)
        b0 = 1.0 + alpha * amplitude
        b1 = -2.0 * cosine
        b2 = 1.0 - alpha * amplitude
        a0 = 1.0 + alpha / amplitude
        a1 = -2.0 * cosine
        a2 = 1.0 - alpha / amplitude
    elif kind == "allpass":
        b0, b1, b2 = 1.0 - alpha, -2.0 * cosine, 1.0 + alpha
        a0, a1, a2 = 1.0 + alpha, -2.0 * cosine, 1.0 - alpha
    else:
        amplitude = 10.0 ** (gain_db / 40.0)
        shelf_alpha = (np.sin(omega) / 2.0) * np.sqrt(
            (amplitude + 1.0 / amplitude) * (1.0 / slope - 1.0) + 2.0
        )
        beta = 2.0 * np.sqrt(amplitude) * shelf_alpha
        if kind == "lowshelf":
            b0 = amplitude * ((amplitude + 1.0) - (amplitude - 1.0) * cosine + beta)
            b1 = 2.0 * amplitude * ((amplitude - 1.0) - (amplitude + 1.0) * cosine)
            b2 = amplitude * ((amplitude + 1.0) - (amplitude - 1.0) * cosine - beta)
            a0 = (amplitude + 1.0) + (amplitude - 1.0) * cosine + beta
            a1 = -2.0 * ((amplitude - 1.0) + (amplitude + 1.0) * cosine)
            a2 = (amplitude + 1.0) + (amplitude - 1.0) * cosine - beta
        else:
            b0 = amplitude * ((amplitude + 1.0) + (amplitude - 1.0) * cosine + beta)
            b1 = -2.0 * amplitude * ((amplitude - 1.0) + (amplitude + 1.0) * cosine)
            b2 = amplitude * ((amplitude + 1.0) + (amplitude - 1.0) * cosine - beta)
            a0 = (amplitude + 1.0) - (amplitude - 1.0) * cosine + beta
            a1 = 2.0 * ((amplitude - 1.0) - (amplitude + 1.0) * cosine)
            a2 = (amplitude + 1.0) - (amplitude - 1.0) * cosine - beta

    return Biquad(
        float(b0), float(b1), float(b2), float(a0), float(a1), float(a2),
        kind, float(frequency_hz), float(q), float(gain_db), float(slope),
    )


def quantize_a10d_biquad(section: Biquad, sample_rate: int) -> Biquad:
    """Round a biquad to Awave A10D PEQ entry precision and limits."""
    frequency = int(np.clip(np.rint(section.frequency_hz), 1, sample_rate // 2 - 1))
    gain = float(np.clip(np.rint(section.gain_db * 10.0) / 10.0, -15.0, 15.0))
    q = float(np.clip(np.rint(section.q * 100.0) / 100.0, 0.30, 15.0))
    return design_biquad(
        section.kind, sample_rate,
        frequency, q, gain, section.slope
    )


def biquad_response(
    section: Biquad, frequencies_hz: np.ndarray, sample_rate: int
) -> np.ndarray:
    """Evaluate the exact complex response of one normalized biquad."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    if np.any(~np.isfinite(frequencies)) or np.any(frequencies < 0) or np.any(frequencies > sample_rate / 2):
        raise ValueError("Частоты должны находиться в диапазоне 0…Nyquist.")
    b, a = section.normalized
    z1 = np.exp(-2j * np.pi * frequencies / sample_rate)
    z2 = z1 * z1
    numerator = b[0] + b[1] * z1 + b[2] * z2
    denominator = a[0] + a[1] * z1 + a[2] * z2
    return numerator / denominator


def cascade_response(
    sections: Sequence[Biquad], frequencies_hz: np.ndarray, sample_rate: int
) -> np.ndarray:
    """Evaluate a cascade by multiplying complex transfer functions."""
    frequencies = np.asarray(frequencies_hz, dtype=float)
    response = np.ones(frequencies.shape, dtype=np.complex128)
    for section in sections:
        response *= biquad_response(section, frequencies, sample_rate)
    return response



def phase_rotation_response(frequencies_hz: np.ndarray, rotation_deg: float) -> np.ndarray:
    """Return the A10D channel phase-rotation control as a complex response.

    The user-confirmed hardware range is 0…360 degrees in 6-degree steps.
    It is not a delay (frequency-proportional phase) or polarity inversion.
    """
    frequencies = np.asarray(frequencies_hz, dtype=float)
    if np.any(~np.isfinite(frequencies)) or np.any(frequencies < 0):
        raise ValueError("Частоты должны быть конечными и неотрицательными.")
    angle = float(rotation_deg)
    if not np.isfinite(angle) or not 0.0 <= angle <= 360.0:
        raise ValueError("Phase Rotation должен быть в диапазоне 0…360°.")
    if not np.isclose(angle / 6.0, round(angle / 6.0), atol=1e-8):
        raise ValueError("Phase Rotation задаётся с шагом 6°.")
    return np.full(frequencies.shape, np.exp(1j * np.deg2rad(angle)), dtype=np.complex128)


def acoustic_crossover_target(
    frequencies_hz: np.ndarray,
    frequency_hz: float,
    order: int = 4,
    alignment: Alignment = "lowpass",
    family: str = "Linkwitz-Riley",
) -> np.ndarray:
    """Return ideal acoustic magnitude target as linear amplitude.

    LR targets are defined for even orders 2, 4, 6 and 8. Butterworth targets
    support orders 2, 4, 6 and 8 and are -3 dB at the nominal frequency.
    """
    frequencies = np.asarray(frequencies_hz, dtype=float)
    if frequency_hz <= 0 or np.any(frequencies < 0):
        raise ValueError("Частоты должны быть неотрицательными, Fc — положительной.")
    if alignment not in ("lowpass", "highpass"):
        raise ValueError("Тип раздела должен быть lowpass или highpass.")
    if order not in (2, 4, 6, 8):
        raise ValueError("Поддерживаются порядки 12, 24, 36 и 48 дБ/окт.")
    ratio = np.maximum(frequencies / frequency_hz, 1e-30)
    family_key = family.strip().lower().replace("-", "").replace(" ", "")
    if family_key in ("linkwitzriley", "lr"):
        # Canonical LR magnitude targets: LR2 is a second-order Butterworth;
        # LR4 is two second-order Butterworth sections; LR6 is two third-order
        # Butterworth sections; LR8 is two fourth-order Butterworth sections.
        exponent = {2: 4, 4: 4, 6: 6, 8: 8}[order]
        power = {2: 0.5, 4: 1.0, 6: 1.0, 8: 1.0}[order]
        denominator = (1.0 + ratio ** exponent) ** power
        if alignment == "lowpass":
            magnitude = 1.0 / denominator
        else:
            magnitude = ratio ** order / denominator
    elif family_key == "bessel":
        # SciPy's magnitude-normalized Bessel prototype is -3 dB at ratio=1.
        _zeros, poles, gain = besselap(order, norm="mag")
        evaluation_ratio = ratio if alignment == "lowpass" else 1.0 / ratio
        polynomial = np.poly(poles)
        response = gain / np.polyval(polynomial, 1j * evaluation_ratio)
        magnitude = np.abs(response)
    elif family_key == "butterworth":
        denominator = np.sqrt(1.0 + ratio ** (2 * order))
        magnitude = 1.0 / denominator if alignment == "lowpass" else ratio ** order / denominator
    else:
        raise ValueError("Поддерживаются акустические цели Linkwitz-Riley, Butterworth и Bessel.")
    if alignment == "lowpass":
        magnitude[frequencies == 0] = 1.0
    else:
        magnitude[frequencies == 0] = 0.0
    return magnitude



def _linkwitz_riley_section_qs(order: int) -> tuple[float, ...]:
    """Canonical second-order-section Q values for realizable LR orders."""
    values = {
        2: (1.0 / np.sqrt(2.0),),
        4: (1.0 / np.sqrt(2.0), 1.0 / np.sqrt(2.0)),
        6: (0.5, 1.0, 1.0),
        8: (0.541196100146197, 1.306562964876377, 0.541196100146197, 1.306562964876377),
    }
    return values[order]





def _bessel_section_qs(order: int) -> tuple[float, ...]:
    """Second-order-section Q values of the magnitude-normalized Bessel prototype."""
    _zeros, poles, _gain = besselap(order, norm="mag")
    values = [
        float(abs(pole) / (-2.0 * pole.real))
        for pole in poles
        if pole.imag > 1e-9
    ]
    return tuple(sorted(values, reverse=True))


def _target_section_count(order: int) -> int:
    # Each RBJ biquad contributes a second-order section.
    return order // 2


def synthesize_acoustic_crossover(
    frequencies_hz: np.ndarray,
    measured_response_db: np.ndarray,
    sample_rate: int,
    acoustic_frequency_hz: float,
    acoustic_order: int = 4,
    alignment: Alignment = "highpass",
    family: str = "Linkwitz-Riley",
    max_q: float = 15.0,
    fit_band_hz: tuple[float, float] | None = None,
    reference_band_hz: tuple[float, float] | None = None,
) -> CrossoverSolution:
    """Fit digital RBJ sections locally around the acoustic transition band.

    The measured response is normalized to its passband median before fitting.
    The objective is weighted least-squares in dB around the transition band.
    This is magnitude-only: no acoustic phase alignment or multi-way summation
    is claimed by this routine.
    """
    frequencies = np.asarray(frequencies_hz, dtype=float).reshape(-1)
    measured = np.asarray(measured_response_db, dtype=float).reshape(-1)
    if frequencies.shape != measured.shape or frequencies.size < 32:
        raise ValueError("Нужно не менее 32 согласованных точек измеренной АЧХ.")
    if np.any(~np.isfinite(frequencies)) or np.any(np.diff(frequencies) <= 0) or frequencies[0] < 0:
        raise ValueError("Частоты должны быть конечными и строго возрастающими.")
    if np.any(~np.isfinite(measured)):
        raise ValueError("Измеренная АЧХ содержит NaN или бесконечные значения.")
    if not 0 < acoustic_frequency_hz < sample_rate / 2:
        raise ValueError("Акустическая частота должна быть ниже Nyquist.")
    if acoustic_order not in (2, 4, 6, 8):
        raise ValueError("Поддерживаются акустические порядки 12, 24, 36 и 48 дБ/окт.")
    if alignment not in ("lowpass", "highpass"):
        raise ValueError("Неподдерживаемое направление фильтра.")
    if not 0.30 < max_q <= 15:
        raise ValueError("max_q должен быть больше 0.30 и не выше 15.")

    target_amp = acoustic_crossover_target(
        frequencies, acoustic_frequency_hz, acoustic_order, alignment, family
    )
    target_db = 20.0 * np.log10(np.maximum(target_amp, 1e-9))
    if alignment == "highpass":
        passband = (frequencies >= acoustic_frequency_hz * 2.0) & (frequencies <= min(acoustic_frequency_hz * 5.0, sample_rate * 0.45))
    else:
        passband = (frequencies >= max(frequencies[0], acoustic_frequency_hz * 0.15)) & (frequencies <= acoustic_frequency_hz * 0.45)
    reference = passband.copy()
    if reference_band_hz is not None:
        ref_low, ref_high = map(float, reference_band_hz)
        reference = (frequencies >= ref_low) & (frequencies <= ref_high)
    if np.count_nonzero(reference) < 5:
        raise ValueError("В измерении недостаточно точек в фиксированной опорной полосе для нормировки.")
    # Normalize the crossover shape against the SAME speaker reference band
    # used by _eq_data(). A different anchor shifts the combined target even
    # when the confirmed target level itself has not changed.
    target_db = target_db - float(np.median(target_db[reference]))
    normalized_measured = measured - float(np.median(measured[reference]))

    fit_low, fit_high = fit_band_hz or (float(frequencies[0]), float(frequencies[-1]))
    # Fit one octave of the actual transition slope, not two octaves and
    # never the full AutoEQ band. For HPF this is Fc/2..Fc; for LPF Fc..2Fc.
    if alignment == "highpass":
        local_low = max(10.0, acoustic_frequency_hz / 2.0, float(fit_low))
        local_high = min(sample_rate * 0.45, acoustic_frequency_hz, float(fit_high))
    else:
        local_low = max(10.0, acoustic_frequency_hz, float(fit_low))
        local_high = min(sample_rate * 0.45, acoustic_frequency_hz * 2.0, float(fit_high))
    fit_mask = (frequencies >= local_low) & (frequencies <= local_high)
    fit_f = frequencies[fit_mask]
    fit_measured = normalized_measured[fit_mask]
    fit_target = target_db[fit_mask]
    if fit_f.size < 24:
        raise ValueError("Недостаточно точек вокруг частоты акустического раздела.")

    # Equal weighting per logarithmic-frequency interval.
    log_f = np.log(np.maximum(fit_f, 1e-9))
    spacing = np.gradient(log_f)
    weights = np.sqrt(spacing / np.mean(spacing))
    digital_kind = "highpass" if alignment == "highpass" else "lowpass"
    max_sections = _target_section_count(acoustic_order)

    def build(parameters: np.ndarray, section_count: int) -> tuple[Biquad, ...]:
        result = []
        for index in range(section_count):
            fc = float(np.exp(parameters[index * 2]))
            q = float(np.exp(parameters[index * 2 + 1]))
            result.append(design_biquad(digital_kind, sample_rate, fc, q))
        return tuple(result)

    family_key = family.strip().lower().replace("-", "").replace(" ", "")
    if family_key in ("linkwitzriley", "lr", "bessel"):
        # The acoustic target has a canonical prototype topology. The digital
        # correction may use only the subset of canonical sections needed after
        # accounting for the driver's natural acoustic roll-off.
        from itertools import combinations
        q_values = (
            _bessel_section_qs(acoustic_order)
            if family_key == "bessel"
            else _linkwitz_riley_section_qs(acoustic_order)
        )
        candidates = []
        fc_lower = np.log(max(10.0, acoustic_frequency_hz / 4.0))
        fc_upper = np.log(min(sample_rate * 0.45, acoustic_frequency_hz * 4.0))

        for count in range(len(q_values) + 1):
            for selected_q in combinations(q_values, count):
                def build_lr(parameters: np.ndarray) -> tuple[Biquad, ...]:
                    fc = float(np.exp(parameters[0]))
                    return tuple(
                        design_biquad(digital_kind, sample_rate, fc, q)
                        for q in selected_q
                    )

                def residual_lr(parameters: np.ndarray) -> np.ndarray:
                    response = cascade_response(build_lr(parameters), fit_f, sample_rate)
                    predicted = fit_measured + 20.0 * np.log10(np.maximum(np.abs(response), 1e-12))
                    return (predicted - fit_target) * weights

                if selected_q:
                    result = least_squares(
                        residual_lr,
                        np.asarray([np.log(acoustic_frequency_hz)]),
                        bounds=(np.asarray([fc_lower]), np.asarray([fc_upper])),
                        method="trf", max_nfev=800,
                        ftol=1e-9, xtol=1e-9, gtol=1e-9,
                    )
                    candidate_filters = build_lr(result.x)
                    success = bool(result.success)
                    message = str(result.message)
                else:
                    candidate_filters = tuple()
                    residual = (fit_measured - fit_target) * weights
                    success = True
                    message = "Natural acoustic response already matches the target."
                residual = residual_lr(result.x) if selected_q else (fit_measured - fit_target) * weights
                rms = float(np.sqrt(np.mean(residual ** 2)))
                candidates.append((rms + 0.03 * count, rms, candidate_filters, success, message, selected_q))

        _score, _rms, filters, fit_success, fit_message, selected_q = min(
            candidates, key=lambda item: item[0]
        )
        fit_message = (
            f"{family} target; digital correction uses canonical Q "
            f"{tuple(round(q, 6) for q in selected_q)} with a shared Fc. {fit_message}"
        )
    else:
        # Butterworth sections use their established pole Q values; retain
        # the general fitting path for this separate filter family.
        candidates = []
        for section_count in range(max_sections + 1):
            if section_count == 0:
                filters = tuple()
                predicted = fit_measured.copy()
                weighted_rms = float(np.sqrt(np.mean(((predicted - fit_target) * weights) ** 2)))
                candidates.append((weighted_rms, filters, True, "No digital filter required."))
                continue

            initial = np.tile([np.log(acoustic_frequency_hz), np.log(1 / np.sqrt(2))], section_count)
            lower = np.tile([np.log(max(10.0, acoustic_frequency_hz / 4.0)), np.log(0.30)], section_count)
            upper = np.tile([np.log(min(sample_rate * 0.45, acoustic_frequency_hz * 4.0)), np.log(min(max_q, 15.0))], section_count)

            def residual(parameters: np.ndarray) -> np.ndarray:
                response = cascade_response(build(parameters, section_count), fit_f, sample_rate)
                predicted = fit_measured + 20.0 * np.log10(np.maximum(np.abs(response), 1e-12))
                return (predicted - fit_target) * weights

            result = least_squares(
                residual, initial, bounds=(lower, upper), method="trf",
                max_nfev=1600, ftol=1e-10, xtol=1e-10, gtol=1e-10,
            )
            filters = build(result.x, section_count)
            weighted_rms = float(np.sqrt(np.mean(residual(result.x) ** 2)))
            candidates.append((weighted_rms + 0.03 * section_count, filters, bool(result.success), str(result.message)))

        _, filters, fit_success, fit_message = min(candidates, key=lambda item: item[0])
    filters = tuple(quantize_a10d_biquad(section, sample_rate) for section in filters)
    full_response = cascade_response(filters, frequencies, sample_rate)
    filter_response_db = 20.0 * np.log10(np.maximum(np.abs(full_response), 1e-12))

    # Normalization is used only to fit the crossover shape. It must not be
    # baked into the predicted output: doing so changes the measured driver's
    # absolute passband level and makes the downstream AutoEQ target invalid.
    # Preserve the input level, applying only the actual digital filter gain.
    predicted_db = measured + filter_response_db
    normalized_predicted_db = normalized_measured + filter_response_db
    error = normalized_predicted_db[fit_mask] - target_db[fit_mask]
    rms = float(np.sqrt(np.mean(error ** 2)))
    return CrossoverSolution(
        alignment=alignment,
        acoustic_family=family,
        acoustic_order=acoustic_order,
        acoustic_frequency_hz=float(acoustic_frequency_hz),
        filters=filters,
        frequencies_hz=frequencies.copy(),
        target_db=target_db,
        predicted_db=predicted_db,
        error_rms_db=rms,
        success=fit_success,
        message=fit_message,
        highpass_order=acoustic_order if alignment == "highpass" else None,
        lowpass_order=acoustic_order if alignment == "lowpass" else None,
    )


def synthesize_acoustic_bandpass(
    frequencies_hz: np.ndarray,
    measured_response_db: np.ndarray,
    sample_rate: int,
    highpass_frequency_hz: float,
    highpass_order: int,
    lowpass_frequency_hz: float,
    lowpass_order: int,
    family: str = "Linkwitz-Riley",
    max_q: float = 15.0,
    fit_band_hz: tuple[float, float] | None = None,
    reference_band_hz: tuple[float, float] | None = None,
) -> CrossoverSolution:
    """Jointly fit HPF and LPF sections locally around both transition bands.

    Both sides are optimized in one objective. Sequentially fitting the LPF to
    an already high-passed response can make the LPF compensate for the HPF's
    slope, producing an incorrect combined transfer function.
    """
    frequencies = np.asarray(frequencies_hz, dtype=float).reshape(-1)
    measured = np.asarray(measured_response_db, dtype=float).reshape(-1)
    if frequencies.shape != measured.shape or frequencies.size < 48:
        raise ValueError("Нужно не менее 48 согласованных точек измеренной АЧХ.")
    if np.any(~np.isfinite(frequencies)) or np.any(np.diff(frequencies) <= 0) or frequencies[0] <= 0:
        raise ValueError("Частоты должны быть конечными, положительными и строго возрастающими.")
    if np.any(~np.isfinite(measured)):
        raise ValueError("Измеренная АЧХ содержит NaN или бесконечные значения.")
    if not 0 < highpass_frequency_hz < lowpass_frequency_hz < sample_rate / 2:
        raise ValueError("Для полосового раздела частота HPF должна быть ниже LPF и обе — ниже Nyquist.")
    if highpass_order not in (2, 4, 6, 8) or lowpass_order not in (2, 4, 6, 8):
        raise ValueError("Поддерживаются порядки 12, 24, 36 и 48 дБ/окт.")
    if not 0.30 < max_q <= 15:
        raise ValueError("max_q должен быть больше 0.30 и не выше 15.")

    high_target = acoustic_crossover_target(
        frequencies, highpass_frequency_hz, highpass_order, "highpass", family
    )
    low_target = acoustic_crossover_target(
        frequencies, lowpass_frequency_hz, lowpass_order, "lowpass", family
    )
    target_db = 20.0 * np.log10(np.maximum(high_target * low_target, 1e-9))

    passband = (
        (frequencies >= highpass_frequency_hz * 1.5)
        & (frequencies <= lowpass_frequency_hz * 0.70)
    )
    if np.count_nonzero(passband) < 5:
        raise ValueError(
            "Недостаточно общей полосы пропускания между HPF и LPF для надёжной нормировки. "
            "Увеличьте расстояние между частотами раздела."
        )
    reference = passband.copy()
    if reference_band_hz is not None:
        ref_low, ref_high = map(float, reference_band_hz)
        reference = (frequencies >= ref_low) & (frequencies <= ref_high)
    if np.count_nonzero(reference) < 5:
        raise ValueError("В измерении недостаточно точек в фиксированной опорной полосе для нормировки.")
    # Use exactly the same reference anchor as the measured/target curves.
    target_db = target_db - float(np.median(target_db[reference]))
    normalized_measured = measured - float(np.median(measured[reference]))

    fit_low, fit_high = fit_band_hz or (float(frequencies[0]), float(frequencies[-1]))
    # Each edge receives exactly one octave of fitting data on its slope side.
    # The broad EQ range is only a hard availability boundary, not the fit window.
    hp_low = max(10.0, highpass_frequency_hz / 2.0, float(fit_low))
    hp_high = min(sample_rate * 0.45, highpass_frequency_hz, float(fit_high))
    lp_low = max(10.0, lowpass_frequency_hz, float(fit_low))
    lp_high = min(sample_rate * 0.45, lowpass_frequency_hz * 2.0, float(fit_high))
    fit_mask = ((frequencies >= hp_low) & (frequencies <= hp_high)) | ((frequencies >= lp_low) & (frequencies <= lp_high))
    fit_f = frequencies[fit_mask]
    fit_measured = normalized_measured[fit_mask]
    fit_target = target_db[fit_mask]
    if fit_f.size < 32:
        raise ValueError("Недостаточно точек вокруг полосы раздела.")

    log_f = np.log(fit_f)
    spacing = np.gradient(log_f)
    weights = np.sqrt(spacing / np.mean(spacing))
    max_hp_sections = _target_section_count(highpass_order)
    max_lp_sections = _target_section_count(lowpass_order)

    def build(parameters: np.ndarray, hp_count: int, lp_count: int) -> tuple[Biquad, ...]:
        result = []
        for index in range(hp_count):
            fc = float(np.exp(parameters[index * 2]))
            q = float(np.exp(parameters[index * 2 + 1]))
            result.append(design_biquad("highpass", sample_rate, fc, q))
        offset = hp_count * 2
        for index in range(lp_count):
            fc = float(np.exp(parameters[offset + index * 2]))
            q = float(np.exp(parameters[offset + index * 2 + 1]))
            result.append(design_biquad("lowpass", sample_rate, fc, q))
        return tuple(result)

    family_key = family.strip().lower().replace("-", "").replace(" ", "")
    if family_key in ("linkwitzriley", "lr", "bessel"):
        # Keep each requested edge as one logical filter with canonical
        # prototype section Q values and a shared cutoff per edge.
        q_builder = _bessel_section_qs if family_key == "bessel" else _linkwitz_riley_section_qs
        hp_q_values = q_builder(highpass_order)
        lp_q_values = q_builder(lowpass_order)
        hp_count = len(hp_q_values)
        lp_count = len(lp_q_values)

        def build_lr(parameters: np.ndarray) -> tuple[Biquad, ...]:
            hp_fc, lp_fc = np.exp(parameters)
            return tuple(
                [design_biquad("highpass", sample_rate, float(hp_fc), q)
                 for q in hp_q_values]
                + [design_biquad("lowpass", sample_rate, float(lp_fc), q)
                   for q in lp_q_values]
            )

        def residual_lr(parameters: np.ndarray) -> np.ndarray:
            response = cascade_response(build_lr(parameters), fit_f, sample_rate)
            response_db = 20.0 * np.log10(np.maximum(np.abs(response), 1e-12))
            return (fit_measured + response_db - fit_target) * weights

        result = least_squares(
            residual_lr,
            np.log([highpass_frequency_hz, lowpass_frequency_hz]),
            bounds=(
                np.log([max(10.0, highpass_frequency_hz / 4.0),
                        max(10.0, lowpass_frequency_hz / 4.0)]),
                np.log([min(sample_rate * 0.45, highpass_frequency_hz * 4.0),
                        min(sample_rate * 0.45, lowpass_frequency_hz * 4.0)]),
            ),
            method="trf", max_nfev=1800, ftol=1e-10, xtol=1e-10, gtol=1e-10,
        )
        filters = build_lr(result.x)
        fit_success = bool(result.success)
        fit_message = (
            f"{family} canonical sections: HPF Q={tuple(round(q, 6) for q in hp_q_values)}, "
            f"LPF Q={tuple(round(q, 6) for q in lp_q_values)}; each edge has one shared Fc. "
            f"{result.message}"
        )
    else:
        candidates = []
        for hp_count in range(max_hp_sections + 1):
            for lp_count in range(max_lp_sections + 1):
                total = hp_count + lp_count
                if total == 0:
                    filters = tuple()
                    response_db = np.zeros_like(fit_f)
                    residual_values = (fit_measured + response_db - fit_target) * weights
                    score = float(np.sqrt(np.mean(residual_values ** 2)))
                    candidates.append((score, filters, True, "No digital filters required."))
                    continue

                initial = []
                lower = []
                upper = []
                for _ in range(hp_count):
                    initial.extend([np.log(highpass_frequency_hz), np.log(1 / np.sqrt(2))])
                    lower.extend([np.log(max(10.0, highpass_frequency_hz / 4.0)), np.log(0.30)])
                    upper.extend([np.log(min(sample_rate * 0.45, highpass_frequency_hz * 4.0)), np.log(max_q)])
                for _ in range(lp_count):
                    initial.extend([np.log(lowpass_frequency_hz), np.log(1 / np.sqrt(2))])
                    lower.extend([np.log(max(10.0, lowpass_frequency_hz / 4.0)), np.log(0.30)])
                    upper.extend([np.log(min(sample_rate * 0.45, lowpass_frequency_hz * 4.0)), np.log(max_q)])

                def residual(parameters: np.ndarray) -> np.ndarray:
                    response = cascade_response(build(parameters, hp_count, lp_count), fit_f, sample_rate)
                    response_db = 20.0 * np.log10(np.maximum(np.abs(response), 1e-12))
                    return (fit_measured + response_db - fit_target) * weights

                result = least_squares(
                    residual, np.asarray(initial), bounds=(np.asarray(lower), np.asarray(upper)),
                    method="trf", max_nfev=2400, ftol=1e-10, xtol=1e-10, gtol=1e-10,
                )
                filters = build(result.x, hp_count, lp_count)
                rms = float(np.sqrt(np.mean(residual(result.x) ** 2)))
                candidates.append((rms + 0.03 * total, filters, bool(result.success), str(result.message)))

        _, filters, fit_success, fit_message = min(candidates, key=lambda item: item[0])
    filters = tuple(quantize_a10d_biquad(section, sample_rate) for section in filters)
    full_response = cascade_response(filters, frequencies, sample_rate)
    filter_response_db = 20.0 * np.log10(np.maximum(np.abs(full_response), 1e-12))
    predicted_db = measured + filter_response_db
    normalized_predicted_db = normalized_measured + filter_response_db
    error = normalized_predicted_db[fit_mask] - target_db[fit_mask]
    rms = float(np.sqrt(np.mean(error ** 2)))
    return CrossoverSolution(
        alignment="bandpass",
        acoustic_family=family,
        acoustic_order=max(highpass_order, lowpass_order),
        acoustic_frequency_hz=float(np.sqrt(highpass_frequency_hz * lowpass_frequency_hz)),
        filters=filters,
        frequencies_hz=frequencies.copy(),
        target_db=target_db,
        predicted_db=predicted_db,
        error_rms_db=rms,
        success=fit_success,
        message=fit_message,
        highpass_order=highpass_order,
        lowpass_order=lowpass_order,
    )


def auto_select_acoustic_crossover(
    frequencies_hz: np.ndarray,
    measured_response_db: np.ndarray,
    sample_rate: int,
    *,
    hpf_enabled: bool,
    hpf_frequency_hint_hz: float = 400.0,
    lpf_enabled: bool = False,
    lpf_frequency_hint_hz: float = 18000.0,
    fit_band_hz: tuple[float, float] | None = None,
    reference_band_hz: tuple[float, float] | None = None,
) -> CrossoverSolution:
    """Search supported crossover families, slopes and cutoff frequencies.

    The supplied frequencies are search anchors, not locked filter values.
    Each candidate's cutoff is optimized by the synthesis routine using only
    the one-octave transition window. Candidate complexity is penalized
    slightly so an unnecessarily steep/multi-section solution does not win
    on a negligible RMS improvement. Only supported, realizable families are
    considered; phase and multi-way summation are outside this magnitude-only
    routine.
    """
    if not hpf_enabled and not lpf_enabled:
        raise ValueError("Автоматический подбор невозможен: HPF и LPF выключены.")
    families = ("Linkwitz-Riley", "Butterworth", "Bessel")
    orders = (2, 4, 6, 8)
    candidates: list[tuple[float, CrossoverSolution, int, int, float, float]] = []
    failures: list[str] = []

    def add_candidate(family: str, hp_order: int, lp_order: int):
        try:
            if hpf_enabled and lpf_enabled:
                solution = synthesize_acoustic_bandpass(
                    frequencies_hz, measured_response_db, sample_rate,
                    float(hpf_frequency_hint_hz), hp_order,
                    float(lpf_frequency_hint_hz), lp_order,
                    family=family, fit_band_hz=fit_band_hz,
                    reference_band_hz=reference_band_hz,
                )
            else:
                alignment = "highpass" if hpf_enabled else "lowpass"
                order = hp_order if hpf_enabled else lp_order
                hint = hpf_frequency_hint_hz if hpf_enabled else lpf_frequency_hint_hz
                solution = synthesize_acoustic_crossover(
                    frequencies_hz, measured_response_db, sample_rate,
                    float(hint), order, alignment, family=family,
                    fit_band_hz=fit_band_hz,
                    reference_band_hz=reference_band_hz,
                )
            if not solution.success or not np.isfinite(solution.error_rms_db):
                failures.append(f"{family}/{hp_order}/{lp_order}: расчёт не сошёлся")
                return
            hp_sections = sum(section.kind == "highpass" for section in solution.filters)
            lp_sections = sum(section.kind == "lowpass" for section in solution.filters)
            section_count = hp_sections + lp_sections
            # A modest regularizer prefers the simpler solution when fit quality
            # is effectively identical; it cannot outweigh a meaningful RMS gain.
            score = float(solution.error_rms_db + 0.035 * section_count)
            hp_fc = float(np.mean([s.frequency_hz for s in solution.filters if s.kind == "highpass"])) if hp_sections else 0.0
            lp_fc = float(np.mean([s.frequency_hz for s in solution.filters if s.kind == "lowpass"])) if lp_sections else 0.0
            candidates.append((score, solution, hp_order, lp_order, hp_fc, lp_fc))
        except (ValueError, RuntimeError, FloatingPointError) as exc:
            failures.append(f"{family}/{hp_order}/{lp_order}: {exc}")

    for family in families:
        hp_orders = orders if hpf_enabled else (0,)
        lp_orders = orders if lpf_enabled else (0,)
        for hp_order in hp_orders:
            for lp_order in lp_orders:
                # The current RBJ implementation represents all even-order
                # sections. LR is retained for conventional 12/24/36/48 dB
                # targets; the final response validation below rejects poor fits.
                add_candidate(family, hp_order or 2, lp_order or 2)

    if not candidates:
        detail = "; ".join(failures[:4])
        raise RuntimeError("Не найден реализуемый вариант кроссовера. " + detail)

    candidates.sort(key=lambda item: item[0])
    _score, best, hp_order, lp_order, hp_fc, lp_fc = candidates[0]
    # Do not silently bless a poor approximation. A high RMS error means the
    # measured driver cannot be brought to the requested target by this design.
    if best.error_rms_db > 3.0:
        return CrossoverSolution(
            alignment=best.alignment,
            acoustic_family=best.acoustic_family,
            acoustic_order=best.acoustic_order,
            acoustic_frequency_hz=best.acoustic_frequency_hz,
            filters=best.filters,
            frequencies_hz=best.frequencies_hz,
            target_db=best.target_db,
            predicted_db=best.predicted_db,
            error_rms_db=best.error_rms_db,
            success=False,
            message=(
                f"Лучший вариант {best.acoustic_family}, HPF {hp_order or '—'} / "
                f"LPF {lp_order or '—'} имеет ошибку {best.error_rms_db:.2f} dB "
                "на локальной октаве. Это выше допустимого порога 3 dB; "
                "автоматически принимать фильтр нельзя."
            ),
            highpass_order=best.highpass_order,
            lowpass_order=best.lowpass_order,
        )
    family_summary = best.acoustic_family
    if hpf_enabled and lpf_enabled:
        summary = (
            f"Автоподбор: {family_summary}; HPF {hp_order * 6} dB/oct @ {hp_fc:.0f} Hz; "
            f"LPF {lp_order * 6} dB/oct @ {lp_fc:.0f} Hz."
        )
    elif hpf_enabled:
        summary = f"Автоподбор: {family_summary}; HPF {hp_order * 6} dB/oct @ {hp_fc:.0f} Hz."
    else:
        summary = f"Автоподбор: {family_summary}; LPF {lp_order * 6} dB/oct @ {lp_fc:.0f} Hz."
    return CrossoverSolution(
        alignment=best.alignment,
        acoustic_family=best.acoustic_family,
        acoustic_order=best.acoustic_order,
        acoustic_frequency_hz=best.acoustic_frequency_hz,
        filters=best.filters,
        frequencies_hz=best.frequencies_hz,
        target_db=best.target_db,
        predicted_db=best.predicted_db,
        error_rms_db=best.error_rms_db,
        success=True,
        message=summary + f" Локальная ошибка RMS: {best.error_rms_db:.2f} dB.",
        highpass_order=best.highpass_order,
        lowpass_order=best.lowpass_order,
    )
