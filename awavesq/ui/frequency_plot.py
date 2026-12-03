"""Frequency-response plot interaction and styling for the Qt UI."""

import numpy as np
from matplotlib.ticker import FuncFormatter, LogLocator, MultipleLocator


def configure_frequency_plot(canvas, axes, readout):
    """Apply the Awave-style plot and an interactive frequency/level cursor."""
    old_cid = getattr(canvas, "_frequency_cursor_cid", None)
    if old_cid is not None:
        canvas.mpl_disconnect(old_cid)

    axes.set_facecolor("#111a23")
    axes.figure.set_facecolor("#111a23")
    axes.set_xscale("log")
    axes.set_xlim(20.0, 20000.0)
    axes.xaxis.set_major_locator(LogLocator(base=10.0, subs=(1.0, 2.0, 5.0)))
    axes.xaxis.set_major_formatter(FuncFormatter(
        lambda value, _position: (
            f"{value / 1000:g}k" if value >= 1000
            else f"{value:g}" if value >= 20 else ""
        )
    ))
    axes.xaxis.set_minor_locator(LogLocator(base=10.0, subs=tuple(range(3, 10))))
    axes.yaxis.set_major_locator(MultipleLocator(5.0))
    axes.tick_params(axis="both", colors="#a9bdcc", labelsize=9)
    for spine in axes.spines.values():
        spine.set_color("#344858")
        spine.set_linewidth(0.8)
    axes.grid(True, which="major", color="#344858", linewidth=0.75, alpha=0.9)
    axes.grid(True, which="minor", color="#253541", linewidth=0.45, alpha=0.9)
    axes.set_axisbelow(True)
    axes.xaxis.label.set_color("#a9bdcc")
    axes.yaxis.label.set_color("#a9bdcc")
    axes.title.set_color("#e0eaf2")

    vertical = axes.axvline(20, color="#8aa0b2", linewidth=0.8, linestyle="--", alpha=0.9, visible=False)
    horizontal = axes.axhline(0, color="#68798b", linewidth=0.8, linestyle="--", alpha=0.9, visible=False)
    marker, = axes.plot([], [], marker="o", markersize=5, markerfacecolor="#111a23",
                        markeredgecolor="#18a4d6", markeredgewidth=1.5, linestyle="None",
                        zorder=20, visible=False)

    def on_move(event):
        if event.inaxes is not axes or event.xdata is None or event.ydata is None:
            vertical.set_visible(False)
            horizontal.set_visible(False)
            marker.set_visible(False)
            readout.setText("Курсор: наведите на график")
            canvas.draw_idle()
            return
        frequency = float(event.xdata)
        level = float(event.ydata)
        if frequency <= 0 or not np.isfinite(frequency) or not np.isfinite(level):
            return
        vertical.set_xdata([frequency, frequency])
        horizontal.set_ydata([level, level])
        vertical.set_visible(True)
        horizontal.set_visible(True)

        trace_values = []
        nearest = None
        nearest_distance = float("inf")
        for line in axes.lines:
            if line in (vertical, horizontal, marker) or not line.get_visible():
                continue
            label = line.get_label()
            if not label or label.startswith("_"):
                continue
            x = np.asarray(line.get_xdata(), dtype=float)
            y = np.asarray(line.get_ydata(), dtype=float)
            valid = np.isfinite(x) & np.isfinite(y) & (x > 0)
            x, y = x[valid], y[valid]
            if x.size < 2 or frequency < np.min(x) or frequency > np.max(x):
                continue
            order = np.argsort(x)
            x, y = x[order], y[order]
            value = float(np.interp(np.log10(frequency), np.log10(x), y))
            trace_values.append(f"{label}: {value:+.2f} dB")
            idx = int(np.argmin(np.abs(np.log10(x) - np.log10(frequency))))
            distance = abs(float(y[idx]) - level)
            if distance < nearest_distance:
                nearest_distance = distance
                nearest = (frequency, value)

        if nearest is not None:
            marker.set_data([nearest[0]], [nearest[1]])
            marker.set_visible(True)
        else:
            marker.set_visible(False)

        freq_text = f"{frequency:.1f} Hz" if frequency < 1000 else f"{frequency / 1000:.3f} kHz"
        details = " | ".join(trace_values[:4])
        readout.setText(
            f"Курсор: {freq_text}    Уровень: {level:+.2f} dB"
            + (f"    │    {details}" if details else "")
        )
        canvas.draw_idle()

    canvas._frequency_cursor_cid = canvas.mpl_connect("motion_notify_event", on_move)

    old_scroll_cid = getattr(canvas, "_frequency_scroll_cid", None)
    if old_scroll_cid is not None:
        canvas.mpl_disconnect(old_scroll_cid)

    def on_scroll(event):
        if event.inaxes is not axes or event.xdata is None or event.ydata is None:
            return
        factor = 0.8 if event.button == "up" else 1.25
        x0, x1 = axes.get_xlim()
        y0, y1 = axes.get_ylim()
        x_center = max(float(event.xdata), 1e-9)
        log_x0, log_x1 = np.log10(max(x0, 1e-9)), np.log10(max(x1, 1e-9))
        log_center = np.log10(x_center)
        axes.set_xlim(
            10 ** (log_center - (log_center - log_x0) * factor),
            10 ** (log_center + (log_x1 - log_center) * factor),
        )
        y_center = float(event.ydata)
        axes.set_ylim(
            y_center - (y_center - y0) * factor,
            y_center + (y1 - y_center) * factor,
        )
        canvas.draw_idle()

    canvas._frequency_scroll_cid = canvas.mpl_connect("scroll_event", on_scroll)
    readout.setText("Курсор: наведите на график")

