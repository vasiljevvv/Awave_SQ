"""Windows UI automation for transferring AwaveSQ PEQ settings into Awave DSP PC Tool.

The mouse offsets follow the community Awave profile in REW-EQ-CopyPaste-Assistant.
They are configurable because the A10D UI layout has not yet been verified.
"""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

from PySide6.QtCore import QThread, Signal


class DspPasteWorker(QThread):
    progress = Signal(int, int, str)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        filters,
        *,
        total_bands=31,
        test_only_first=False,
        process_title="Awave",
        freq_to_gain_y=18,
        gain_to_q_y=117,
        q_to_next_x=37,
        start_delay_seconds=7,
        field_delay_ms=120,
        parent=None,
    ):
        super().__init__(parent)
        self.filters = list(filters)
        self.total_bands = int(total_bands)
        self.test_only_first = bool(test_only_first)
        self.process_title = str(process_title or "Awave")
        self.freq_to_gain_y = int(freq_to_gain_y)
        self.gain_to_q_y = int(gain_to_q_y)
        self.q_to_next_x = int(q_to_next_x)
        self.start_delay_seconds = max(0, int(start_delay_seconds))
        self.field_delay_ms = max(30, int(field_delay_ms))
        self._cancel_requested = False

    def cancel(self):
        self._cancel_requested = True

    @staticmethod
    def _windows_api():
        if __import__("os").name != "nt":
            raise RuntimeError("Автоматический перенос доступен только в Windows.")
        return ctypes.windll.user32

    def _find_target_window(self, user32):
        matches = []
        enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def callback(hwnd, _):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            title = buffer.value
            if self.process_title.casefold() in title.casefold():
                matches.append((hwnd, title))
            return True

        user32.EnumWindows(enum_proc(callback), 0)
        if not matches:
            raise RuntimeError(
                f"Не найдено видимое окно Awave с заголовком, содержащим «{self.process_title}». "
                "Запустите штатное ПО DSP и откройте окно PEQ."
            )
        if len(matches) > 1:
            foreground = user32.GetForegroundWindow()
            active = [item for item in matches if item[0] == foreground]
            if active:
                return active[0]
            raise RuntimeError(
                "Найдено несколько окон Awave. Оставьте открытым одно окно редактора DSP "
                "или уточните текст заголовка окна в настройках переноса."
            )
        return matches[0]

    @staticmethod
    def _cursor_position(user32):
        class POINT(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]
        point = POINT()
        if not user32.GetCursorPos(ctypes.byref(point)):
            raise RuntimeError("Не удалось определить положение курсора мыши.")
        return int(point.x), int(point.y)

    @staticmethod
    def _move(user32, x, y):
        if not user32.SetCursorPos(int(x), int(y)):
            raise RuntimeError("Windows не разрешила переместить курсор.")

    @staticmethod
    def _click(user32):
        MOUSEEVENTF_LEFTDOWN = 0x0002
        MOUSEEVENTF_LEFTUP = 0x0004
        user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)

    @staticmethod
    def _ctrl_a(user32):
        KEYEVENTF_KEYUP = 0x0002
        VK_CONTROL = 0x11
        VK_A = 0x41
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        user32.keybd_event(VK_A, 0, 0, 0)
        user32.keybd_event(VK_A, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)

    @staticmethod
    def _set_clipboard_text(value):
        """Set CF_UNICODETEXT through Win32 so worker-thread paste is deterministic."""
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
        kernel32.GlobalUnlock.restype = wintypes.BOOL
        kernel32.GlobalFree.argtypes = (wintypes.HGLOBAL,)
        kernel32.GlobalFree.restype = wintypes.HGLOBAL
        user32.OpenClipboard.argtypes = (wintypes.HWND,)
        user32.OpenClipboard.restype = wintypes.BOOL
        user32.EmptyClipboard.restype = wintypes.BOOL
        user32.SetClipboardData.argtypes = (wintypes.UINT, wintypes.HANDLE)
        user32.SetClipboardData.restype = wintypes.HANDLE
        user32.CloseClipboard.restype = wintypes.BOOL

        text = ctypes.create_unicode_buffer(str(value))
        handle = kernel32.GlobalAlloc(0x0002, ctypes.sizeof(text))  # GMEM_MOVEABLE
        if not handle:
            raise RuntimeError("Не удалось выделить память для буфера обмена.")
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            kernel32.GlobalFree(handle)
            raise RuntimeError("Не удалось заблокировать память буфера обмена.")
        ctypes.memmove(pointer, ctypes.addressof(text), ctypes.sizeof(text))
        kernel32.GlobalUnlock(handle)

        opened = False
        for _attempt in range(10):
            if user32.OpenClipboard(None):
                opened = True
                break
            time.sleep(0.05)
        if not opened:
            kernel32.GlobalFree(handle)
            raise RuntimeError("Не удалось открыть буфер обмена Windows.")
        try:
            if not user32.EmptyClipboard():
                raise RuntimeError("Не удалось очистить буфер обмена Windows.")
            if not user32.SetClipboardData(13, handle):  # CF_UNICODETEXT
                raise RuntimeError("Не удалось записать текст в буфер обмена Windows.")
            handle = None  # Ownership transfers to the clipboard.
        finally:
            user32.CloseClipboard()
            if handle:
                kernel32.GlobalFree(handle)

    @staticmethod
    def _paste_text(user32, value):
        DspPasteWorker._set_clipboard_text(value)
        KEYEVENTF_KEYUP = 0x0002
        VK_CONTROL = 0x11
        VK_V = 0x56
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        user32.keybd_event(VK_V, 0, 0, 0)
        user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)

    def _set_field(self, user32, x, y, value):
        self._move(user32, x, y)
        self._click(user32)
        time.sleep(self.field_delay_ms / 1000.0)
        self._ctrl_a(user32)
        self._paste_text(user32, value)
        time.sleep(self.field_delay_ms / 1000.0)

    def run(self):
        try:
            if not self.filters:
                raise ValueError("Нет рассчитанных PEQ-фильтров для переноса.")
            if len(self.filters) > self.total_bands:
                raise ValueError(
                    f"Получено {len(self.filters)} фильтров, а профиль DSP рассчитан "
                    f"на {self.total_bands} полос."
                )

            normalized = []
            for index, item in enumerate(self.filters, start=1):
                frequency = float(item.frequency_hz)
                gain = float(item.gain_db)
                q_value = float(item.q)
                if not all(map(__import__("math").isfinite, (frequency, gain, q_value))):
                    raise ValueError(f"Фильтр {index}: обнаружено нечисловое значение.")
                if frequency <= 0 or q_value <= 0:
                    raise ValueError(f"Фильтр {index}: частота и Q должны быть больше нуля.")
                normalized.append((frequency, gain, q_value))

            normalized.sort(key=lambda row: row[0])
            if self.test_only_first:
                normalized = normalized[:1]
                band_count = 1
            else:
                band_count = self.total_bands

            user32 = self._windows_api()
            hwnd, title = self._find_target_window(user32)
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)

            for remaining in range(self.start_delay_seconds, 0, -1):
                if self._cancel_requested:
                    raise InterruptedError("Перенос отменён пользователем.")
                self.progress.emit(0, band_count, f"Наведите курсор на поле Frequency первой полосы. Старт через {remaining} с")
                time.sleep(1)

            x, y = self._cursor_position(user32)
            try:
                dpi = user32.GetDpiForWindow(hwnd)
                scale = float(dpi) / 96.0 if dpi else 1.0
            except Exception:
                scale = 1.0
            dy_gain = round(self.freq_to_gain_y * scale)
            dy_q = round(self.gain_to_q_y * scale)
            dx_next = round(self.q_to_next_x * scale)

            active_count = len(normalized)
            for band_index in range(band_count):
                if self._cancel_requested:
                    raise InterruptedError("Перенос остановлен пользователем.")
                if user32.GetAsyncKeyState(0x1B) & 0x8000:  # ESC
                    raise InterruptedError("Перенос остановлен клавишей Esc.")

                if band_index < active_count:
                    frequency, gain, q_value = normalized[band_index]
                    self._set_field(user32, x, y, f"{frequency:.0f}")
                    self._set_field(user32, x, y + dy_gain, f"{gain:.1f}")
                    self._set_field(user32, x, y + dy_gain + dy_q, f"{q_value:.2f}")
                    x += dx_next
                    self._move(user32, x, y)
                else:
                    # Neutralize unused PEQ bands without overwriting their F/Q values.
                    self._set_field(user32, x, y + dy_gain, "0.0")
                    self._move(user32, x, y)
                    x += dx_next

                self.progress.emit(
                    band_index + 1, band_count,
                    f"Полоса {band_index + 1}/{band_count}: "
                    + ("PEQ записан" if band_index < active_count else "Gain установлен в 0 dB")
                )

            if self.test_only_first:
                self.finished_ok.emit(
                    f"Тестовая передача завершена: записан 1 фильтр в окно «{title}». "
                    "Проверьте значения в Awave и измерьте результат перед полным переносом."
                )
            else:
                self.finished_ok.emit(
                    f"Перенос завершён: записано {active_count} PEQ-фильтров; "
                    f"Gain остальных {self.total_bands - active_count} полос установлен в 0 dB "
                    f"в окне «{title}»."
                )
        except InterruptedError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:
            self.failed.emit(str(exc))
