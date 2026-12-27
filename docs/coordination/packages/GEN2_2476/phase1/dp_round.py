import random,math
from beta_engine.experiment_gen2.native_module import native_module
fast=native_module().round_places
r=random.Random(274629)
for places in (3,4,8):
 ok=skipped=0
 for i in range(50000):
  n=r.randrange(-10**(places+6),10**(places+6))
  mid=(n+.5)/(10**places)
  for v in (mid,math.nextafter(mid,math.inf),math.nextafter(mid,-math.inf),r.uniform(-1e7,1e7),math.ldexp(r.uniform(-1,1),r.randint(-1074,23))):
   x=fast(v,places)
   if x is None: skipped+=1
   else:
    assert x.hex()==round(v,places).hex(),(v,places,x,round(v,places))
    ok+=1
 print(places,ok,skipped)
