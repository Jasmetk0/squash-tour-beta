import math
import sys
import random
from beta_engine.experiment_gen2.native_module import native_module
fast = native_module().round_places
for places in (3, 4, 8):
    rng = random.Random(20261227 + places)
    def cases():
        for value in (0., math.ulp(0.), sys.float_info.min, 1.e7, sys.float_info.max, math.inf, math.nan):
            yield value
        for exponent in range(-1074, 24):
            yield math.ldexp(1., exponent)
        for k in range(63):
            yield (2**k + .5)/(10**places)
            yield (2**k - .5)/(10**places)
        for i in range(10000):
            yield math.ldexp(2 * i + 1., -places - 1)
        for _ in range(50000):
            yield (rng.randrange(10**(places+7)) + .5) / (10**places)
            yield rng.uniform(0., 1e7)
    ok = fallback = 0
    for v in cases():
        for n in (v, math.nextafter(v, math.inf), math.nextafter(v, -math.inf)):
            for signed in (n, -n):
                got = fast(signed, places)
                if got is None:
                    fallback += 1
                else:
                    assert abs(signed) < 1e7
                    assert got.hex() == round(signed, places).hex(), (signed, places, got)
                    ok += 1
    print(places, ok, fallback)
