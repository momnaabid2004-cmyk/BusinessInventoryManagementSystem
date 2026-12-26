"""Money is stored as integer minor units (paisa/cents). No binary floats in calculations."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.core.exceptions import ValidationFailed

MAX_MINOR = 10**13


def to_minor(value: Decimal | str | int, field: str = "amount") -> int:
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValidationFailed(f"Invalid {field}") from None
    if not amount.is_finite() or amount < 0:
        raise ValidationFailed(f"{field} must be a non-negative number")
    scaled = amount * 100
    if scaled != scaled.to_integral_value():
        raise ValidationFailed(f"{field} can have at most 2 decimal places")
    if scaled > MAX_MINOR:
        raise ValidationFailed(f"{field} is too large")
    return int(scaled)


def fmt(minor: int) -> str:
    sign = "-" if minor < 0 else ""
    whole, frac = divmod(abs(minor), 100)
    return f"{sign}{whole}.{frac:02d}"


def div_half_up(numerator: int, denominator: int) -> int:
    return int((Decimal(numerator) / Decimal(denominator)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def allocate(total: int, weights: list[int]) -> list[int]:
    """Split `total` proportionally to `weights`; the parts always add up to `total`."""
    weight_sum = sum(weights)
    if weight_sum == 0:
        return [0] * len(weights)
    shares = [total * w // weight_sum for w in weights]
    remainders = sorted(range(len(weights)), key=lambda i: (-(total * weights[i] % weight_sum), i))
    for i in remainders[: total - sum(shares)]:
        shares[i] += 1
    return shares
