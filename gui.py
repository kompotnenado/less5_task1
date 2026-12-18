"""Графический интерфейс напоминалки (tkinter) и логика срабатывания напоминаний."""

import tkinter as tk
from datetime import datetime, timedelta
from tkinter import messagebox, ttk

import db
from notifier import ReminderPopup, show_toast

CHECK_INTERVAL_MS = 5000  # как часто проверять наступившие напоминания
INPUT_FORMAT = "%Y-%m-%d %H:%M"
SHOW_FORMAT = "%d.%m.%Y %H:%M"
FILTER_ALL = "Все"

ROW_COLORS = {
    db.STATUS_PENDING: "#fff3cd",
    db.STATUS_DONE: "#c8e6c9",
    db.STATUS_OVERDUE: "#f4c7c3",
    db.STATUS_CANCELLED: "#e0e0e0",
}


def _fmt(value):
    return datetime.strptime(value, db.DT_FORMAT).strftime(SHOW_FORMAT)


class ReminderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Напоминалка")
        # коэффициент масштаба экрана (100% -> 1.0, 150% -> 1.5)
        self.k = max(1.0, self.winfo_fpixels("1i") / 96)
        self.geometry(f"{self._px(1060)}x{self._px(720)}")
        self.minsize(self._px(860), self._px(600))
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._open_popups = set()  # id напоминаний, для которых уже открыто окно

        style = ttk.Style(self)
        style.configure("Treeview", rowheight=self._px(24), font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

        self._build_form()
        self._build_toolbar()
        self._build_table()
        self._build_actions()

        self._set_time_offset(5)
        self.refresh()
        self.after(500, self._check_due)

    def _px(self, value):
        return int(value * self.k)

    # ---------- построение интерфейса ----------

    def _build_form(self):
        tk.Label(self, text="Напоминалка", font=("Segoe UI", 16, "bold")).pack(pady=(10, 6))

        form = ttk.LabelFrame(self, text="Добавить новое напоминание", padding=10)
        form.pack(fill="x", padx=12)
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="Заголовок:").grid(row=0, column=0, sticky="w", pady=4)
        self.title_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.title_var).grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(form, text="Описание:").grid(row=1, column=0, sticky="w", pady=4)
        self.desc_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.desc_var).grid(row=1, column=1, sticky="ew", pady=4)

        ttk.Label(form, text="Дата и время:").grid(row=2, column=0, rowspan=2, sticky="w")
        quick = ttk.Frame(form)
        quick.grid(row=2, column=1, sticky="w", pady=(4, 2))
        for text, minutes in (("Через 1 мин", 1), ("Через 5 мин", 5),
                              ("Через 15 мин", 15), ("Через 30 мин", 30),
                              ("Через 1 час", 60)):
            ttk.Button(quick, text=text,
                       command=lambda m=minutes: self._set_time_offset(m)).pack(side="left", padx=(0, 6))

        self.time_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.time_var).grid(row=3, column=1, sticky="ew", pady=(2, 4))
        ttk.Label(form, text="формат: ГГГГ-ММ-ДД ЧЧ:ММ", foreground="#777").grid(
            row=4, column=1, sticky="w")

        btns = ttk.Frame(form)
        btns.grid(row=5, column=0, columnspan=2, pady=(8, 0))
        ttk.Button(btns, text="Добавить напоминание", command=self._add).pack(side="left", padx=4)
        ttk.Button(btns, text="Тест уведомления", command=self._test_notification).pack(side="left", padx=4)

    def _build_toolbar(self):
        bar = ttk.Frame(self, padding=(12, 10, 12, 4))
        bar.pack(fill="x")
        ttk.Label(bar, text="Фильтр по статусу:").pack(side="left")
        self.filter_var = tk.StringVar(value=FILTER_ALL)
        combo = ttk.Combobox(bar, textvariable=self.filter_var, state="readonly", width=14,
                             values=(FILTER_ALL,) + db.STATUSES)
        combo.pack(side="left", padx=6)
        combo.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        ttk.Button(bar, text="Обновить", command=self.refresh).pack(side="left")
        self.stats_var = tk.StringVar()
        ttk.Label(bar, textvariable=self.stats_var).pack(side="right")

    def _build_table(self):
        frame = ttk.LabelFrame(self, text="Список напоминаний", padding=6)
        frame.pack(fill="both", expand=True, padx=12)

        columns = ("id", "title", "desc", "when", "status", "created")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="extended")
        for col, text, width, anchor in (
            ("id", "ID", 45, "center"),
            ("title", "Заголовок", 180, "w"),
            ("desc", "Описание", 250, "w"),
            ("when", "Дата/Время", 140, "center"),
            ("status", "Статус", 105, "center"),
            ("created", "Создано", 140, "center"),
        ):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=self._px(width), minwidth=self._px(width) if col in ("when", "created", "status") else 20, anchor=anchor, stretch=col in ("title", "desc"))
        for status, color in ROW_COLORS.items():
            self.tree.tag_configure(status, background=color)

        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="Отметить «Готово»", command=lambda: self._set_selected(db.STATUS_DONE))
        menu.add_command(label="Отметить «Отменено»", command=lambda: self._set_selected(db.STATUS_CANCELLED))
        menu.add_separator()
        menu.add_command(label="Удалить", command=self._delete_selected)

        def popup_menu(event):
            row = self.tree.identify_row(event.y)
            if row and row not in self.tree.selection():
                self.tree.selection_set(row)
            if self.tree.selection():
                menu.tk_popup(event.x_root, event.y_root)

        self.tree.bind("<Button-3>", popup_menu)
        self.tree.bind("<Delete>", lambda e: self._delete_selected())

    def _build_actions(self):
        bar = ttk.Frame(self, padding=(12, 8, 12, 12))
        bar.pack(fill="x")
        ttk.Button(bar, text="✔ Готово",
                   command=lambda: self._set_selected(db.STATUS_DONE)).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="✖ Отменено",
                   command=lambda: self._set_selected(db.STATUS_CANCELLED)).pack(side="left", padx=6)
        ttk.Button(bar, text="🗑 Удалить", command=self._delete_selected).pack(side="left", padx=6)
        ttk.Label(bar, text="Программа может быть свёрнута — напоминания всё равно сработают.",
                  foreground="#777").pack(side="right")

    # ---------- действия пользователя ----------

    def _set_time_offset(self, minutes):
        when = datetime.now() + timedelta(minutes=minutes)
        self.time_var.set(when.strftime(INPUT_FORMAT))

    def _add(self):
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("Напоминалка", "Введите заголовок напоминания.")
            return
        try:
            when = datetime.strptime(self.time_var.get().strip(), INPUT_FORMAT)
        except ValueError:
            messagebox.showwarning("Напоминалка",
                                   "Неверная дата. Формат: ГГГГ-ММ-ДД ЧЧ:ММ, например 2026-12-31 23:59")
            return
        if when <= datetime.now():
            if not messagebox.askyesno("Напоминалка",
                                       "Это время уже прошло. Всё равно добавить?"):
                return
        db.add_reminder(title, self.desc_var.get().strip(), when)
        self.title_var.set("")
        self.desc_var.set("")
        self._set_time_offset(5)
        self.refresh()
        self._check_due(reschedule=False)

    def _test_notification(self):
        show_toast("Тест уведомления", "Уведомления Windows работают!")
        ReminderPopup(self, "Тест уведомления", "Так будет выглядеть напоминание.",
                      datetime.now().strftime(SHOW_FORMAT), lambda action: None)

    def _selected_ids(self):
        return [int(self.tree.set(item, "id")) for item in self.tree.selection()]

    def _set_selected(self, status):
        ids = self._selected_ids()
        if not ids:
            messagebox.showinfo("Напоминалка", "Выберите напоминание в списке.")
            return
        for rid in ids:
            db.set_status(rid, status)
        self.refresh()

    def _delete_selected(self):
        ids = self._selected_ids()
        if not ids:
            messagebox.showinfo("Напоминалка", "Выберите напоминание в списке.")
            return
        if messagebox.askyesno("Напоминалка", f"Удалить выбранные напоминания ({len(ids)} шт.)?"):
            for rid in ids:
                db.delete_reminder(rid)
            self.refresh()

    def refresh(self):
        selected = self.filter_var.get()
        status = None if selected == FILTER_ALL else selected
        self.tree.delete(*self.tree.get_children())
        for r in db.get_reminders(status):
            self.tree.insert("", "end", tags=(r["status"],), values=(
                r["id"], r["title"], r["description"], _fmt(r["remind_at"]),
                r["status"], _fmt(r["created_at"]),
            ))
        s = db.get_stats()
        self.stats_var.set(
            f"Всего: {s['Всего']} | Ожидает: {s[db.STATUS_PENDING]} | "
            f"Готово: {s[db.STATUS_DONE]} | Просрочено: {s[db.STATUS_OVERDUE]} | "
            f"Отменено: {s[db.STATUS_CANCELLED]}"
        )

    # ---------- срабатывание напоминаний ----------

    def _check_due(self, reschedule=True):
        """Ищет наступившие напоминания. Работает по таймеру, в том числе когда окно свёрнуто."""
        for r in db.get_due_reminders():
            if r["id"] in self._open_popups:
                continue
            self._fire(r)
        if reschedule:
            self.after(CHECK_INTERVAL_MS, self._check_due)

    def _fire(self, reminder):
        rid = reminder["id"]
        self._open_popups.add(rid)
        show_toast("⏰ " + reminder["title"], reminder["description"])

        def on_action(action):
            self._open_popups.discard(rid)
            if action == "done":
                db.set_status(rid, db.STATUS_DONE)
            elif action.startswith("snooze"):  # "snooze5" / "snooze30"
                minutes = int(action[len("snooze"):])
                db.snooze(rid, datetime.now() + timedelta(minutes=minutes))
            else:  # закрыли без отметки — напоминание просрочено
                db.set_status(rid, db.STATUS_OVERDUE)
            self.refresh()

        ReminderPopup(self, reminder["title"], reminder["description"],
                      "Время: " + _fmt(reminder["remind_at"]), on_action)

    def _on_close(self):
        if messagebox.askyesno(
            "Напоминалка",
            "Закрыть программу? Пока она закрыта, напоминания не будут срабатывать.\n\n"
            "Чтобы получать напоминания, достаточно свернуть окно.",
        ):
            self.destroy()
