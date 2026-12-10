"""Run: python -m unittest test_original_ui_widgets -v"""
import unittest
import tkinter as tk
from original_ui_widgets import (
    ScreenshotTreeview, configure_styles, toolbar_button, status_button, _grid_lines,
)


class GridGeometryTests(unittest.TestCase):
    def test_unscrolled(self):
        self.assertEqual(_grid_lines([60, 80, 152], 0, 200), [0, 60, 140])

    def test_scroll_and_clipping(self):
        self.assertEqual(_grid_lines([60, 80, 152], 90, 200), [50])

    def test_edge_included(self):
        self.assertEqual(_grid_lines([60, 80], 0, 140), [0, 60, 140])

    def test_empty_columns(self):
        self.assertEqual(_grid_lines([], 0, 200), [0])


class ScreenshotTreeviewTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest('Tk display unavailable: ' + str(exc))
        self.addCleanup(self.root.destroy)
        self.root.geometry('360x240')
        configure_styles(self.root)
        self.tree = ScreenshotTreeview(self.root, columns=('id', 'name'),
                                       show='headings', style='Original.Treeview')
        for key in ('id', 'name'):
            self.tree.heading(key, text=key)
            self.tree.column(key, width=260, stretch=False)
        self.tree.pack(fill='both', expand=True)
        self.root.update()

    def test_grid_does_not_create_orders(self):
        self.assertEqual(self.tree.get_children(), ())
        self.assertTrue(self.tree._empty_grid.winfo_ismapped())
        self.assertTrue(self.tree._empty_grid.find_all())

    def test_grid_starts_below_last_record(self):
        self.tree.insert('', 'end', iid='7', values=('7', 'Заказ'))
        self.root.update()
        x, y, width, height = self.tree.bbox('7')
        self.assertEqual(self.tree._empty_grid.winfo_y(), y + height)
        self.assertEqual(self.tree.get_children(), ('7',))
        self.tree.selection_set('7')
        self.assertEqual(self.tree.selection(), ('7',))

    def test_full_viewport_hides_canvas(self):
        for ident in range(40):
            self.tree.insert('', 'end', iid=str(ident), values=(ident, 'Заказ'))
        self.root.update()
        self.assertFalse(self.tree._empty_grid.winfo_ismapped())
        self.tree.yview_moveto(1)
        self.root.update()
        self.assertEqual(len(self.tree.get_children()), 40)

    def test_grid_tracks_horizontal_scroll(self):
        self.tree.xview_moveto(0.2)
        self.root.update()
        canvas = self.tree._empty_grid
        positions = [canvas.coords(item)[0] for item in canvas.find_all()
                     if canvas.coords(item)[0] == canvas.coords(item)[2]]
        expected = _grid_lines([260, 260], round(self.tree.xview()[0] * 520),
                               self.tree.winfo_width())
        self.assertEqual(positions, expected)

    def test_delete_restores_empty_grid(self):
        self.tree.insert('', 'end', iid='7', values=('7', 'Заказ'))
        self.tree.delete('7')
        self.root.update()
        self.assertEqual(self.tree.get_children(), ())
        self.assertTrue(self.tree._empty_grid.winfo_ismapped())

    def test_toolbar_commands_and_status_variable(self):
        frame = tk.Frame(self.root)
        calls = []
        button = toolbar_button(frame, 'Добавить', lambda: calls.append('add'))
        button.invoke()
        variable = tk.StringVar(self.root, value='Текущие')
        status = status_button(frame, 'Диагностика', variable, lambda: calls.append('status'))
        status.invoke()
        self.assertEqual(variable.get(), 'Диагностика')
        self.assertEqual(calls, ['add', 'status'])


if __name__ == '__main__':
    unittest.main()
