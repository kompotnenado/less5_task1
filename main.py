"""Точка входа: python main.py"""

import ctypes

import db
from gui import ReminderApp


def main():
    try:  # чёткий шрифт на мониторах с масштабированием Windows
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    db.init_db()
    app = ReminderApp()
    app.mainloop()


if __name__ == "__main__":
    main()
