"""Regression tests; GUI tests skip when no Tk display is available.
No claim of execution in the authoring environment.
"""
import tempfile
import unittest
from pathlib import Path
import tkinter as tk
from database import Database
from order_editor import OrderEditor, flag_value, preserved_flag, changed_values


class FlagTests(unittest.TestCase):
    def test_legacy_true(self):
        for value in ('1', 'True', 'true', 'ДА', 'yes'):
            self.assertTrue(flag_value(value))

    def test_legacy_false(self):
        for value in (None, '', '0', 'False', 'false'):
            self.assertFalse(flag_value(value))

    def test_unchanged_representation_is_preserved(self):
        for raw in (None, '', '0', 'False', '1', 'True', 'unrecognized'):
            self.assertEqual(preserved_flag(raw, flag_value(raw)), '' if raw is None else raw)

    def test_toggle_has_explicit_value(self):
        self.assertEqual(preserved_flag('True', False), '0')
        self.assertEqual(preserved_flag('False', True), '1')


class EditorGuiTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest('Tk display unavailable: ' + str(exc))
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root.db = Database(Path(self.tmp.name) / 'gui.sqlite')
        self.addCleanup(self.root.db.close)
        self.root.refresh = lambda: None
        self.root.settings = {}
        self.root.home = Path(self.tmp.name)

    def open(self, ident=None):
        editor = OrderEditor(self.root, ident, {}, ['Принят', 'Диагностика'])
        self.root.update_idletasks()
        return editor

    def test_all_catalog_fields_are_retained(self):
        editor = self.open()
        self.assertEqual(set(editor.values()), set(self.root.db.columns('Catalog')) - {'Deleted'})

    def test_new_form_is_initially_clean(self):
        editor = self.open()
        self.assertFalse(editor.dirty())
        self.assertEqual(editor.values()['Predoplata'], '0')
        self.assertEqual(editor.values()['Status_remonta'], 'Принят')

    def test_existing_nulls_and_legacy_flag_are_not_rewritten(self):
        ident = self.root.db.save('Catalog', {'surname': 'Иван', 'wait_zakaz': 'True'})
        editor = self.open(ident)
        self.assertFalse(editor.dirty())
        self.assertEqual(changed_values(editor.original, editor.values()), {})
        self.assertTrue(editor.wait.get())

    def test_contact_fields_share_one_variable(self):
        editor = self.open()
        variable = editor.variables['surname']
        variable.set('Пётр')
        self.assertEqual(editor.values()['surname'], 'Пётр')
        self.assertTrue(editor.dirty())
        # Both record and client entries are bound to this same Tcl variable.
        entries = []
        def walk(widget):
            for child in widget.winfo_children():
                if child.winfo_class() == 'TEntry' and str(child.cget('textvariable')) == str(variable):
                    entries.append(child)
                walk(child)
        walk(editor)
        self.assertEqual(len(entries), 2)

    def test_new_save_assigns_identity_and_creates_history(self):
        editor = self.open()
        editor.variables['surname'].set('Новый клиент')
        ident = editor.persist()
        self.assertEqual(editor.ident, ident)
        self.assertFalse(editor.dirty())
        self.assertEqual(self.root.db.states(ident)[0]['State'], 'Принят')

    def test_unedited_external_cost_is_preserved_and_reloaded(self):
        ident = self.root.db.save('Catalog', {'surname': 'Иван', 'Zatrati': '100'})
        editor = self.open(ident)
        self.root.db.save('Catalog', {'Zatrati': '200'}, ident)
        editor.variables['surname'].set('Пётр')
        editor.persist()
        self.assertEqual(self.root.db.get('Catalog', ident)['Zatrati'], '200')
        self.assertEqual(editor.values()['Zatrati'], '200')

    def test_edited_external_field_conflicts(self):
        ident = self.root.db.save('Catalog', {'surname': 'Иван'})
        editor = self.open(ident)
        self.root.db.save('Catalog', {'surname': 'Анна'}, ident)
        editor.variables['surname'].set('Пётр')
        with self.assertRaises(ValueError):
            editor.persist()
        self.assertEqual(self.root.db.get('Catalog', ident)['surname'], 'Анна')

    def test_archived_order_cannot_be_saved(self):
        ident = self.root.db.save('Catalog', {'surname': 'Иван'})
        editor = self.open(ident)
        self.root.db.archive(ident)
        editor.variables['surname'].set('Пётр')
        with self.assertRaises(ValueError):
            editor.persist()
        self.assertEqual(self.root.db.get('Catalog', ident)['surname'], 'Иван')

    def test_wait_toggle_persists(self):
        ident = self.root.db.save('Catalog', {'wait_zakaz': 'False'})
        editor = self.open(ident)
        editor.wait.set(True)
        editor.persist()
        self.assertEqual(self.root.db.get('Catalog', ident)['wait_zakaz'], '1')
        self.assertFalse(editor.dirty())

    def test_money_normalization_is_reloaded(self):
        editor = self.open()
        editor.variables['Predoplata'].set('10,50')
        editor.persist()
        self.assertEqual(editor.values()['Predoplata'], '10.50')
        self.assertFalse(editor.dirty())


if __name__ == '__main__':
    unittest.main()
