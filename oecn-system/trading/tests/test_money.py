from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from trading.money import format_scaled, money_total, parse_scaled


class MoneyTests(SimpleTestCase):
    def test_exact_decimal_scaling_and_rounding(self):
        self.assertEqual(parse_scaled('0.001', 3), 1)
        self.assertEqual(parse_scaled('12.3456', 4), 123456)
        self.assertEqual(format_scaled(123456, 4), '12.3456')
        self.assertEqual(money_total(1000, 10050), 101)
        self.assertEqual(money_total(52500, 11201234), 5880648)

    def test_invalid_or_inexact_values_are_not_silently_rounded(self):
        for value in ['NaN', 'Infinity', '-1', '0', '1.0001', '1000000001', [], True, 1.2, '9e9999999']:
            with self.subTest(value=value), self.assertRaises(ValidationError):
                parse_scaled(value, 3)
        self.assertEqual(parse_scaled('0', 4, positive=False), 0)

    def test_invalid_scaled_values_and_total_overflow(self):
        for quantity, price in [(0, 1), (-1, 1), (True, 1), (1, 2.5), (10**20, 10**20)]:
            with self.subTest(quantity=quantity), self.assertRaises(ValidationError):
                money_total(quantity, price)
