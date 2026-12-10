"""Appearance settings for the opt-in original-style window.

Saving is atomic through configuration.save_config. Opening or cancelling the
window never changes settings or database records.
"""
import tkinter as tk
from tkinter import ttk, messagebox

from configuration import save_config
from original_ui_preferences import DEFAULT_APPEARANCE, appearance_update


def show_settings(app):
    existing = getattr(app, '_appearance_window', None)
    if existing is not None and existing.winfo_exists():
        existing.deiconify()
        existing.lift()
        existing.focus_set()
        return existing

    win = tk.Toplevel(app)
    app._appearance_window = win
    win.title('Настройки — MyWork 2 Python')
    win.geometry('560x400')
    win.minsize(480, 360)
    win.transient(app)
    notebook = ttk.Notebook(win)
    notebook.pack(fill='both', expand=True, padx=10, pady=10)
    view = ttk.Frame(notebook, padding=14)
    documents = ttk.Frame(notebook, padding=14)
    notebook.add(view, text='Внешний вид')
    notebook.add(documents, text='Реквизиты и акты')

    highlight = tk.BooleanVar(value=bool(app.settings.get('original_ui_highlight', True)))
    stripes = tk.BooleanVar(value=bool(app.settings.get('original_ui_stripes', True)))
    days = tk.StringVar(value=str(app.highlight_days()))
    ttk.Label(view, text='Таблица заказов', font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(0, 12))
    ttk.Checkbutton(view, text='Подсвечивать просроченную диагностику',
                    variable=highlight).pack(anchor='w', pady=5)
    row = ttk.Frame(view)
    row.pack(fill='x', pady=5)
    ttk.Label(row, text='Порог диагностики, дней:').pack(side='left')
    threshold = ttk.Spinbox(row, from_=1, to=3650, textvariable=days, width=7)
    threshold.pack(side='left', padx=10)
    ttk.Checkbutton(view, text='Чередовать фон строк таблицы',
                    variable=stripes).pack(anchor='w', pady=5)
    ttk.Label(view, text='Порог используется существующим фильтром диагностики. '
              'Подсветка имеет приоритет над чередованием строк. '
              'Изменения применяются после сохранения; данные заказов не меняются.',
              wraplength=440, foreground='#555555').pack(anchor='w', pady=(14, 0))

    ttk.Label(documents, text='Название, телефон, адрес и тексты условий '
              'редактируются в отдельном окне реквизитов.',
              wraplength=440).pack(anchor='w', pady=(0, 14))
    ttk.Button(documents, text='Открыть реквизиты и тексты актов…',
               command=app.company_settings).pack(anchor='w')
    ttk.Label(documents, text='Авторизация, SMS и отслеживание отправлений '
              'в этом окне не реализованы.', wraplength=440,
              foreground='#555555').pack(anchor='w', pady=20)

    def close():
        if getattr(app, '_appearance_window', None) is win:
            app._appearance_window = None
        win.destroy()

    def defaults():
        highlight.set(DEFAULT_APPEARANCE['original_ui_highlight'])
        stripes.set(DEFAULT_APPEARANCE['original_ui_stripes'])
        days.set(str(DEFAULT_APPEARANCE['original_ui_days']))

    def save():
        try:
            # Read the latest config, since company settings can be edited while
            # this window is open. Do not overwrite them with a stale snapshot.
            updated = appearance_update(app.settings, highlight=highlight.get(),
                                        stripes=stripes.get(), days=days.get())
            save_config(app.home, updated)
        except (ValueError, OSError, tk.TclError) as exc:
            messagebox.showerror('Настройки не сохранены', str(exc), parent=win)
            return
        app.settings = updated
        app.refresh()
        close()

    buttons = ttk.Frame(win, padding=(10, 0, 10, 10))
    buttons.pack(fill='x')
    ttk.Button(buttons, text='По умолчанию', command=defaults).pack(side='left')
    ttk.Button(buttons, text='Отмена', command=close).pack(side='right')
    ttk.Button(buttons, text='Сохранить', command=save).pack(side='right', padx=6)
    win.protocol('WM_DELETE_WINDOW', close)
    win.bind('<Escape>', lambda event: close())
    threshold.focus_set()
    return win
