# the names of one FieldSets, asked for by two threads
import threading, sys, time
from pydantic import BaseModel, ConfigDict, create_model
from beta_engine.experiment_gen2 import shared_field_sets as S
from beta_engine.experiment_gen2.native_module import native_module
def trial(share):
    cls=[create_model(f"C{i}",__config__=ConfigDict(frozen=True),a=(int,0),b=(int,0),c=(int,0)) for i in range(300)]
    fs=S.FieldSets(share); errs=[]
    def work(vals):
        try:
            for c in cls: 
                for v in vals: fs.share([c(**{v:1}) for _ in range(20)])
        except BaseException as e: errs.append(repr(e)[:90])
    ts=[threading.Thread(target=work,args=(v,)) for v in ("abc","cba")]
    [t.start() for t in ts];[t.join() for t in ts]
    return errs
for name,share in (("native",native_module().share_field_sets),("python",S._share_in_python)):
    r=[trial(share) for _ in range(8)]
    print(name,sum(map(bool,r)),"of 8", next((x for x in r if x),None))
# interrupted walk
class A(BaseModel):
    model_config=ConfigDict(frozen=True); a:int=0; b:int=0
fs=S.FieldSets(S._share_in_python); fs.share(A(a=1))
class Boom:
    pass
orig=S._entry
def entry(m):
    if m.__name__=="Z": raise MemoryError
    return orig(m)
S._entry=entry
class Z(A): pass
try: fs.share([Z(a=1),A(b=1)])
except MemoryError: print("walk ended by MemoryError")
try: fs.require_unchanged(); print("ok after")
except Exception as e: print("after:",repr(e))
