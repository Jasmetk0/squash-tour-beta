import random, sys, os, enum, collections, copy
from pydantic import BaseModel, ConfigDict, PrivateAttr
from beta_engine.experiment_gen2 import shared_field_sets as S
from beta_engine.experiment_gen2.native_module import native_module
N = native_module()
class E(enum.Enum): A=1
class SE(str, enum.Enum): A="a"
class IE(enum.IntEnum): A=1
class T(tuple): pass
class D(dict): pass
class L(list): pass
NT = collections.namedtuple("NT","x y")
class St(str): pass
class F(BaseModel):
    model_config=ConfigDict(frozen=True, arbitrary_types_allowed=True)
    a: object=None; b: object=None; c: object=None
class FS(F): d: object=None
class M(BaseModel):
    a: object=None; b: object=None; c: object=None
class P(BaseModel):
    model_config=ConfigDict(frozen=True)
    a: object=None; b: object=None; _p: object=PrivateAttr(default=None)
class X(BaseModel):
    model_config=ConfigDict(extra="allow"); a: object=None; b: object=None
class XF(BaseModel):
    model_config=ConfigDict(extra="allow",frozen=True); a: object=None; b: object=None
class Empty(BaseModel): model_config=ConfigDict(frozen=True)
class Slots(BaseModel):
    __slots__=("z",)
    model_config=ConfigDict(frozen=True); a: object=None
CL=[F,FS,M,P,X,XF,Empty,Slots]
def gen(r, pool, models, depth=0):
    k=r.random()
    if pool and k<.15: return r.choice(pool)
    if depth>6 or k<.3: return r.choice([1,1.5,"s",None,True,E.A,SE.A,IE.A,St("q"),b"x",object(),{1,2},frozenset((1,)),F,len])
    if k<.55:
        n=r.randrange(4); xs=[gen(r,pool,models,depth+1) for _ in range(n)]
        c=r.choice([tuple,list,T,L,"dict","D","NT"])
        if c=="dict": v=dict(enumerate(xs))
        elif c=="D": v=D(enumerate(xs))
        elif c=="NT": v=NT(gen(r,pool,models,depth+1),2)
        else: v=c(xs)
    else:
        c=r.choice(CL); names=[n for n in c.model_fields if r.random()<.6]
        kw={n:gen(r,pool,models,depth+1) for n in names}
        if c in (X,XF) and r.random()<.5: kw["zz"]=gen(r,pool,models,depth+1)
        m=r.random()
        if m<.5: v=c.model_construct(**kw)
        elif m<.6: v=c.model_construct(_fields_set={"odd"}|set(names), **kw)
        elif m<.65: v=c.model_construct(_fields_set=frozenset(names), **kw)
        elif m<.7: v=c.__new__(c)   # slots unset
        elif m<.8 and models:
            s=r.choice(models)
            try: v=type(s).model_construct(_fields_set=s.__pydantic_fields_set__, **{n:gen(r,pool,models,depth+1) for n in type(s).model_fields})
            except AttributeError: v=c.model_construct(**kw)
        else: v=c.model_construct(**kw); v.__dict__["undeclared"]=gen(r,pool,models,depth+1)
        if c is P and hasattr(v,"__pydantic_private__"):
            object.__setattr__(v,"__pydantic_private__",{"_p":gen(r,pool,models,depth+1)})
        models.append(v)
    pool.append(v)
    return v
def run(seed, share):
    r=random.Random(seed); pool=[];models=[]
    roots=[[gen(r,pool,models) for _ in range(5)] for _ in range(3)]
    # cycles
    for _ in range(3):
        ls=[p for p in pool if type(p) in (list,dict)]; 
        if ls and pool:
            t=r.choice(ls); v=r.choice(pool)
            # only cycles through a shareable model terminate; go via F
            m=F.model_construct(a=v,b=t); models.append(m); pool.append(m)
            (t.append(m) if type(t) is list else t.__setitem__("cyc",m))
    fs=S.FieldSets(share); out=[]
    for root in roots+roots:
        fs.share(root)
        own={};g=[]
        for m in models:
            try: s=m.__pydantic_fields_set__
            except AttributeError: g.append(None); continue
            g.append((own.setdefault(id(s),len(own)),type(s).__name__,tuple(sorted(s))))
        out.append((fs.replaced,g,[(k.__name__,v and (type(v).__name__,[sorted(x) for x in v])) for k,v in fs._table.items()],
          [(k.__name__,[sorted(x) for x in v]) for k,v in fs._expected.items()]))
    return out
bad=0;tot=0
for seed in range(int(sys.argv[1]),int(sys.argv[2])):
    a=run(seed,N.share_field_sets); b=run(seed,S._share_in_python); tot+=a[-1][0]
    if a!=b: bad+=1; print("DIFF",seed)
print("seeds done, diffs",bad,"replaced",tot)
