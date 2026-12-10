"""Opt-in launcher: python main_original_ui.py. Existing main.py is unchanged."""
from main import App, LABELS, STATUSES, error
from order_editor import OrderEditor


class OriginalUIApp(App):
    @error
    def edit(self, table, ident=None):
        if table != 'Catalog':
            return super().edit(table, ident)
        # Do not turn an unsuccessful Edit command into a new order.
        if ident is None:
            widget = self.focus_get()
            if widget is self.views['Catalog'][0]:
                return
            if widget is not None:
                try:
                    if widget.cget('text') == 'Изменить':
                        return
                except Exception:
                    pass
        return OrderEditor(self, ident, LABELS, STATUSES)


if __name__ == '__main__':
    OriginalUIApp().mainloop()
