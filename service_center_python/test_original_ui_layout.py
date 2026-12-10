"""Config tests; no Tk root or database required."""
import unittest
from original_ui_layout import column_widths, layout_update

COLUMNS = (('id', 'Номер', 60), ('name', 'Клиент', 200))
KEY = 'original_ui_column_widths'


class ColumnLayoutTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(column_widths({}, COLUMNS), {'id': 60, 'name': 200})

    def test_known_columns_only(self):
        self.assertEqual(column_widths({KEY: {'id': 90, 'name': 350, 'old': 100}}, COLUMNS),
                         {'id': 90, 'name': 350})

    def test_invalid_container(self):
        for value in (None, [], 'bad', 42):
            with self.subTest(value=value):
                self.assertEqual(column_widths({KEY: value}, COLUMNS),
                                 {'id': 60, 'name': 200})

    def test_invalid_values_fall_back_per_column(self):
        for value in (True, False, 0, -1, 34, 4001, 100.5, '100', None):
            with self.subTest(value=value):
                self.assertEqual(column_widths({KEY: {'id': value, 'name': 300}}, COLUMNS),
                                 {'id': 60, 'name': 300})

    def test_limits(self):
        widths = {'id': 35, 'name': 4000}
        self.assertEqual(column_widths(layout_update({}, widths, COLUMNS), COLUMNS), widths)

    def test_preserves_config_without_mutation(self):
        original = {'firm_name': 'Мастерская', 'original_ui_days': 9,
                    'active_database': '/work/data.sqlite', KEY: {'id': 70}}
        result = layout_update(original, {'id': 80, 'name': 250}, COLUMNS)
        self.assertEqual(original[KEY], {'id': 70})
        for key in ('firm_name', 'original_ui_days', 'active_database'):
            self.assertEqual(result[key], original[key])
        self.assertEqual(result[KEY], {'id': 80, 'name': 250})

    def test_incomplete_update_rejected(self):
        with self.assertRaises(ValueError):
            layout_update({}, {'id': 80}, COLUMNS)

    def test_invalid_update_rejected(self):
        for value in (True, 34, 4001, '100', 80.0, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                layout_update({}, {'id': value, 'name': 200}, COLUMNS)

    def test_copies_widths(self):
        widths = {'id': 80, 'name': 250}
        result = layout_update({}, widths, COLUMNS)
        widths['id'] = 999
        self.assertEqual(result[KEY]['id'], 80)


if __name__ == '__main__':
    unittest.main()
