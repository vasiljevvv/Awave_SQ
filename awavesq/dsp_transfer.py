"""AEC-independent export model for the stock Awave DSP PC Tool.

This transfer path uses explicit, channel-organized settings and does not rely
on decoding or rebuilding the proprietary UserPreset.aec container.
"""
from __future__ import annotations

import csv
import html
import json
import math
from pathlib import Path
from typing import Any, Mapping


def _finite(value: Any, label: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{label}: значение должно быть конечным числом.")
    return number


def _filter_rows(filters: list[dict[str, Any]], total_bands: int = 31) -> list[dict[str, float]]:
    if not 1 <= int(total_bands) <= 31:
        raise ValueError("Количество полос DSP должно быть от 1 до 31.")
    rows = []
    for index, item in enumerate(filters[:total_bands], start=1):
        frequency = _finite(item.get("frequency_hz", 0), f"PEQ {index}, Frequency")
        gain = _finite(item.get("gain_db", 0), f"PEQ {index}, Gain")
        q_value = _finite(item.get("q", 0), f"PEQ {index}, Q")
        if frequency <= 0 or q_value <= 0:
            raise ValueError(f"PEQ {index}: частота и Q должны быть больше нуля.")
        if gain > 6.0 + 1e-6 or gain < -15.0 - 1e-6:
            raise ValueError(f"PEQ {index}: Gain выходит за ограничения Awave A10D (−15…+6 dB).")
        rows.append({
            "band": float(index), "frequency_hz": frequency,
            "gain_db": gain, "q": q_value,
        })
    while len(rows) < int(total_bands):
        index = len(rows) + 1
        rows.append({
            "band": float(index), "frequency_hz": 0.0,
            "gain_db": 0.0, "q": 0.0,
        })
    return rows


def build_dsp_transfer_package(
    speaker_states: Mapping[str, Any],
    *,
    dsp_model: str = "Awave A10D",
) -> dict[str, Any]:
    """Build a portable parameter package from independent per-speaker states."""
    channels = []
    for speaker_id, state in sorted(speaker_states.items()):
        get = (lambda key, default=None: getattr(state, key, default)) if not isinstance(state, dict) else state.get
        digital_crossover = get("digital_crossover", None) or {}
        acoustic_crossover = get("acoustic_crossover", None) or {}
        filters = list(get("peq", []) or [])
        transfer_status = dict(get("transfer_status", {}) or {})
        channel = {
            "speaker_id": str(speaker_id),
            "speaker_name": str(get("display_name", speaker_id)),
            "driver_type": str(get("driver_type", "custom")),
            "model": str(get("model", "")),
            "dsp_input_channel": str(get("dsp_input_channel", "")),
            "dsp_output_channel": str(get("dsp_output_channel", "")),
            "routing": {
                "input": str(get("dsp_input_channel", "")),
                "output": str(get("dsp_output_channel", "")),
            },
            "gain_db": _finite(get("level_trim_db", 0.0), "Channel Gain"),
            "preamp_db": _finite(get("preamp_db", 0.0), "PEQ preamp"),
            "delay_ms": _finite(get("geometric_delay_ms", 0.0), "Geometric delay"),
            "rear_fill_delay_ms": _finite(get("rear_fill_delay_ms", 0.0), "Rear-fill delay"),
            "polarity_inverted": bool(get("polarity_inverted", False)),
            "acoustic_crossover": acoustic_crossover,
            "digital_crossover": digital_crossover,
            "peq": _filter_rows(filters, 31),
            "measured_spl_db": get("measured_spl_db", None),
            "target_spl_db": get("level_alignment_target_spl_db", None),
            "target_level_db": get("target_level_db", None),
            "transfer_status": transfer_status,
        }
        channels.append(channel)
    return {
        "format": "AwaveSQ-DSP-Transfer",
        "format_version": 1,
        "dsp_model": str(dsp_model),
        "aec_independent": True,
        "channel_count": len(channels),
        "channels": channels,
    }


def format_peq_tsv(filters: list[dict[str, Any]], total_bands: int = 31) -> str:
    """Format the 31-band PEQ grid for a whole-table clipboard paste."""
    rows = _filter_rows(list(filters), total_bands)
    lines = ["Frequency\tGain\tQ"]
    for row in rows:
        lines.append(
            f"{row['frequency_hz']:.0f}\t{row['gain_db']:.1f}\t{row['q']:.2f}"
        )
    return "\n".join(lines)


def format_package_tsv(package: dict[str, Any]) -> str:
    lines = [
        "Speaker ID\tSpeaker\tDSP input\tDSP output\tSection\tParameter\tValue\tUnits\tStatus"
    ]
    for channel in package.get("channels", []):
        status = channel.get("transfer_status", {})
        base = (
            channel["speaker_id"], channel["speaker_name"],
            channel["dsp_input_channel"], channel["dsp_output_channel"],
        )
        scalar_rows = (
            ("Channel", "Gain", channel["gain_db"], "dB", status.get("gain", "calculated")),
            ("PEQ", "Preamp", channel["preamp_db"], "dB", status.get("peq", "calculated")),
            ("Alignment", "Delay", channel["delay_ms"], "ms", status.get("delay", "not_confirmed")),
            ("Alignment", "Rear fill delay", channel["rear_fill_delay_ms"], "ms", status.get("delay", "not_confirmed")),
            ("Alignment", "Polarity inverted", str(channel["polarity_inverted"]), "", status.get("polarity", "not_confirmed")),
        )
        for section, parameter, value, units, state in scalar_rows:
            lines.append("\t".join(map(str, (*base, section, parameter, value, units, state))))
        crossover = channel.get("digital_crossover") or {}
        for item in crossover.get("filters", []):
            lines.append("\t".join(map(str, (
                *base, "Crossover", item.get("kind", "filter"),
                f"{item.get('frequency_hz', 0):.2f} Hz / Q {item.get('q', 0):.3f}",
                "", status.get("crossover", "calculated"),
            ))))
        for item in channel.get("peq", []):
            lines.append("\t".join(map(str, (
                *base, "PEQ", f"Band {int(item['band'])}",
                f"{item['frequency_hz']:.0f} / {item['gain_db']:.1f} / {item['q']:.2f}",
                "Hz / dB / Q", status.get("peq", "calculated"),
            ))))
    return "\n".join(lines)


def export_dsp_transfer_package(package: dict[str, Any], directory: str | Path) -> dict[str, Path]:
    """Write JSON, CSV, TSV and an HTML transfer sheet into a project folder."""
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    json_path = folder / "awave_dsp_transfer.json"
    csv_path = folder / "awave_dsp_transfer.csv"
    tsv_path = folder / "awave_dsp_transfer.tsv"
    html_path = folder / "awave_dsp_transfer.html"

    json_path.write_text(
        json.dumps(package, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    columns = [
        "speaker_id", "speaker_name", "dsp_input_channel", "dsp_output_channel",
        "gain_db", "preamp_db", "delay_ms", "rear_fill_delay_ms",
        "polarity_inverted", "measured_spl_db", "target_spl_db",
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for channel in package.get("channels", []):
            writer.writerow({key: channel.get(key, "") for key in columns})
    tsv_path.write_text(format_package_tsv(package), encoding="utf-8-sig")

    rows = []
    for channel in package.get("channels", []):
        rows.append(
            "<h2>" + html.escape(channel["speaker_name"]) + "</h2>"
            + "<table><tr><th>Параметр</th><th>Значение</th></tr>"
            + "".join(
                "<tr><td>" + html.escape(str(label)) + "</td><td>" +
                html.escape(str(value)) + "</td></tr>"
                for label, value in (
                    ("DSP input", channel["dsp_input_channel"]),
                    ("DSP output", channel["dsp_output_channel"]),
                    ("Channel Gain, dB", channel["gain_db"]),
                    ("PEQ preamp, dB", channel["preamp_db"]),
                    ("Delay, ms", channel["delay_ms"]),
                    ("Rear-fill delay, ms", channel["rear_fill_delay_ms"]),
                    ("Polarity inverted", channel["polarity_inverted"]),
                )
            )
            + "</table><h3>PEQ — 31 bands</h3><table><tr><th>Band</th><th>Frequency, Hz</th><th>Gain, dB</th><th>Q</th></tr>"
            + "".join(
                f"<tr><td>{int(item['band'])}</td><td>{item['frequency_hz']:.0f}</td>"
                f"<td>{item['gain_db']:.1f}</td><td>{item['q']:.2f}</td></tr>"
                for item in channel["peq"]
            )
            + "</table>"
        )
    html_path.write_text(
        "<!doctype html><html lang='ru'><meta charset='utf-8'><title>AwaveSQ DSP transfer</title>"
        "<style>body{font:14px Segoe UI,Arial;background:#111820;color:#dce6ef;margin:28px}"
        "table{border-collapse:collapse;margin:8px 0 24px}td,th{border:1px solid #526273;padding:5px 9px}"
        "th{background:#243342}</style><h1>AwaveSQ — параметры переноса в Awave DSP</h1>"
        "<p>Независимый экспорт; не требует декодирования UserPreset.aec.</p>"
        + "".join(rows) + "</html>",
        encoding="utf-8",
    )
    return {"json": json_path, "csv": csv_path, "tsv": tsv_path, "html": html_path}
