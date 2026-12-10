"""Remember order column widths without modifying orders or database schema."""
from tkinter import messagebox

from configuration import save_config
from original_ui_model import ORDER_COLUMNS

_KEY = 'original_ui_column_widths'


def column_widths(settings, columns=ORDER_COLUMNS):
    """Return validated widths with per-column fallback to original defaults."""
    saved = settings.get(_KEY, {})
    if not isinstance(saved, dict):
        saved = {}
    result = {}
    for key, _label, default in columns:
        width = saved.get(key)
        if type(width) is not int or not 35 <= width <= 4000:
            width = default
        result[key] = width
    return result


def layout_update(settings, widths, columns=ORDER_COLUMNS):
    """Return a new config, preserving unrelated settings and validating input."""
    result = dict(settings)
    validated = {}
    for key, _label, _default in columns:
        width = widths.get(key)
        if type(width) is not int or not 35 <= width <= 4000:
            raise ValueError('Недопустимая ширина столбца: ' + key)
        validated[key] = width
    result[_KEY] = validated
    return result


def install_column_layout(app):
    """Restore widths and save completed separator drags. Install once."""
    if getattr(app, '_column_layout_installed', False):
        return
    tree = app.tree
    defaults = {key: width for key, _label, width in ORDER_COLUMNS}
    for key, width in column_widths(app.settings).items():
        tree.column(key, width=width)
    drag = {'active': False}

    def persist(widths):
        try:
            updated = layout_update(app.settings, widths)
            save_config(app.home, updated)
        except (ValueError, OSError) as exc:
            messagebox.showerror('Ширина столбцов не сохранена', str(exc), parent=app)
            return False
        app.settings = updated
        return True

    def press(event):
        drag['active'] = tree.identify_region(event.x, event.y) == 'separator'

    def release(event):
        active = drag['active']
        drag['active'] = False
        if active:
            widths = {key: int(tree.column(key, 'width')) for key in defaults}
            if widths != column_widths(app.settings):
                persist(widths)

    def reset():
        if persist(defaults):
            for key, width in defaults.items():
                tree.column(key, width=width)
            tree.event_generate('<Expose>')

    tree.bind('<ButtonPress-1>', press, add='+')
    tree.bind('<ButtonRelease-1>', release, add='+')
    app.order_menu.add_separator()
    app.order_menu.add_command(label='Сбросить ширину столбцов', command=reset)
    app._column_layout_installed = True
