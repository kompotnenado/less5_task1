"""Уведомления: системный toast Windows 11 и всплывающее окно поверх всех окон."""

import tkinter as tk

try:
    from winotify import Notification, audio

    HAS_TOAST = True
except ImportError:  # библиотека не установлена — останется только popup-окно
    HAS_TOAST = False

APP_ID = "Напоминалка"


def show_toast(title, message):
    """Системное уведомление Windows 11. Возвращает True, если удалось показать."""
    if not HAS_TOAST:
        return False
    try:
        toast = Notification(
            app_id=APP_ID,
            title=title,
            msg=message or " ",
            duration="long",
        )
        toast.set_audio(audio.Reminder, loop=False)
        toast.show()
        return True
    except Exception:
        return False


class ReminderPopup(tk.Toplevel):
    """Окно напоминания, которое появляется поверх всех окон.

    on_action(action) вызывается с одним из значений:
    "done", "snooze5" / "snooze30" (отложить на 5 / 30 минут) или "close".
    """

    def __init__(self, master, title, description, when_text, on_action):
        super().__init__(master)
        self._on_action = on_action
        self._handled = False

        self.title("Напоминание")
        self.configure(bg="#fff8e1", padx=20, pady=16)
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.protocol("WM_DELETE_WINDOW", lambda: self._finish("close"))

        tk.Label(self, text="⏰ " + title, font=("Segoe UI", 14, "bold"),
                 bg="#fff8e1", wraplength=380, justify="left").pack(anchor="w")
        tk.Label(self, text=when_text, font=("Segoe UI", 9),
                 fg="#666", bg="#fff8e1").pack(anchor="w", pady=(2, 8))
        if description:
            tk.Label(self, text=description, font=("Segoe UI", 11),
                     bg="#fff8e1", wraplength=380, justify="left").pack(anchor="w", pady=(0, 12))

        buttons = tk.Frame(self, bg="#fff8e1")
        buttons.pack(fill="x")
        tk.Button(buttons, text="Готово", width=12, bg="#c8e6c9",
                  command=lambda: self._finish("done")).pack(side="left", padx=(0, 6))
        tk.Button(buttons, text="Отложить 5 мин", width=14,
                  command=lambda: self._finish("snooze5")).pack(side="left", padx=6)
        tk.Button(buttons, text="Отложить 30 мин", width=15, bg="#bbdefb",
                  command=lambda: self._finish("snooze30")).pack(side="left", padx=(0, 6))
        tk.Button(buttons, text="Закрыть", width=10,
                  command=lambda: self._finish("close")).pack(side="right")

        self._place_bottom_right()
        # Окно должно появиться даже при свёрнутой программе
        self.deiconify()
        self.lift()
        self.focus_force()
        self.bell()

    def _place_bottom_right(self):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        x = self.winfo_screenwidth() - w - 30
        y = self.winfo_screenheight() - h - 90
        self.geometry(f"+{x}+{y}")

    def _finish(self, action):
        if self._handled:
            return
        self._handled = True
        self.destroy()
        self._on_action(action)
