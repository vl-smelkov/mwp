"""Headless tests: python -m unittest test_original_ui_preferences -v."""
import unittest
from original_ui_preferences import appearance_update


class AppearanceTests(unittest.TestCase):
    def update(self, settings=None, **kwargs):
        options = dict(highlight=True, stripes=False, days='14')
        options.update(kwargs)
        return appearance_update(settings if settings is not None else {}, **options)

    def test_preserves_unrelated_settings_without_mutating_input(self):
        original = {'firm_name': 'Мастерская', 'active_database': '/tmp/work.sqlite',
                    'original_ui_days': 7, 'unknown_future_setting': 42}
        result = self.update(original)
        self.assertEqual(original['original_ui_days'], 7)
        self.assertIsNot(result, original)
        for key in ('firm_name', 'active_database', 'unknown_future_setting'):
            self.assertEqual(result[key], original[key])
        self.assertEqual(result['original_ui_days'], 14)
        self.assertIs(result['original_ui_stripes'], False)

    def test_accepts_limits_and_integer_values(self):
        for value in (1, '1', 3650, '3650', ' 7 '):
            with self.subTest(value=value):
                self.assertEqual(self.update(days=value)['original_ui_days'], int(value))

    def test_rejects_invalid_days(self):
        for value in ('', 'abc', '1.5', 1.5, 0, -1, 3651, True, None, [], {}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.update(days=value)

    def test_rejects_non_boolean_switches(self):
        for key in ('highlight', 'stripes'):
            for value in (0, 1, 'false', None):
                with self.subTest(key=key, value=value):
                    with self.assertRaises(ValueError):
                        self.update(**{key: value})


if __name__ == '__main__':
    unittest.main()
