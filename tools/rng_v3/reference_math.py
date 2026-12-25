"""Numerical reference for the v3 experiment only. No engine dispatch.

Round the exact binary64 input to binary64 again only after each transcendental.
96 decimal digits leave guard digits for the sampled model inputs. This is a
differential oracle, not a proof of correct rounding over every float.
"""

from decimal import Context, Decimal, ROUND_HALF_EVEN
from fractions import Fraction


def _context():
    return Context(prec=96, rounding=ROUND_HALF_EVEN, Emin=-999999, Emax=999999)


def exp(x):
    return float(_context().exp(Decimal.from_float(x)))


def log(x):
    if x <= 0:
        raise ValueError("positive log input required")
    return float(_context().ln(Decimal.from_float(x)))


def log1p(x):
    if x <= -1:
        raise ValueError("log1p input must exceed -1")
    if abs(x) < 2**-60:
        return x  # Correction is smaller than half a binary64 ulp, including subnormals.
    ctx = _context()
    return float(ctx.ln(ctx.add(Decimal(1), Decimal.from_float(x))))


def expm1(x):
    if abs(x) < 2**-60:
        return x
    ctx = _context()
    return float(ctx.subtract(ctx.exp(Decimal.from_float(x)), Decimal(1)))


def stamina_power(fill, exponent):
    if not 0 <= fill <= 1 or exponent not in (0.7, 2.2):
        raise ValueError("outside the stamina probe")
    if fill == 0:
        return 0.0
    ctx = _context()
    product = ctx.multiply(Decimal.from_float(exponent), ctx.ln(Decimal.from_float(fill)))
    return float(ctx.exp(product))


def exact_sum(values):
    """One final binary64 rounding for the small perception groups."""
    return float(sum(map(Fraction, values), Fraction()))


pi = float.fromhex("0x1.921fb54442d18p+1")


def sqrt(x):
    return float(_context().sqrt(Decimal.from_float(x)))


def cos(angle):
    """Independent unreduced Decimal series on [0,2π] for perception checks."""
    ctx = _context()
    x = Decimal.from_float(angle)
    negative_square = ctx.minus(ctx.multiply(x, x))
    term = result = Decimal(1)
    for i in range(2, 162, 2):
        term = ctx.divide(ctx.multiply(term, negative_square), Decimal(i * (i - 1)))
        result = ctx.add(result, term)
    return float(result)
