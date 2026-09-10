from django.test import SimpleTestCase
from trading.contract_views import exact_json


class WireAmountTests(SimpleTestCase):
    def test_big_fixed_point_numbers_are_strings_without_rounding(self):
        original = {'quote': {'total_minor': 9007199254740993, 'quantity_milli': 1234},
                    'history': [{'after': 9223372036854775807}], 'approved': True}
        result = exact_json(original)
        self.assertEqual(result['quote']['total_minor'], '9007199254740993')
        self.assertEqual(result['history'][0]['after'], '9223372036854775807')
        self.assertEqual(result['quote']['quantity_milli'], 1234)
        self.assertIs(result['approved'], True)
        self.assertEqual(original['quote']['total_minor'], 9007199254740993)
