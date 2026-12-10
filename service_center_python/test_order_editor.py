"""Headless tests of form value handling; not a GUI validation."""
import unittest
from order_editor import display_value, changed_values, conflicting_fields


class OrderEditorValuesTests(unittest.TestCase):
    def test_zero_is_not_empty(self):
        self.assertEqual(display_value(0), '0')

    def test_none_is_empty(self):
        self.assertEqual(display_value(None), '')

    def test_unchanged_fields_are_omitted(self):
        self.assertEqual(changed_values({'Predoplata': 0, 'surname': 'Иван'},
                                        {'Predoplata': '0', 'surname': 'Иван'}), {})

    def test_only_edited_field_is_saved(self):
        self.assertEqual(changed_values({'Zatrati': '100', 'surname': 'Иван'},
                                        {'Zatrati': '100', 'surname': 'Пётр'}), {'surname': 'Пётр'})

    def test_new_order_contains_values(self):
        self.assertEqual(changed_values({}, {'Predoplata': '0'}, True), {'Predoplata': '0'})

    def test_concurrent_edit_is_detected(self):
        self.assertEqual(conflicting_fields({'surname': 'Иван'}, {'surname': 'Анна'},
                                            {'surname': 'Пётр'}), ['surname'])

    def test_concurrent_unedited_cost_does_not_conflict(self):
        self.assertEqual(conflicting_fields({'surname': 'Иван', 'Zatrati': '100'},
                                            {'surname': 'Иван', 'Zatrati': '200'},
                                            {'surname': 'Пётр'}), [])

    def test_same_result_does_not_conflict(self):
        self.assertEqual(conflicting_fields({'surname': 'Иван'}, {'surname': 'Пётр'},
                                            {'surname': 'Пётр'}), [])


if __name__ == '__main__':
    unittest.main()
