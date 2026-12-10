"""Delegate to existing supported company settings, not fake access controls."""
from tkinter import messagebox


def show_settings(app):
    messagebox.showinfo('Настройки Python',
        'Пока доступны реквизиты и тексты актов.\n'
        'Настройки пользователей, SMS и треков не перенесены.\n'
        'Подсветка диагностики: более 7 дней с даты приёма.\n'
        'Резервная копия доступна в меню «База данных».', parent=app)
    app.company_settings()
