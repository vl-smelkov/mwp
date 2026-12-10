import unittest
from datetime import datetime
from original_ui_model import text, filter_orders, overdue_diagnostics, ORDER_COLUMNS


class OriginalUIModelTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {'id': 1, 'surname': 'Клиент А', 'Status_remonta': 'В работе'},
            {'id': 2, 'surname': 'Клиент Б', 'Status_remonta': 'Принят в работу'},
            {'id': 3, 'surname': 'КЛИЕНТ А', 'Status_remonta': 'Готово'},
            {'id': 4, 'surname': None, 'Status_remonta': 'Неизвестный статус'},
        ]

    def test_zero_visible(self):
        self.assertEqual(text(0), '0')
        self.assertEqual(text(None), '')

    def test_current_includes_unknown_status(self):
        self.assertEqual(len(filter_orders(self.rows)), 4)

    def test_alias_without_mutation(self):
        self.assertEqual([r['id'] for r in filter_orders(self.rows, group='Принят в работу')], [1, 2])
        self.assertEqual(self.rows[0]['Status_remonta'], 'В работе')

    def test_name_casefold(self):
        self.assertEqual([r['id'] for r in filter_orders(self.rows, surname=' клиент а ')], [1, 3])

    def test_ready_and_exact(self):
        self.assertEqual([r['id'] for r in filter_orders(self.rows, ready=True)], [3])
        self.assertEqual(filter_orders(self.rows, ready=True, exact_status='В работе'), [])

    def test_overdue(self):
        row = {'Status_remonta': 'Диагностика', 'Data_priema': '01-12-2026 12:00'}
        self.assertFalse(overdue_diagnostics(row, 7, datetime(2026, 12, 8, 12)))
        self.assertTrue(overdue_diagnostics(row, 7, datetime(2026, 12, 8, 12, 1)))
        self.assertFalse(overdue_diagnostics(dict(row, Data_priema='invalid')))
        self.assertFalse(overdue_diagnostics(dict(row, Status_remonta='Выдан')))

    def test_columns_unique(self):
        keys = [col[0] for col in ORDER_COLUMNS]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys[:4], ['id', 'Data_priema', 'surname', 'phone'])


if __name__ == '__main__':
    unittest.main()
