"""Screenshot-style editor. Existing database schema and contact snapshot semantics.
SMS, call notifications, tracking and automatic money calculations are not implemented.
"""
import os
import webbrowser
from datetime import datetime
from urllib.parse import quote_plus
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
from database import now


def display_value(value):
    return '' if value is None else str(value)


def changed_values(original, edited, creating=False):
    return {key: value for key, value in edited.items()
            if creating or display_value(original.get(key)) != value}


def conflicting_fields(original, current, changes):
    return [key for key, value in changes.items()
            if display_value(current.get(key)) != display_value(original.get(key))
            and display_value(current.get(key)) != value]


def flag_value(value):
    return display_value(value).strip().casefold() in {'1', 'true', 'yes', 'да'}


def preserved_flag(original, checked):
    return display_value(original) if bool(checked) == flag_value(original) else ('1' if checked else '0')


class OrderEditor(tk.Toplevel):
    MULTILINE = {'polomka', 'kommentarij', 'vipolnenie_raboti', 'sostoyanie', 'komplektonst'}
    CLIENT = ('surname', 'phone', 'Adress', 'AboutUs')
    DEVICE = ('WhatRemont', 'brand', 'model', 'SerialNumber', 'DeviceColour')
    REPAIR = ('Status_remonta', 'master', 'Garanty', 'AdressSC', 'wait_zakaz')
    MONEY = ('predvaritelnaya_stoimost', 'Predoplata', 'Zatrati', 'okonchatelnaya_stoimost_remonta', 'Skidka')
    DATES = ('Data_priema', 'Data_predoplaty', 'Data_vidachi')

    def __init__(self, app, ident, labels, statuses):
        super().__init__(app)
        self.app, self.ident, self.labels = app, ident, labels
        self.original = app.db.get('Catalog', ident) if ident is not None else {}
        self.columns = set(app.db.columns('Catalog')) - {'Deleted'}
        self.fields, self.variables, self.texts = {}, {}, {}
        self.statuses = list(dict.fromkeys(list(statuses) + [display_value(self.original.get('Status_remonta'))]))
        self.title('Редактирование — заказ №' + str(ident) if ident is not None else 'Новый заказ')
        self.geometry('1070x744'); self.minsize(830, 560); self.transient(app)
        self.protocol('WM_DELETE_WINDOW', self.cancel)
        self.bind('<Escape>', lambda e: self.cancel())
        self.bind('<Control-s>', lambda e: self.save())
        style = ttk.Style(self)
        style.configure('Order.Blue.TLabel', foreground='#4169b1')
        style.configure('Order.Red.TLabel', foreground='#d00000')
        shell = ttk.Frame(self, padding=5); shell.pack(fill='both', expand=True)
        shell.columnconfigure(0, weight=1); shell.columnconfigure(1, minsize=195); shell.rowconfigure(0, weight=1)
        self.tabs = ttk.Notebook(shell); self.tabs.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        record, client, self.dates_page, extra = [ttk.Frame(self.tabs) for _ in range(4)]
        for page, title in zip((record, client, self.dates_page, extra), ('Запись', 'Клиент', 'Даты', 'Дополнительные поля')):
            self.tabs.add(page, text=title)
        self.build_record(self.scroll_body(record, 834, 660))
        ttk.Label(client, text='Контактный снимок заказа. Общая карточка ClientsMap не изменяется.', wraplength=650).pack(padx=8, pady=12)
        for key in self.CLIENT:
            self.flow_field(client, key)
        ttk.Label(self.dates_page, text='Даты сохраняются вместе с заказом. Статус не меняет даты автоматически.', wraplength=650).pack(padx=8, pady=12)
        for key in self.DATES:
            self.flow_field(self.dates_page, key)
        body = self.scroll_body(extra)
        ttk.Label(body, text='Дополнительные поля базы; ключи и связи доступны только для просмотра.', wraplength=650).pack(padx=8, pady=12)
        for key in sorted(self.columns - set(self.fields)):
            self.flow_field(body, key, key in {'ClientId', 'Image_key', 'Barcode'})
        rail = ttk.Frame(shell); rail.grid(row=0, column=1, sticky='nsew')
        ttk.Label(rail, text='История ремонта', anchor='center').pack(fill='x', pady=(14, 7))
        self.history = ScrolledText(rail, width=25, height=24, wrap='word', font=('Arial', 9), background='#f0f0f0')
        self.history.pack(fill='both', expand=True)
        ttk.Button(rail, text='Журнал операций', command=self.show_journal).pack(fill='x', pady=(6, 0))
        self.initial_values = self.values(); self.load_history(); self.grab_set()

    def scroll_body(self, parent, width=None, height=None):
        parent.rowconfigure(0, weight=1); parent.columnconfigure(0, weight=1)
        canvas = tk.Canvas(parent, highlightthickness=0)
        sy = ttk.Scrollbar(parent, orient='vertical', command=canvas.yview)
        sx = ttk.Scrollbar(parent, orient='horizontal', command=canvas.xview)
        canvas.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        canvas.grid(row=0, column=0, sticky='nsew'); sy.grid(row=0, column=1, sticky='ns'); sx.grid(row=1, column=0, sticky='ew')
        body = ttk.Frame(canvas, width=width or 700, height=height or 1)
        handle = canvas.create_window((0, 0), window=body, anchor='nw')
        body.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        if width is None:
            canvas.bind('<Configure>', lambda e: canvas.itemconfigure(handle, width=max(450, e.width)))
        return body

    def initial(self, key):
        if self.ident is None:
            if key == 'Data_priema': return now()
            if key == 'Status_remonta': return 'Принят'
            if key in self.MONEY: return '0'
        return display_value(self.original.get(key))

    def control(self, parent, key, readonly=False, combo=False):
        if key not in self.columns: return ttk.Entry(parent, state='disabled')
        if key in self.MULTILINE:
            w = ScrolledText(parent, height=3, width=30, wrap='word', undo=True, font=('Arial', 9), borderwidth=1)
            w.insert('1.0', self.initial(key)); self.texts[key] = w
            self.fields[key] = lambda w=w: w.get('1.0', 'end-1c')
            return w
        if key not in self.variables:
            self.variables[key] = tk.StringVar(self, value=self.initial(key)); self.fields[key] = self.variables[key].get
        v = self.variables[key]
        if combo:
            choices = self.statuses if key == 'Status_remonta' else [v.get()]
            if key == 'Garanty': choices = list(dict.fromkeys([v.get(), 'Без гарантии']))
            w = ttk.Combobox(parent, textvariable=v, values=choices, state='readonly' if readonly else 'normal')
            for seq in ('<MouseWheel>', '<Button-4>', '<Button-5>'): w.bind(seq, lambda e: 'break')
            return w
        return ttk.Entry(parent, textvariable=v, state='readonly' if readonly else 'normal')

    def field(self, body, key, title, x, y, width, height=22, color='TLabel', combo=False):
        ttk.Label(body, text=title, anchor='center', style=color).place(x=x, y=y, width=width, height=16)
        self.control(body, key, combo=combo).place(x=x, y=y+16, width=width, height=height)

    def flow_field(self, parent, key, readonly=False):
        if key not in self.columns: return
        line = ttk.Frame(parent, padding=(8, 3)); line.pack(fill='x')
        ttk.Label(line, text=self.labels.get(key, key)).pack(anchor='w')
        self.control(line, key, readonly).pack(fill='x', pady=2)

    def button(self, body, title, command, x, y, width, height=27):
        w = ttk.Button(body, text=title, command=command); w.place(x=x, y=y, width=width, height=height)
        if command is None: w.state(['disabled'])

    def build_record(self, b):
        blue, red = 'Order.Blue.TLabel', 'Order.Red.TLabel'
        self.number_label = ttk.Label(b, text='Редактирование записи номер: ' + (str(self.ident) if self.ident is not None else 'новая'), anchor='center', relief='solid', borderwidth=1)
        self.number_label.place(x=0, y=0, width=340, height=46)
        for k, t, y in (('surname','ФИО',50), ('phone','Телефон',86), ('WhatRemont','Тип устройства',122), ('brand','Название бренда',160)):
            self.field(b,k,t,0,y,340,color=blue,combo=k in {'WhatRemont','brand'})
        self.field(b,'model','Модель',0,198,246,42,blue)
        self.button(b,'Поиск в Google',self.search_web,252,214,88,42)
        self.field(b,'SerialNumber','Серийный номер',0,256,340,color=blue)
        self.field(b,'sostoyanie','Состояние приёма',0,294,340,134,blue)
        self.button(b,'Редактировать даты',lambda: self.tabs.select(self.dates_page),0,452,340)
        self.button(b,'В архив',self.archive,0,484,136)
        self.button(b,'Открыть папку ремонта',self.open_folder,142,484,198)
        self.field(b,'komplektonst','Комплектность',350,0,238,108,blue)
        self.field(b,'polomka','Неисправность',350,128,238,83,blue)
        for k,t,y in (('DeviceColour','Цвет устройства',231),('AdressSC','Адрес СЦ',272),('AboutUs','Откуда о нас узнали',310)):
            self.field(b,k,t,350,y,238,combo=True)
        self.field(b,'Adress','Адрес клиента',350,348,238,40)
        self.field(b,'Status_remonta','Статус заказа',350,408,238,combo=True)
        self.button(b,'Сохранить и выйти',self.save,350,452,238)
        self.button(b,'Акт пр. Гар',lambda: self.print_act('warranty_intake'),350,484,115)
        self.button(b,'Акт выд. Гар',lambda: self.print_act('warranty_release'),473,484,115)
        self.field(b,'predvaritelnaya_stoimost','Предв. стоим. ремонта',597,0,237,color=red)
        self.field(b,'Predoplata','Предоплата',597,38,237,color=red)
        if 'wait_zakaz' in self.columns:
            self.wait = tk.BooleanVar(self, value=flag_value(self.original.get('wait_zakaz')))
            self.fields['wait_zakaz'] = lambda: preserved_flag(self.original.get('wait_zakaz'),self.wait.get())
            ttk.Checkbutton(b,text='Требует заказа',variable=self.wait).place(x=642,y=80,width=170,height=20)
        self.field(b,'Zatrati','Затраты',597,100,106,color=red)
        self.button(b,'Перейти на склад',self.go_to_stock,710,116,124,22)
        self.field(b,'vipolnenie_raboti','Выполненные работы',597,138,237,112)
        self.field(b,'master','Мастер',597,270,237,combo=True)
        self.field(b,'Garanty','Гарантия',597,308,237,combo=True)
        self.field(b,'Skidka','Скидка',597,346,237,color=red)
        self.field(b,'okonchatelnaya_stoimost_remonta','Окончательная стоимость',597,386,237,color=red)
        ttk.Checkbutton(b,text='Нужно позвонить',state='disabled').place(x=597,y=428,width=143,height=20)
        self.button(b,'SMS',None,743,426,91,22)
        self.button(b,'Акт приёма',lambda: self.print_act('intake'),597,452,237)
        self.button(b,'Акт выдачи',lambda: self.print_act('release'),597,484,237)
        self.button(b,'Отслеживание не подключено',None,597,514,237,18)
        self.field(b,'kommentarij','Комментарий, не виден клиенту',0,534,834,110)

    def values(self):
        return {key: getter() for key, getter in self.fields.items()}

    def dirty(self):
        return self.values() != self.initial_values

    def persist(self):
        changes = changed_values(self.original,self.values(),self.ident is None)
        if self.ident is not None:
            current = self.app.db.get('Catalog',self.ident)
            if flag_value(current.get('Deleted')): raise ValueError('Заказ в архиве. Сначала восстановите его.')
            conflicts = conflicting_fields(self.original,current,changes)
            if conflicts: raise ValueError('Поля изменены после открытия формы: ' + ', '.join(self.labels.get(k,k) for k in conflicts) + '. Откройте заказ заново.')
        if changes or self.ident is None: self.ident = self.app.db.save('Catalog',changes,self.ident)
        self.original = self.app.db.get('Catalog',self.ident)
        for k,v in self.variables.items(): v.set(display_value(self.original.get(k)))
        for k,w in self.texts.items():
            w.delete('1.0','end'); w.insert('1.0',display_value(self.original.get(k))); w.edit_reset()
        if hasattr(self,'wait'): self.wait.set(flag_value(self.original.get('wait_zakaz')))
        self.initial_values = self.values()
        self.number_label.configure(text='Редактирование записи номер: ' + str(self.ident))
        self.title('Редактирование — заказ №' + str(self.ident))
        self.load_history(); self.app.refresh()
        return self.ident

    def ensure_saved(self):
        if self.ident is None or self.dirty():
            if not messagebox.askyesno('Сохранение','Для этой операции нужно сохранить заказ. Сохранить?',parent=self): return False
            self.persist()
        return True

    def save(self):
        try: self.persist()
        except Exception as exc:
            messagebox.showerror('Не удалось сохранить заказ',str(exc),parent=self); return
        self.destroy()

    def cancel(self):
        if self.dirty() and not messagebox.askyesno('Закрытие','Закрыть без сохранения?',parent=self): return
        self.destroy()

    def load_history(self):
        self.history.configure(state='normal'); self.history.delete('1.0','end')
        if self.ident is not None:
            for r in self.app.db.states(self.ident):
                self.history.insert('end',display_value(r.get('date'))+'\n'+display_value(r.get('State'))+'\n\n')
        self.history.configure(state='disabled')

    def search_web(self):
        v = self.values(); query = ' '.join(v.get(k,'') for k in ('brand','model','polomka')).strip()
        if query: webbrowser.open('https://www.google.com/search?q='+quote_plus(query))

    def print_act(self,kind):
        try:
            if not self.app.settings.get('firm_name'):
                messagebox.showinfo('Реквизиты','Заполните реквизиты через меню «База данных» главного окна.',parent=self); return
            if not self.ensure_saved(): return
            from printing import render_act
            content = render_act(self.app.db,self.ident,kind,self.app.settings)
            directory = self.app.home/'print'; directory.mkdir(exist_ok=True)
            path = directory/(kind+'_'+str(self.ident)+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.html')
            path.write_text(content,encoding='utf-8'); webbrowser.open(path.resolve().as_uri())
        except Exception as exc: messagebox.showerror('Печать',str(exc),parent=self)

    def open_folder(self):
        try:
            if not self.ensure_saved(): return
            client = display_value(self.original.get('ClientId'))
            client = str(int(client)) if client.isdecimal() else 'unlinked'
            path = self.app.home/'ClientFiles'/client/str(int(self.ident)); path.mkdir(parents=True,exist_ok=True)
            if os.name == 'nt': os.startfile(str(path))
            else: webbrowser.open(path.resolve().as_uri())
        except Exception as exc: messagebox.showerror('Папка ремонта',str(exc),parent=self)

    def go_to_stock(self):
        try:
            if not self.ensure_saved(): return
            self.destroy(); self.app.tabs.select(1)
        except Exception as exc: messagebox.showerror('Склад',str(exc),parent=self.app)

    def archive(self):
        if self.ident is None: return
        note = 'Переместить заказ в архив?'
        if self.dirty(): note += '\nНесохранённые изменения формы не сохранятся.'
        if not messagebox.askyesno('Архив',note,parent=self): return
        try: self.app.db.archive(self.ident); self.app.refresh(); self.destroy()
        except Exception as exc: messagebox.showerror('Архив',str(exc),parent=self)

    def show_journal(self):
        if self.ident is None: return
        win = tk.Toplevel(self); win.title('Журнал заказа №'+str(self.ident)); win.geometry('750x500'); win.transient(self)
        text = ScrolledText(win,wrap='word'); text.pack(fill='both',expand=True)
        for r in self.app.db.history(self.ident):
            text.insert('end',display_value(r.get('DATA'))+' | '+display_value(r.get('WHO'))+' | '+display_value(r.get('WHAT'))+'\n'+display_value(r.get('FULLWHAT'))+'\n\n')
        text.configure(state='disabled'); win.grab_set()
        def close(): win.destroy(); self.grab_set()
        win.protocol('WM_DELETE_WINDOW',close)
        win.bind('<Escape>',lambda e: (close(),'break')[-1])
