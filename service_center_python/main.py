"""Локальная Python-версия учёта сервисного центра; Python 3.10+."""
import csv, html, os, sys, webbrowser
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from database import Database, number, now
from configuration import load_config, save_config, resolve_database, DEFAULTS
from printing import render_act, KINDS
from photos import add_photo, list_photos, get_photo, export_photo, remove_photo
from barcodes import find_order, render_label

LABELS = dict(Data_priema='Дата приёма',Data_vidachi='Дата выдачи',Data_predoplaty='Дата предоплаты',
 surname='ФИО клиента',phone='Телефон',AboutUs='Откуда узнали',WhatRemont='Тип устройства',brand='Бренд',model='Модель',
 SerialNumber='Серийный номер',sostoyanie='Состояние',komplektonst='Комплектность',polomka='Неисправность',
 kommentarij='Комментарий',predvaritelnaya_stoimost='Предварительная цена',Predoplata='Предоплата',Zatrati='Затраты',
 okonchatelnaya_stoimost_remonta='Итоговая стоимость',Skidka='Скидка (как в старой базе)',Status_remonta='Статус',
 master='Мастер',vipolnenie_raboti='Выполненные работы',Garanty='Гарантия',wait_zakaz='Требует заказа (старое поле)',
 Adress='Адрес клиента',Image_key='Ключ изображений',AdressSC='Адрес сервисного центра',DeviceColour='Цвет устройства',
 ClientId='ID клиента',Barcode='Штрихкод',Deleted='Архив',Naimenovanie='Наименование',Kategoriya='Категория',
 Podkategoriya='Подкатегория',Colour='Цвет',Brand='Бренд',Model='Модель',CountOf='Остаток',Price='Цена',Napominanie='Напоминание',
 Photo='Фото (путь)',Primechanie='Примечание',Photo2='Фото 2 (путь)',Photo3='Фото 3 (путь)',FIO='ФИО',Phone='Телефон',
 Blist='Чёрный список (старое поле)',date='Дата',aboutUs='Откуда узнали',id='Номер')
STATUSES = ['Принят','Диагностика','В работе','Ожидает запчасти','Готов','Выдан','Отказ']
COLUMNS = {'Catalog':['id','Data_priema','surname','phone','WhatRemont','brand','model','Status_remonta','master','okonchatelnaya_stoimost_remonta'],
 'Stock':['id','Naimenovanie','Kategoriya','Brand','Model','CountOf','Price'],
 'ClientsMap':['id','FIO','Phone','Adress','Primechanie']}

def error(fn):
    def wrap(*args,**kwargs):
        try: return fn(*args,**kwargs)
        except Exception as exc: messagebox.showerror('Не удалось выполнить операцию',str(exc))
    return wrap

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('Сервисный центр — Python'); self.geometry('1250x760'); self.minsize(850,550)
        self.home=Path.home()/'ServiceCenterPython';self.home.mkdir(exist_ok=True)
        self.settings=load_config(self.home)
        self.db=Database(resolve_database(self.home,self.settings)); self.views={}; self.show_archive=tk.BooleanVar(value=False); self.protocol('WM_DELETE_WINDOW',self.quit_app)
        menu=tk.Menu(self); fm=tk.Menu(menu,tearoff=False);menu.add_cascade(label='База данных',menu=fm)
        fm.add_command(label='Импортировать КОПИЮ базы MyWork2…',command=self.import_db)
        fm.add_command(label='Резервная копия…',command=self.backup)
        fm.add_command(label='Реквизиты и тексты актов…',command=self.company_settings)
        fm.add_command(label='Найти по штрихкоду… (F8)',command=self.scan_order)
        fm.add_command(label='О программе',command=self.about)
        self.bind('<F8>',lambda e:self.scan_order())
        self.config(menu=menu)
        self.path_label=ttk.Label(self,padding=8);self.path_label.pack(fill='x')
        self.tabs=ttk.Notebook(self); self.tabs.pack(fill='both',expand=True,padx=8,pady=4)
        for table,title in [('Catalog','Заказы'),('Stock','Склад'),('ClientsMap','Клиенты')]: self.make_tab(table,title)
        self.footer=ttk.Label(self,padding=8);self.footer.pack(fill='x');self.refresh()

    def make_tab(self,table,title):
        frame=ttk.Frame(self.tabs);self.tabs.add(frame,text=title)
        bar=ttk.Frame(frame);bar.pack(fill='x',pady=8)
        q=tk.StringVar();ttk.Entry(bar,textvariable=q,width=27).pack(side='left',padx=4)
        ttk.Button(bar,text='Поиск',command=self.refresh).pack(side='left')
        st=tk.StringVar()
        if table=='Catalog':
            cb=ttk.Combobox(bar,textvariable=st,values=['']+STATUSES,width=18);cb.pack(side='left',padx=4)
            cb.bind('<<ComboboxSelected>>',lambda e:self.refresh())
            ttk.Checkbutton(bar,text='Архив',variable=self.show_archive,command=self.refresh).pack(side='left',padx=4)
        for text,cmd in [('Добавить',lambda:self.edit(table)),('Изменить',lambda:self.edit(table,self.selected(table))),
                         ('CSV',lambda:self.export(table))]:ttk.Button(bar,text=text,command=cmd).pack(side='left',padx=3)
        if table=='Catalog':
            tools=ttk.Frame(frame);tools.pack(fill='x',pady=3)
            for text,cmd in [('Запчасти заказа',self.order_parts),('Фото',self.order_photos),('История',self.order_history),('Печать актов…',self.print_act),('Печатная карточка',self.print_order),('Этикетка',self.print_label),('В архив',self.archive),('Восстановить',self.restore_order)]:
                ttk.Button(tools,text=text,command=cmd).pack(side='left',padx=4)
        box=ttk.Frame(frame);box.pack(fill='both',expand=True)
        tree=ttk.Treeview(box,columns=COLUMNS[table],show='headings',selectmode='browse')
        for col in COLUMNS[table]:tree.heading(col,text=LABELS.get(col,col));tree.column(col,width=140 if col!='id' else 65,minwidth=55)
        sy=ttk.Scrollbar(box,orient='vertical',command=tree.yview);sx=ttk.Scrollbar(box,orient='horizontal',command=tree.xview)
        tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set);tree.grid(row=0,column=0,sticky='nsew');sy.grid(row=0,column=1,sticky='ns');sx.grid(row=1,column=0,sticky='ew');box.rowconfigure(0,weight=1);box.columnconfigure(0,weight=1)
        tree.bind('<Double-1>',lambda e:self.edit(table,self.selected(table)))
        self.views[table]=(tree,q,st);q.trace_add('write',lambda *a:self.refresh())

    def selected(self,table):
        ids=self.views[table][0].selection()
        if not ids:messagebox.showinfo('Выбор','Сначала выберите запись');return None
        return int(ids[0])

    @error
    def refresh(self):
        for table,(tree,q,st) in self.views.items():
            tree.delete(*tree.get_children())
            for row in self.db.rows(table,q.get(),st.get(),archived=(table=='Catalog' and self.show_archive.get())):tree.insert('', 'end',iid=str(row['id']),values=[row.get(c) or '' for c in COLUMNS[table]])
        self.path_label.config(text='Рабочая база: '+str(self.db.path))
        if hasattr(self,'footer'):self.footer.config(text='Этап 5: штрихкоды; F8 — поиск сканером. Без авторизации. Двойной щелчок — редактирование. Статусы можно вводить вручную.')

    @error
    def edit(self,table,ident=None):
        # Кнопка изменения без выбранной строки не создаёт новый заказ.
        if ident is None and self.focus_get() is self.views[table][0]:return
        row=self.db.get(table,ident) if ident else {}
        win=tk.Toplevel(self);win.title(('Изменение' if ident else 'Новая запись')+' — '+table);win.geometry('720x650');win.transient(self)
        canvas=tk.Canvas(win,highlightthickness=0);scroll=ttk.Scrollbar(win,command=canvas.yview);body=ttk.Frame(canvas,padding=12)
        scroll.pack(side='right',fill='y');canvas.pack(fill='both',expand=True);canvas.configure(yscrollcommand=scroll.set)
        handle=canvas.create_window((0,0),window=body,anchor='nw');body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(handle,width=e.width))
        fields={}
        for i,col in enumerate(c for c in self.db.columns(table) if c!='Deleted'):
            ttk.Label(body,text=LABELS.get(col,col)).grid(row=i,column=0,sticky='nw',pady=5)
            value=row.get(col) or ''
            if not ident and col in ('Data_priema','date'):value=now()
            if not ident and col=='Status_remonta':value='Принят'
            var=tk.StringVar(value=value);fields[col]=var
            entry=ttk.Combobox(body,textvariable=var,values=STATUSES) if col=='Status_remonta' else ttk.Entry(body,textvariable=var)
            entry.grid(row=i,column=1,sticky='ew',padx=8,pady=5)
        body.columnconfigure(1,weight=1)
        @error
        def save():
            values={k:v.get() for k,v in fields.items()}
            if table=='Catalog' and values.get('ClientId'):
                self.db.get('ClientsMap',int(values['ClientId']))
            if table=='Catalog' and ident and values.get('Status_remonta')=='Выдан' and not values.get('Data_vidachi'):
                values['Data_vidachi']=now()
            self.db.save(table,values,ident);win.destroy();self.refresh()
        ttk.Button(win,text='Сохранить',command=save).pack(pady=10)

    @error
    def archive(self):
        ident=self.selected('Catalog')
        if ident and messagebox.askyesno('Архив','Скрыть заказ из списка? Данные и списания сохранятся.'):
            self.db.archive(ident);self.refresh()

    @error
    def restore_order(self):
        ident=self.selected('Catalog')
        if ident and messagebox.askyesno('Восстановление','Вернуть заказ в активный список?'):
            self.db.restore(ident);self.refresh()

    @error
    def order_photos(self):
        ident=self.selected('Catalog')
        if not ident:return
        photo_db=self.db
        win=tk.Toplevel(self);win.title('Фотографии заказа №'+str(ident));win.geometry('900x540')
        ttk.Label(win,text='Фотографии хранятся внутри базы и входят в её резервную копию. Лимит одного файла: 20 МиБ.',wraplength=850).pack(padx=10,pady=8)
        tree=ttk.Treeview(win,columns=('name','size','date'),show='headings',selectmode='browse',height=8)
        for key,title in [('name','Имя файла'),('size','Размер, КиБ'),('date','Дата добавления')]:tree.heading(key,text=title)
        tree.pack(fill='both',expand=True,padx=10)
        preview=ttk.Label(win,text='Предпросмотр PNG/GIF; JPEG/BMP можно сохранить и открыть отдельно.',anchor='center')
        preview.pack(fill='both',expand=True,pady=8)
        def check_database():
            if self.db is not photo_db:raise ValueError('Рабочая база изменена. Закройте окно фотографий и откройте его заново.')
        def selected_photo():
            check_database()
            ids=tree.selection()
            if not ids:raise ValueError('Выберите фотографию')
            return int(ids[0])
        def load():
            check_database()
            tree.delete(*tree.get_children());preview.configure(image='',text='Выберите фотографию');preview.image=None
            for row in list_photos(self.db,ident):
                tree.insert('','end',iid=str(row['id']),values=(row['original_name'],round(row['byte_count']/1024,1),row['created_at']))
        @error
        def show(event=None):
            row=get_photo(self.db,ident,selected_photo())
            if row['kind'] not in ('png','gif'):
                preview.configure(image='',text='Для просмотра JPEG/BMP нажмите «Сохранить фото…» и откройте файл.');preview.image=None;return
            # Без декодирования чрезмерно больших изображений в графическом интерфейсе.
            data=row['content']
            if row['kind']=='png' and len(data)>=24:
                width=int.from_bytes(data[16:20],'big');height=int.from_bytes(data[20:24],'big')
            elif row['kind']=='gif' and len(data)>=10:
                width=int.from_bytes(data[6:8],'little');height=int.from_bytes(data[8:10],'little')
            else:raise ValueError('Повреждённый заголовок изображения')
            if width*height>24000000:raise ValueError('Изображение слишком большое для предпросмотра; сохраните его в файл')
            try:image=tk.PhotoImage(data=data,format=row['kind'])
            except tk.TclError:raise ValueError('Не удалось декодировать изображение; сохраните и проверьте файл отдельно')
            factor=max(1,(image.width()+799)//800,(image.height()+239)//240)
            image=image.subsample(factor,factor);preview.configure(image=image,text='');preview.image=image
        @error
        def add():
            check_database()
            source=filedialog.askopenfilename(parent=win,title='Добавить фотографию',filetypes=[('Изображения','*.png *.jpg *.jpeg *.gif *.bmp'),('Все файлы','*')])
            if source:add_photo(self.db,ident,source);load()
        @error
        def export():
            photo_id=selected_photo();row=get_photo(self.db,ident,photo_id)
            target=filedialog.asksaveasfilename(parent=win,title='Сохранить в НОВЫЙ файл',initialfile='photo_'+str(photo_id)+'.'+row['kind'],defaultextension='.'+row['kind'])
            if target:
                export_photo(self.db,ident,photo_id,target)
                messagebox.showinfo('Фото','Файл сохранён',parent=win)
        @error
        def remove():
            photo_id=selected_photo()
            if messagebox.askyesno('Удаление','Удалить фото из заказа? Сначала сохраните копию, если она нужна.',parent=win):
                remove_photo(self.db,ident,photo_id);load()
        buttons=ttk.Frame(win);buttons.pack(fill='x',padx=10,pady=10)
        for title,action in [('Добавить фото…',add),('Предпросмотр',show),('Сохранить фото…',export),('Удалить фото',remove)]:
            ttk.Button(buttons,text=title,command=action).pack(side='left',padx=4)
        load()

    @error
    def order_parts(self):
        ident=self.selected('Catalog')
        if not ident:return
        win=tk.Toplevel(self);win.title('Запчасти заказа №'+str(ident));win.geometry('850x420')
        tree=ttk.Treeview(win,columns=('name','qty','price'),show='headings')
        for c,n in [('name','Наименование'),('qty','Количество'),('price','Цена при установке')]:tree.heading(c,text=n)
        tree.pack(fill='both',expand=True)
        def load():
            tree.delete(*tree.get_children())
            for r in self.db.parts(ident):tree.insert('','end',iid=str(r['id']),values=(r['Naimenovanie'],r['countOfZIP'],r['priceOfZIP']))
        @error
        def use():
            pid=simpledialog.askinteger('Запчасть','Введите номер позиции со вкладки «Склад»:',parent=win,minvalue=1)
            if pid is None:return
            qty=simpledialog.askstring('Количество','Сколько установить?',parent=win,initialvalue='1')
            if qty is None:return
            self.db.use_part(ident,pid,qty);load();self.refresh()
        @error
        def undo():
            ids=tree.selection()
            if ids and messagebox.askyesno('Возврат','Вернуть эту установку целиком на склад?',parent=win):
                self.db.return_part(int(ids[0]));load();self.refresh()
        ttk.Button(win,text='Установить запчасть',command=use).pack(side='left',padx=8,pady=10)
        ttk.Button(win,text='Вернуть выбранную установку',command=undo).pack(side='left',padx=8,pady=10);load()

    @error
    def order_history(self):
        ident=self.selected('Catalog')
        if not ident:return
        win=tk.Toplevel(self);win.title('История заказа №'+str(ident));win.geometry('850x550')
        from tkinter.scrolledtext import ScrolledText
        text=ScrolledText(win,wrap='word');text.pack(fill='both',expand=True)
        for row in self.db.states(ident):text.insert('end',str(row['date'])+' — '+str(row['State'])+'\n')
        text.insert('end','\nЖУРНАЛ ОПЕРАЦИЙ\n\n')
        for r in self.db.history(ident):text.insert('end',f"{r['DATA']} | {r['WHO']} | {r['WHAT']}\n{r['FULLWHAT']}\n\n")
        text.config(state='disabled')

    @error
    def export(self,table):
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if not path:return
        _,q,st=self.views[table];rows=self.db.rows(table,q.get(),st.get(),archived=(table=='Catalog' and self.show_archive.get()));cols=['id']+self.db.columns(table)
        with open(path,'w',newline='',encoding='utf-8-sig') as f:
            writer=csv.DictWriter(f,fieldnames=cols,delimiter=';');writer.writeheader();writer.writerows(rows)
        messagebox.showinfo('Экспорт',f'Экспортировано записей: {len(rows)}')

    @error
    def company_settings(self):
        win=tk.Toplevel(self);win.title('Реквизиты и тексты актов');win.geometry('760x670')
        ttk.Label(win,text='Поля сохраняются локально. HTML не исполняется. Проверьте тексты условий перед использованием.',wraplength=700).pack(padx=12,pady=10)
        frame=ttk.Frame(win);frame.pack(fill='both',expand=True,padx=12)
        fields={}
        labels={'firm_name':'Название сервисного центра','firm_phone':'Телефон',
                'company_info':'Адрес и дополнительные сведения','legal_info':'Юридические реквизиты',
                'intake_terms':'Условия приёма','release_terms':'Условия выдачи','currency':'Обозначение валюты'}
        for i,(key,label) in enumerate(labels.items()):
            ttk.Label(frame,text=label).grid(row=i,column=0,sticky='nw',pady=5)
            widget=tk.Text(frame,height=5 if key.endswith('_terms') else 2,width=62,wrap='word')
            widget.grid(row=i,column=1,sticky='ew',padx=8,pady=4)
            widget.insert('1.0',str(self.settings.get(key,DEFAULTS[key])));fields[key]=widget
        frame.columnconfigure(1,weight=1)
        @error
        def save():
            values={k:w.get('1.0','end-1c').strip() for k,w in fields.items()}
            if not values['firm_name']:raise ValueError('Укажите название сервисного центра')
            updated=dict(self.settings);updated.update(values);save_config(self.home,updated)
            self.settings=updated;win.destroy()
        ttk.Button(win,text='Сохранить',command=save).pack(pady=10)

    @error
    def print_act(self):
        ident=self.selected('Catalog')
        if not ident:return
        if not self.settings.get('firm_name'):
            messagebox.showinfo('Реквизиты','Сначала заполните «База данных → Реквизиты и тексты актов».')
            self.company_settings();return
        win=tk.Toplevel(self);win.title('Печать актов');win.geometry('420x250')
        for kind,title in KINDS.items():
            @error
            def generate(kind=kind):
                content=render_act(self.db,ident,kind,self.settings)
                directory=self.home/'print';directory.mkdir(exist_ok=True)
                path=directory/(kind+'_'+str(ident)+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.html')
                path.write_text(content,encoding='utf-8');webbrowser.open(path.resolve().as_uri())
                win.destroy()
            ttk.Button(win,text=title,command=generate).pack(fill='x',padx=20,pady=7)

    @error
    def print_order(self):
        ident=self.selected('Catalog')
        if not ident:return
        row=self.db.get('Catalog',ident);directory=self.home/'print';directory.mkdir(exist_ok=True);path=directory/f'order_{ident}.html'
        esc=lambda x:html.escape(str(x or ''))
        lines=''.join('<tr><th>'+esc(LABELS.get(k,k))+'</th><td>'+esc(v)+'</td></tr>' for k,v in row.items() if v and k not in ('Image_key','Deleted'))
        path.write_text('<!doctype html><html lang="ru"><meta charset="utf-8"><title>Карточка заказа</title><style>body{font:15px Arial;margin:35px}table{border-collapse:collapse;width:100%}th,td{border:1px solid #aaa;padding:8px;text-align:left}th{width:35%}@media print{button{display:none}}</style><h1>Карточка заказа №'+str(ident)+'</h1><p>Информационная карточка, не оригинальный акт.</p><table>'+lines+'</table><p>Клиент ____________ Мастер ____________</p><button onclick="window.print()">Печать</button></html>',encoding='utf-8')
        webbrowser.open(path.as_uri())

    @error
    def backup(self):
        path=filedialog.asksaveasfilename(initialfile='backup_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.sqlite',defaultextension='.sqlite')
        if path:self.db.backup(path);messagebox.showinfo('Копия','Резервная копия сохранена')

    @error
    def import_db(self):
        source=filedialog.askopenfilename(title='Выберите старую baza.sqlite',filetypes=[('SQLite','*.sqlite *.db *.sqlite3'),('Все','*')])
        if not source:return
        if not messagebox.askyesno('Импорт','Будет создана отдельная копия. Оригинал не изменяется. Продолжить?'):return
        target=self.home/('import_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.sqlite')
        Database.import_copy(source,target);new=Database(target)
        updated=dict(self.settings,active_database=str(target.resolve()))
        try:save_config(self.home,updated)
        except Exception:
            new.close();raise
        self.db.close();self.db=new;self.settings=updated;self.refresh()
        messagebox.showinfo('Импорт','Открыта рабочая копия базы. Она будет автоматически открыта при следующем запуске. Оригинал не изменён.')

    def about(self):messagebox.showinfo('О программе','Промежуточный перенос MyWork2 на Python.\nTkinter + SQLite.\nЭтап 5: штрихкоды Code 128, фотографии и архив.\nНет авторизации, SMS и отслеживания отправлений.\nНе используйте как полную замену без проверки на копии данных.')
    @error
    def print_label(self):
        ident=self.selected('Catalog')
        if not ident:return
        content=render_label(self.db,ident)
        directory=self.home/'print';directory.mkdir(exist_ok=True)
        path=directory/('label_'+str(ident)+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.html')
        path.write_text(content,encoding='utf-8')
        webbrowser.open(path.resolve().as_uri())
        self.refresh()

    @error
    def scan_order(self):
        win=tk.Toplevel(self);win.title('Поиск по штрихкоду');win.geometry('540x180');win.transient(self)
        ttk.Label(win,text='Отсканируйте код или введите его вручную и нажмите Enter.').pack(padx=12,pady=12)
        entry=ttk.Entry(win,width=52);entry.pack(padx=12,pady=6);entry.focus_set()
        @error
        def lookup(event=None):
            row=find_order(self.db,entry.get())
            self.show_archive.set(str(row.get('Deleted') or '') in ('1','True','true'))
            tree,q,st=self.views['Catalog'];q.set('');st.set('');self.refresh()
            self.tabs.select(0);key=str(row['id']);tree.selection_set(key);tree.focus(key);tree.see(key)
            win.destroy()
            messagebox.showinfo('Заказ найден','Выбран заказ №'+key+('. Заказ находится в архиве.' if self.show_archive.get() else ''))
        entry.bind('<Return>',lookup)
        ttk.Button(win,text='Найти заказ',command=lookup).pack(pady=8)
        win.bind('<Escape>',lambda e:win.destroy())

    def quit_app(self):self.db.close();self.destroy()

if __name__=='__main__':
    try:App().mainloop()
    except Exception as exc:
        print('Ошибка запуска:',exc,file=sys.stderr)
        try:messagebox.showerror('Ошибка запуска',str(exc))
        except Exception:pass
        sys.exit(1)
