"""Visual widgets for the screenshot UI; no storage or order logic."""
import tkinter as tk
from tkinter import ttk

ROW_HEIGHT = 20


def configure_styles(root):
    style = ttk.Style(root)
    style.layout('Original.TNotebook.Tab', [])
    style.configure('Original.TNotebook', borderwidth=0, tabmargins=0)
    style.configure('Original.Treeview', rowheight=ROW_HEIGHT, font=('Segoe UI', 9),
                    background='white', fieldbackground='white', borderwidth=0)
    style.configure('Original.Treeview.Heading', font=('Segoe UI', 9), padding=(3, 1))
    style.map('Original.Treeview', background=[('selected', '#0078d7')],
              foreground=[('selected', 'white')])
    style.configure('Original.Toolbutton', font=('Segoe UI', 9), padding=(3, 1),
                    width=0, relief='flat')
    style.configure('Original.Status.Toolbutton', font=('Segoe UI', 9),
                    padding=(3, 1), width=0)


def _icon(parent, name):
    root = parent.winfo_toplevel()
    if not hasattr(root, '_original_icons'):
        root._original_icons = {}
    if name in root._original_icons:
        return root._original_icons[name]
    image = tk.PhotoImage(master=root, width=18, height=18)

    def rect(x, y, w, h, color):
        image.put(color, to=(x, y, x + w, y + h))

    if name == 'add':
        rect(7, 1, 5, 16, '#75b930')
        rect(1, 7, 16, 5, '#75b930')
        rect(8, 2, 2, 13, '#9bd34a')
    elif name in ('search', 'diagnosis'):
        rect(4, 1, 9, 2, '#657b81')
        rect(2, 3, 2, 9, '#657b81')
        rect(13, 3, 2, 9, '#657b81')
        rect(4, 12, 9, 2, '#657b81')
        rect(4, 3, 9, 9, '#d0eff3')
        for n in range(5):
            rect(1 + n, 16 - n, 2, 2, '#66777b')
    elif name in ('client', 'agree'):
        rect(7, 1, 5, 5, '#d2ad82')
        rect(5, 7, 9, 8, '#4f879d')
        rect(2, 4, 4, 4, '#e4bb8c')
        rect(1, 9, 4, 7, '#789dab')
        if name == 'agree':
            rect(12, 11, 5, 5, '#64b734')
    elif name in ('stock', 'issued', 'warranty'):
        rect(2, 5, 13, 10, '#b89c5b')
        rect(3, 3, 11, 3, '#d2bd89')
        rect(8, 4, 2, 11, '#ecdfbc')
        if name != 'stock':
            rect(0, 8, 7, 3, '#4c9851')
            rect(0 if name == 'warranty' else 5, 6, 2, 7, '#4c9851')
    elif name in ('ready', 'agreed'):
        color = '#65b83b' if name == 'ready' else '#43a6be'
        rect(3, 2, 12, 14, color)
        rect(1, 5, 16, 8, color)
        rect(4, 8, 3, 3, 'white')
        rect(7, 10, 3, 3, 'white')
        rect(10, 7, 3, 3, 'white')
        rect(12, 5, 2, 3, 'white')
    elif name == 'parts':
        rect(2, 5, 13, 11, '#418b3d')
        rect(6, 1, 5, 15, '#579e41')
        rect(0, 8, 17, 5, '#579e41')
    elif name == 'settings':
        rect(6, 0, 6, 18, '#8a9295')
        rect(0, 6, 18, 6, '#8a9295')
        rect(3, 3, 12, 12, '#8a9295')
        rect(6, 6, 6, 6, '#e9edef')
        rect(8, 8, 2, 2, '#8a9295')
    elif name == 'reset':
        rect(3, 4, 12, 3, '#7b8585')
        rect(2, 5, 3, 9, '#7b8585')
        rect(4, 13, 10, 3, '#7b8585')
        rect(12, 10, 3, 5, '#7b8585')
        rect(2, 1, 3, 7, '#7b8585')
        rect(1, 6, 8, 2, '#7b8585')
    elif name == 'work':
        rect(8, 2, 4, 12, '#6d7477')
        rect(5, 1, 3, 5, '#6d7477')
        rect(12, 1, 3, 5, '#6d7477')
        rect(6, 12, 4, 5, '#6d7477')
    else:
        rect(3, 1, 12, 16, '#8d999c')
        rect(4, 2, 10, 14, '#e4f1ed')
        for y in (5, 8, 11):
            rect(6, y, 6, 1, '#70a4ac')
    root._original_icons[name] = image
    return image


_ICONS = {
    'Добавить': 'add', 'Сброс поиска': 'reset', 'Расширенный': 'search',
    'Штрихкод': 'document', 'Настройки': 'settings', 'Склад': 'stock',
    'Клиенты': 'client', 'Текущие': 'document', 'Диагностика': 'diagnosis',
    'Согласование с клиентом': 'agree', 'Согласовано': 'agreed',
    'Принят в работу': 'work', 'Ждёт запчасть': 'parts', 'Готов': 'ready',
    'Принят по гарантии': 'warranty', 'Выдан': 'issued',
}


def toolbar_button(parent, label, command):
    label = label.removeprefix('＋ ').strip()
    widget = ttk.Button(parent, text=label, command=command, width=0,
                        image=_icon(parent, _ICONS.get(label, 'document')),
                        compound='left', style='Original.Toolbutton')
    widget.pack(side='left', padx=0, pady=0)
    return widget


def status_button(parent, label, variable, command):
    widget = ttk.Radiobutton(parent, text=label, value=label, variable=variable,
                             command=command, image=_icon(parent, _ICONS[label]),
                             compound='left', style='Original.Status.Toolbutton')
    widget.pack(side='left', padx=0, pady=0)
    return widget


def _grid_lines(widths, offset, viewport):
    """Visible borders, including the left edge when not scrolled."""
    position = -offset
    result = []
    if 0 <= position <= viewport:
        result.append(position)
    for width in widths:
        position += width
        if 0 <= position <= viewport:
            result.append(position)
    return result


class ScreenshotTreeview(ttk.Treeview):
    """Rule only empty space; real rows and selection remain native ttk.

    No fake order records are inserted. Canvas is below the last visible row.
    """
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self._grid_job = None
        self._empty_grid = tk.Canvas(self, background='white', borderwidth=0,
                                     highlightthickness=0, takefocus=False)
        for sequence in ('<Configure>', '<Map>', '<Expose>', '<ButtonRelease-1>',
                         '<B1-Motion>', '<MouseWheel>', '<Button-4>', '<Button-5>'):
            self.bind(sequence, self._schedule_grid, add='+')
        for sequence in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            self._empty_grid.bind(sequence, self._wheel)
        self._empty_grid.bind('<Button-1>', lambda event: self.focus_set())
        self.bind('<Destroy>', self._on_destroy, add='+')
        self._schedule_grid()

    def _wheel(self, event):
        if event.num in (4, 5):
            self.event_generate('<Button-%d>' % event.num, state=event.state)
        else:
            self.event_generate('<MouseWheel>', delta=event.delta, state=event.state)
        self._schedule_grid()
        return 'break'

    def _on_destroy(self, event):
        if event.widget is self and self._grid_job is not None:
            self.after_cancel(self._grid_job)
            self._grid_job = None

    def _schedule_grid(self, event=None):
        if self._grid_job is None:
            self._grid_job = self.after_idle(self._draw_grid)

    def insert(self, *args, **kwargs):
        result = super().insert(*args, **kwargs)
        self._schedule_grid()
        return result

    def delete(self, *items):
        super().delete(*items)
        self._schedule_grid()

    def xview(self, *args):
        result = super().xview(*args)
        if args:
            self._schedule_grid()
        return result

    def yview(self, *args):
        result = super().yview(*args)
        if args:
            self._schedule_grid()
        return result

    def xview_moveto(self, fraction):
        super().xview_moveto(fraction)
        self._schedule_grid()

    def yview_moveto(self, fraction):
        super().yview_moveto(fraction)
        self._schedule_grid()

    def _draw_grid(self):
        self._grid_job = None
        height, width = self.winfo_height(), self.winfo_width()
        if height < 2 or width < 2:
            self._empty_grid.place_forget()
            return
        children = self.get_children('')
        if children:
            bounds = self.bbox(children[-1])
            if not bounds:
                self._empty_grid.place_forget()
                return
            top = bounds[1] + bounds[3]
        else:
            heading_rows = [y for y in range(min(height, 100))
                            if self.identify_region(5, y) == 'heading']
            top = heading_rows[-1] + 1 if heading_rows else 24
        if top >= height:
            self._empty_grid.place_forget()
            return
        canvas = self._empty_grid
        canvas.place(x=0, y=top, width=width, height=height - top)
        canvas.delete('all')
        row_height = int(ttk.Style(self).lookup(self.cget('style'), 'rowheight') or ROW_HEIGHT)
        for y in range(0, height - top, max(1, row_height)):
            canvas.create_line(0, y, width, y, fill='#ededed')
        columns = self.cget('displaycolumns')
        if columns in ('#all', ('#all',)):
            columns = self.cget('columns')
        widths = [int(self.column(column, 'width')) for column in columns]
        offset = round(super().xview()[0] * sum(widths))
        for x in _grid_lines(widths, offset, width):
            canvas.create_line(x, 0, x, height - top, fill='#ededed')
