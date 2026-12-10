"""Structured order form; uses the existing Database API without schema changes.

Based on control names in miworks/Editor.Designer.cs, not a pixel-perfect port.
The client tab edits the order's client snapshot, NOT ClientsMap.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from database import now


def display_value(value):
    return '' if value is None else str(value)


def changed_values(original, edited, creating=False):
    """Keep zeroes; existing unedited fields must not be overwritten."""
    return {key: value for key, value in edited.items()
            if creating or display_value(original.get(key)) != value}


def conflicting_fields(original, current, changes):
    return [key for key, value in changes.items()
            if display_value(current.get(key)) != display_value(original.get(key))
            and display_value(current.get(key)) != value]


class OrderEditor(tk.Toplevel):
    MULTILINE = {'polomka', 'kommentarij', 'vipolnenie_raboti',
                 'sostoyanie', 'komplektonst'}
    CLIENT = ('surname', 'phone', 'Adress', 'AboutUs')
    DEVICE = ('WhatRemont', 'brand', 'model', 'SerialNumber', 'DeviceColour')
    REPAIR = ('Status_remonta', 'master', 'Garanty', 'AdressSC', 'wait_zakaz')
    MONEY = ('predvaritelnaya_stoimost', 'Predoplata', 'Zatrati',
             'okonchatelnaya_stoimost_remonta', 'Skidka')
    DATES = ('Data_priema', 'Data_predoplaty', 'Data_vidachi')

    def __init__(self, app, ident, labels, statuses):
        super().__init__(app)
        self.app, self.ident, self.labels = app, ident, labels
        self.original = app.db.get('Catalog', ident) if ident is not None else {}
        self.columns = set(app.db.columns('Catalog')) - {'Deleted'}
        self.fields = {}
        self.statuses = list(dict.fromkeys(list(statuses) +
                        [display_value(self.original.get('Status_remonta'))]))
        self.title('Редактирование — заказ №' + str(ident) if ident is not None else 'Новый заказ')
        self.geometry('1080x760')
        self.minsize(800, 580)
        self.transient(app)
        self.protocol('WM_DELETE_WINDOW', self.cancel)
        self.bind('<Escape>', lambda event: self.cancel())
        self.bind('<Control-s>', lambda event: self.save())
        header = ttk.Frame(self, padding=(12, 10))
        header.pack(fill='x')
        ttk.Label(header, text='Заказ №' + str(ident) if ident is not None else 'Новый заказ',
                  font=('Arial', 12, 'bold')).pack(side='left')
        ttk.Label(header, text='Ctrl+S — сохранить · Esc — закрыть').pack(side='right')
        tabs = ttk.Notebook(self)
        tabs.pack(fill='both', expand=True, padx=10)
        record = self.page(tabs, 'Запись')
        client = self.page(tabs, 'Клиент')
        technical = self.page(tabs, 'Дополнительные поля')
        record.columnconfigure(0, weight=3)
        record.columnconfigure(1, weight=2)
        left = ttk.Frame(record)
        right = ttk.Frame(record)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 8))
        right.grid(row=0, column=1, sticky='nsew')
        self.group(left, 'Устройство', self.DEVICE)
        details = ttk.LabelFrame(left, text='Приём и выполненные работы', padding=8)
        details.pack(fill='x', pady=5)
        for key in ('sostoyanie', 'komplektonst', 'polomka', 'kommentarij', 'vipolnenie_raboti'):
            self.field(details, key)
        self.group(right, 'Ремонт', self.REPAIR)
        self.group(right, 'Стоимость', self.MONEY)
        ttk.Label(right, text='Скидка: исходное поле базы. Автоматический пересчёт не выполняется.',
                  wraplength=300).pack(fill='x', pady=4)
        self.group(right, 'Даты', self.DATES)
        history = ttk.LabelFrame(right, text='История статусов', padding=8)
        history.pack(fill='both', expand=True, pady=5)
        self.history = tk.Text(history, height=6, width=32, wrap='word', state='disabled')
        self.history.pack(fill='both', expand=True)
        self.load_history()
        ttk.Label(client, text='Контактные данные в заказе. Общая карточка клиента в базе клиентов здесь не изменяется.',
                  wraplength=700).pack(anchor='w', pady=8)
        self.group(client, 'Клиент', self.CLIENT)
        remaining = sorted(self.columns - set(self.fields))
        ttk.Label(technical, text='Дополнительные поля базы сохраняются без изменения схемы. '
                  'Связи и ключи изображений доступны только для просмотра.', wraplength=700).pack(anchor='w', pady=8)
        extra = ttk.LabelFrame(technical, text='Данные', padding=8)
        extra.pack(fill='x')
        for key in remaining:
            self.field(extra, key, readonly=key in {'ClientId', 'Image_key', 'Barcode'})
        footer = ttk.Frame(self, padding=10)
        footer.pack(fill='x')
        ttk.Button(footer, text='Сохранить', command=self.save).pack(side='right', padx=5)
        ttk.Button(footer, text='Отмена', command=self.cancel).pack(side='right')
        ttk.Label(footer, text='Фотографии, запчасти и печать доступны из главного окна.').pack(side='left')
        self.grab_set()

    def page(self, tabs, title):
        outer = ttk.Frame(tabs)
        tabs.add(outer, text=title)
        canvas = tk.Canvas(outer, highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient='vertical', command=canvas.yview)
        scrollbar.pack(side='right', fill='y')
        canvas.pack(fill='both', expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        body = ttk.Frame(canvas, padding=10)
        handle = canvas.create_window((0, 0), window=body, anchor='nw')
        body.bind('<Configure>', lambda event: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda event: canvas.itemconfigure(handle, width=event.width))
        # Bind locally rather than bind_all: no handlers survive closing the dialog.
        def wheel(event):
            if event.num == 4:
                step = -1
            elif event.num == 5:
                step = 1
            else:
                step = -1 if event.delta > 0 else 1
            canvas.yview_scroll(step * 3, 'units')
        for sequence in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            canvas.bind(sequence, wheel)
        return body

    def group(self, parent, title, keys):
        frame = ttk.LabelFrame(parent, text=title, padding=8)
        frame.pack(fill='x', pady=5)
        for key in keys:
            self.field(frame, key)

    def field(self, parent, key, readonly=False):
        if key not in self.columns or key in self.fields:
            return
        value = display_value(self.original.get(key))
        if self.ident is None:
            if key == 'Data_priema':
                value = now()
            elif key == 'Status_remonta':
                value = 'Принят'
        line = ttk.Frame(parent)
        line.pack(fill='x', pady=3)
        ttk.Label(line, text=self.labels.get(key, key)).pack(anchor='w')
        if key in self.MULTILINE:
            widget = tk.Text(line, height=3, width=30, wrap='word', undo=True)
            widget.insert('1.0', value)
            getter = lambda w=widget: w.get('1.0', 'end-1c')
        else:
            variable = tk.StringVar(value=value)
            if key == 'Status_remonta':
                widget = ttk.Combobox(line, textvariable=variable, values=self.statuses)
            else:
                widget = ttk.Entry(line, textvariable=variable)
            if readonly:
                widget.configure(state='readonly')
            getter = variable.get
        widget.pack(fill='x')
        self.fields[key] = getter

    def values(self):
        return {key: getter() for key, getter in self.fields.items()}

    def load_history(self):
        self.history.configure(state='normal')
        self.history.delete('1.0', 'end')
        if self.ident is not None:
            for row in self.app.db.states(self.ident):
                self.history.insert('end', display_value(row.get('date')) + ' — ' +
                                    display_value(row.get('State')) + '\n')
        self.history.configure(state='disabled')

    def save(self):
        try:
            changes = changed_values(self.original, self.values(), self.ident is None)
            if self.ident is not None:
                current = self.app.db.get('Catalog', self.ident)
                conflicts = conflicting_fields(self.original, current, changes)
                if conflicts:
                    raise ValueError('Эти поля изменены после открытия формы: ' +
                                     ', '.join(self.labels.get(k, k) for k in conflicts) +
                                     '. Закройте форму и откройте заказ заново.')
            if changes:
                self.app.db.save('Catalog', changes, self.ident)
        except Exception as exc:
            messagebox.showerror('Не удалось сохранить заказ', str(exc), parent=self)
            return
        self.destroy()
        self.app.refresh()

    def cancel(self):
        if changed_values(self.original, self.values(), self.ident is None):
            if not messagebox.askyesno('Закрытие', 'Закрыть форму без сохранения?', parent=self):
                return
        self.destroy()
