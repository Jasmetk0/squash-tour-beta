"""sport-math.v3 candidate for the finite Gen II model inputs.

Fixed-point series and range reduction. All internal divisions and shifts floor,
including for negative values. Only the final integer ratio rounds to binary64.
No dependency on platform elementary functions or the Decimal test oracle.
"""

from functools import lru_cache
from math import factorial, isfinite, isqrt

VERSION = "sport-math.v3.candidate.1"
_BITS = 160
_ONE = 1 << _BITS
_BINS = 32
_PI = 314159265358979323846264338327950288419716939937510 * _ONE // 10**50
pi = _PI / _ONE


def _fixed(value):
    n, d = value.as_integer_ratio()
    return (n << _BITS) // d


def _poly(x, coefficients):
    value = 0
    for coefficient in coefficients:
        value = coefficient + ((value * x) >> _BITS)
    return value


def _taylor(n):
    return tuple(_ONE // factorial(i) for i in reversed(range(n + 1)))


def _odd(n):
    return tuple(_ONE // (2 * i + 1) for i in reversed(range(n)))


def _log_ratio(n, d, coefficients):
    # log(n/d) = 2 atanh((n-d)/(n+d))
    t = ((n - d) << _BITS) // (n + d)
    return (2 * t * _poly((t * t) >> _BITS, coefficients)) >> _BITS


# Tables made once using only integers, including on hosts with different libm.
_LN2 = _log_ratio(2, 1, _odd(56))
_LOG = tuple(_log_ratio(_BINS + i, _BINS, _odd(56)) for i in range(_BINS))
_EXP = tuple(_poly(i * _LN2 // _BINS, _taylor(40)) for i in range(_BINS))
_LOG_COEFF = _odd(13)
_EXP_COEFF = _taylor(18)


def _ln(n, d):
    # Positive dyadic n/d. Normalize by powers of two, then reduce to [1,33/32).
    shift = n.bit_length() - 1
    scale = 1 << shift
    index = n * _BINS // scale - _BINS
    correction = _log_ratio(n * _BINS, scale * (_BINS + index), _LOG_COEFF)
    return (shift + 1 - d.bit_length()) * _LN2 + _LOG[index] + correction


@lru_cache(maxsize=1024)
def log(x):
    if not isfinite(x) or x <= 0:
        raise ValueError("positive log input required")
    return _ln(*x.as_integer_ratio()) / _ONE


def log1p(x):
    if not isfinite(x) or x <= -1:
        raise ValueError("log1p input must exceed -1")
    if abs(x) < 2**-60:
        return x
    # Positive and negative zero compare equal in Python cache keys.
    return _log1p_nonzero(x)


@lru_cache(maxsize=256)
def _log1p_nonzero(x):
    n, d = x.as_integer_ratio()
    return _ln(n + d, d) / _ONE


def _exponential(x, minus_one=False):
    # x = (k + i/32)*ln(2) + residual, abs(residual) <= ln(2)/64 + 2**-160.
    cell = (x * _BINS + _LN2 // 2) // _LN2
    k, i = divmod(cell, _BINS)
    residual = x - cell * _LN2 // _BINS
    scaled = (_EXP[i] * _poly(residual, _EXP_COEFF)) >> _BITS
    numerator = scaled << max(k, 0)
    denominator = _ONE << max(-k, 0)
    return (numerator - denominator if minus_one else numerator) / denominator


@lru_cache(maxsize=2048)
def exp(x):
    if not -750 <= x <= 710:
        raise ValueError("outside the match exponential range")
    return _exponential(_fixed(x))


def expm1(x):
    if abs(x) < 2**-60:
        return x
    if not isfinite(x) or x > 710:
        raise ValueError("outside the hazard exponential range")
    if x <= -38:
        return -1.0
    return _exponential(_fixed(x), minus_one=True)


_POWERS = {e: _fixed(e) for e in (0.7, 2.2)}


@lru_cache(maxsize=1024)
def stamina_power(fill, exponent):
    if not 0 <= fill <= 1 or exponent not in _POWERS:
        raise ValueError("outside the stamina model")
    if not fill:
        return 0.0
    return _exponential((_ln(*fill.as_integer_ratio()) * _POWERS[exponent]) >> _BITS)


@lru_cache(maxsize=4096)
def weight_power(x, exponent):
    if x <= 0 or not isfinite(x):
        raise ValueError("Expected positive finite allocation weight")
    if not isfinite(exponent):
        raise ValueError("Expected finite allocation exponent")
    power = (_ln(*x.as_integer_ratio()) * _fixed(exponent)) >> _BITS
    return _allocation_exp(power)


def _allocation_exp(power):
    # Avoid an unbounded shift for finite but extreme allocation inputs.
    # exp(-750) already rounds to zero, exp(710) exceeds binary64.
    if power < -750 * _ONE:
        return 0.0
    if power > 710 * _ONE:
        raise OverflowError("Allocation weight exceeds binary64")
    return _exponential(power)


def _trig_coefficients(odd):
    return tuple((-1) ** i * _ONE // factorial(2 * i + odd) for i in reversed(range(20)))


_COS = _trig_coefficients(0)
_SIN = _trig_coefficients(1)


def cos(angle):
    """Box–Muller angle in [0,2π], with the model's existing binary64 pi input."""
    if not 0 <= angle <= 2 * pi:
        raise ValueError("outside the Box-Muller angle range")
    x = _fixed(angle)
    quadrant = (2 * x + _PI // 2) // _PI
    r = x - quadrant * _PI // 2
    square = (r * r) >> _BITS
    if quadrant % 2:
        magnitude = (_poly(square, _SIN) * r) >> _BITS
    else:
        magnitude = _poly(square, _COS)
    return (-magnitude if quadrant in (1, 2) else magnitude) / _ONE


def sqrt(x):
    """Box–Muller radicand. The positive grid minimum exceeds 2**-53."""
    if not 2**-53 <= x <= 80:
        raise ValueError("outside the Box-Muller radius range")
    return isqrt(_fixed(x) << _BITS) / _ONE


_UNIT = 1 << 128
_SCALE = float(_UNIT)


def _extend_ratio(numerator, denominator, first, rest):
    """Continue exactly when a term is outside the common dyadic grid."""
    from itertools import chain

    for value in chain((first,), rest):
        n, d = value.as_integer_ratio()
        if d > denominator:
            numerator *= d // denominator
            denominator = d
        numerator += n * (denominator // d)
    return numerator / denominator


def total(values):
    """Exact dyadic reduction. Integer-only counts stay integers."""
    whole = scaled = 0
    integral = True
    items = iter(values)
    for value in items:
        if isinstance(value, int):
            whole += value
            continue
        integral = False
        # Power-of-two scaling is exact for finite binary64 results. Reject
        # any fractional remainder or overflow before converting to an int.
        if type(value) is not float or not (term := value * _SCALE).is_integer():
            return _extend_ratio(whole * _UNIT + scaled, _UNIT, value, items)
        scaled += int(term)
    return whole if integral else (whole * _UNIT + scaled) / _UNIT
