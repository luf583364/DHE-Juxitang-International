"""Decimal arithmetic at the boundary; fixed-point integers in SQLite."""
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError


def parse_scaled(value, places, positive=True, max_value='1000000000'):
    if not isinstance(value, (str, int, Decimal)) or isinstance(value, bool) or len(str(value)) > 64:
        raise ValidationError('number_invalid', code='number_invalid')
    try:
        number = Decimal(value)
        if not number.is_finite() or number < 0 or (positive and number == 0) or number > Decimal(max_value):
            raise InvalidOperation
        scaled = number * (10 ** places)
        if scaled != scaled.to_integral_value():
            raise InvalidOperation
        return int(scaled)
    except (InvalidOperation, ValueError, OverflowError):
        raise ValidationError('number_invalid', code='number_invalid') from None


def format_scaled(value, places):
    return f'{Decimal(value) / (10 ** places):.{places}f}'


def money_total(quantity_milli, unit_price_10000):
    if any(type(value) is not int or value <= 0 for value in (quantity_milli, unit_price_10000)):
        raise ValidationError('number_invalid', code='number_invalid')
    # Positive fixed-point integers: exact HALF_UP cents without floating-point or context overflow.
    total = (quantity_milli * unit_price_10000 + 50000) // 100000
    if total > 9223372036854775807:
        raise ValidationError('amount_too_large', code='amount_too_large')
    return int(total)
