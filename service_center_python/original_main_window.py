"""Screenshot-based main window. Reuses App operations and storage unchanged."""
import tkinter as tk
from tkinter import ttk, messagebox
from main import App, COLUMNS, LABELS, STATUSES, error
from order_editor import OrderEditor
from original_ui_model import ORDER_COLUMNS, STATUS_GROUPS, text, filter_orders, overdue_diagnostics


class OriginalUIApp(App):
    def __init__(self):
        self._pending = None
        self._sort_key = None
        self._reverse = False
        self._last_order = None
        super().__init__()
        self.title('MyWork 2 Ремонт электротранспорта — Python')
        self.geometry('1500x850')
        self.minsize(1050, 600)
        self.path_label.pack_forget()
        self.tabs.pack_configure(padx=0, pady=0)
        style = ttk.Style(self)
        style.layout('Original.TNotebook.Tab', [])
        style.configure('Original.TNotebook', borderwidth=0, tabmargins=0)
        style.configure('Original.Treeview', rowheight=20, font=('Segoe UI', 9))
        style.configure('Original.Treeview.Heading', font=('Segoe UI', 9))
        style.map('Original.Treeview', background=[('selected', '#0078d7')],
                  foreground=[('selected', 'white')])
        self.tabs.configure(style='Original.TNotebook')
        self.footer.configure(padding=(3, 2))
        for index in (1, 2):
            frame = self.nametowidget(self.tabs.tabs()[index])
            first = frame.winfo_children()[0]
            nav = ttk.Frame(frame)
            nav.pack(fill='x', before=first)
            ttk.Button(nav, text='← Заказы', command=lambda: self.tabs.select(0)).pack(side='left')
        self.tree.bind('<<TreeviewSelect>>', lambda event: self.update_footer())
        self.refresh()

    def make_tab(self, table, title):
        if table != 'Catalog':
            return super().make_tab(table, title)
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        self.name_query = tk.StringVar()
        self.exact_status = tk.StringVar()
        self.group = tk.StringVar(value='Текущие')
        self.ready = tk.BooleanVar(value=False)
        self.full_query = tk.StringVar()
        self.count = 0
        top = ttk.Frame(frame)
        top.pack(fill='x')
        self.button(top, '＋ Добавить', lambda: self.edit('Catalog'))
        ttk.Label(top, text='ФИО:').pack(side='left', padx=(5, 3))
        entry = tk.Entry(top, textvariable=self.name_query, width=21,
                         background='#ffffe5', borderwidth=1)
        entry.pack(side='left', padx=(0, 6), pady=2)
        entry.bind('<Return>', lambda event: self.refresh())
        self.button(top, 'Сброс поиска', self.reset_search)
        self.button(top, 'Расширенный', self.advanced_search)
        self.button(top, 'Штрихкод', self.scan_order)
        self.button(top, 'Настройки', self.ui_settings)
        ttk.Checkbutton(top, text='Готово', variable=self.ready,
                        command=self.refresh).pack(side='left', padx=3)
        self.status_combo = ttk.Combobox(top, textvariable=self.exact_status,
                                        values=[''] + STATUSES, width=17, state='readonly')
        self.status_combo.pack(side='left', padx=3)
        self.status_combo.bind('<<ComboboxSelected>>', lambda event: self.refresh())
        self.button(top, 'Склад', lambda: self.tabs.select(1))
        self.button(top, 'Клиенты', lambda: self.tabs.select(2))
        bar = ttk.Frame(frame)
        bar.pack(fill='x')
        for label, aliases in STATUS_GROUPS:
            ttk.Radiobutton(bar, text=label, value=label, variable=self.group,
                            command=self.refresh, style='Toolbutton').pack(side='left', padx=1)
        box = ttk.Frame(frame)
        box.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(box, columns=[c[0] for c in ORDER_COLUMNS],
                                show='headings', selectmode='browse', style='Original.Treeview')
        for key, label, width in ORDER_COLUMNS:
            self.tree.heading(key, text=label, command=lambda key=key: self.sort_by(key))
            self.tree.column(key, width=width, minwidth=35, stretch=False, anchor='w')
        self.tree.tag_configure('overdue', background='#80ff00', foreground='black')
        self.tree.tag_configure('odd', background='#f4f4f4')
        sy = ttk.Scrollbar(box, orient='vertical', command=self.tree.yview)
        sx = ttk.Scrollbar(box, orient='horizontal', command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tree.grid(row=0, column=0, sticky='nsew')
        sy.grid(row=0, column=1, sticky='ns')
        sx.grid(row=1, column=0, sticky='ew')
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        self.views[table] = (self.tree, self.name_query, self.exact_status)
        self.name_query.trace_add('write', self.schedule_refresh)
        self.tree.bind('<Double-1>', self.open_row)
        self.tree.bind('<Return>', lambda event: self.edit_selected())
        self.tree.bind('<Button-3>', self.context_menu)
        self.order_menu = tk.Menu(self, tearoff=False)
        for label, command in (
            ('Изменить заказ', self.edit_selected), ('Запчасти заказа', self.order_parts),
            ('Фотографии', self.order_photos), ('История', self.order_history),
            ('Печать актов…', self.print_act), ('Печатная карточка', self.print_order),
            ('Этикетка', self.print_label), ('В архив', self.archive),
            ('Восстановить из архива', self.restore_order),
            ('Экспорт CSV…', lambda: self.export('Catalog')),
        ):
            self.order_menu.add_command(label=label, command=command)

    @staticmethod
    def button(parent, label, command):
        button = ttk.Button(parent, text=label, command=command, padding=(4, 1))
        button.pack(side='left', padx=1, pady=1)
        return button

    def schedule_refresh(self, *args):
        if self._pending is not None:
            self.after_cancel(self._pending)
        self._pending = self.after(180, self.refresh)

    @error
    def refresh(self):
        if self._pending is not None:
            self.after_cancel(self._pending)
            self._pending = None
        for table, (tree, query, status) in self.views.items():
            selected = tree.selection()
            y, x = tree.yview()[0], tree.xview()[0]
            if table == 'Catalog':
                all_rows = self.db.rows(table, self.full_query.get(), '',
                                        archived=self.show_archive.get())
                rows = filter_orders(all_rows, query.get(), self.group.get(), status.get(), self.ready.get())
                if self._sort_key:
                    key = self._sort_key
                    rows.sort(key=(lambda row: int(row['id'])) if key == 'id' else
                              (lambda row: text(row.get(key)).casefold()), reverse=self._reverse)
                columns = [c[0] for c in ORDER_COLUMNS]
                self.count = len(rows)
                actual = {text(row.get('Status_remonta')) for row in all_rows} | set(STATUSES)
                actual.update(v for label, group in STATUS_GROUPS for v in (group or ()))
                self.status_combo.configure(values=[''] + sorted(v for v in actual if v))
            else:
                rows = self.db.rows(table, query.get(), status.get())
                columns = COLUMNS[table]
            tree.delete(*tree.get_children())
            for index, row in enumerate(rows):
                tags = ()
                if table == 'Catalog':
                    if self.settings.get('original_ui_highlight', True) and overdue_diagnostics(row, self.highlight_days()):
                        tags = ('overdue',)
                    elif self.settings.get('original_ui_stripes', True) and index % 2:
                        tags = ('odd',)
                tree.insert('', 'end', iid=str(row['id']), values=[text(row.get(c)) for c in columns], tags=tags)
            for ident in selected:
                if tree.exists(ident):
                    tree.selection_set(ident)
                    tree.focus(ident)
            tree.xview_moveto(x)
            tree.yview_moveto(y)
        self.path_label.configure(text='Рабочая база: ' + str(self.db.path))
        self.update_footer()

    def highlight_days(self):
        try:
            return max(1, int(self.settings.get('original_ui_days', 7)))
        except (TypeError, ValueError):
            return 7

    def update_footer(self):
        if not hasattr(self, 'footer'):
            return
        selected = self.tree.selection()
        ident = selected[0] if selected else self._last_order
        note = ('Открыт заказ номер: ' + str(ident) + ' | ') if ident is not None else ''
        if self.show_archive.get():
            note += 'Архив | '
        if self.full_query.get():
            note += 'Расширенный поиск включён | '
        self.footer.configure(text=note + 'Найдено записей: ' + str(self.count))

    def sort_by(self, key):
        self._reverse = not self._reverse if self._sort_key == key else False
        self._sort_key = key
        self.refresh()

    def reset_search(self):
        self.name_query.set('')
        self.exact_status.set('')
        self.full_query.set('')
        self.group.set('Текущие')
        self.ready.set(False)
        self.refresh()

    def open_row(self, event):
        if self.tree.identify_region(event.x, event.y) not in ('cell', 'tree'):
            return
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.selection_set(row)
            self.edit('Catalog', int(row))

    def edit_selected(self):
        selected = self.tree.selection()
        if selected:
            self.edit('Catalog', int(selected[0]))
        else:
            messagebox.showinfo('Выбор', 'Сначала выберите заказ', parent=self)

    def context_menu(self, event):
        row = self.tree.identify_row(event.y)
        if not row:
            return
        self.tree.selection_set(row)
        self.tree.focus(row)
        try:
            self.order_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.order_menu.grab_release()

    @error
    def edit(self, table, ident=None):
        if table != 'Catalog':
            return super().edit(table, ident)
        if ident is not None:
            self._last_order = ident
        self.update_footer()
        return OrderEditor(self, ident, LABELS, STATUSES)

    def advanced_search(self):
        win = tk.Toplevel(self)
        win.title('Расширенный поиск')
        win.transient(self)
        body = ttk.Frame(win, padding=12)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='Текст во всех полях заказа (совместно с фильтром ФИО):').pack(anchor='w')
        query = tk.StringVar(value=self.full_query.get())
        entry = ttk.Entry(body, textvariable=query, width=58)
        entry.pack(fill='x', pady=8)
        archive = tk.BooleanVar(value=self.show_archive.get())
        ttk.Checkbutton(body, text='Искать в архиве вместо активных заказов', variable=archive).pack(anchor='w')
        def apply():
            self.full_query.set(query.get())
            self.show_archive.set(archive.get())
            self.refresh()
            win.destroy()
        ttk.Button(body, text='Применить', command=apply).pack(anchor='e', pady=8)
        entry.bind('<Return>', lambda event: apply())
        entry.focus_set()

    @error
    def scan_order(self):
        # Base scanner refreshes before selecting a match. Remove visual filters first.
        self.reset_search()
        return super().scan_order()

    def ui_settings(self):
        from original_ui_settings import show_settings
        show_settings(self)
