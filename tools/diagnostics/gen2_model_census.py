"""Run by gen2_play_memory.py inside its process: `rt` is the played runtime."""
import sys,gc,collections,types
from pydantic import BaseModel
seen=set(); skip=(type,types.ModuleType,types.FunctionType,types.BuiltinFunctionType,types.CodeType,types.MethodType)
cls=collections.defaultdict(lambda:[0,0,0,0,False]); sets=set(); owner=collections.Counter(); other=collections.Counter()
g=BaseModel.__dict__["__pydantic_fields_set__"]
st=[rt._persist]
while st:
    o=st.pop(); i=id(o)
    if i in seen or isinstance(o,skip): continue
    seen.add(i)
    if isinstance(o,BaseModel):
        r=cls[type(o).__name__]; r[0]+=1; f=g.__get__(o); r[4]=bool(type(o).model_config.get("frozen"))
        if id(f) not in sets: sets.add(id(f)); r[1]+=1; r[2]+=sys.getsizeof(f)
        r[3]+=sys.getsizeof(o.__dict__)
    st.extend(gc.get_referents(o))
for k,v in sorted(cls.items(),key=lambda x:-x[1][2])[:40]: print(k,"models",v[0],"own sets",v[1],"sets MB",round(v[2]/1e6,1),"dict MB",round(v[3]/1e6,1),"frozen",v[4])
print("total sets",len(sets),sum(v[2] for v in cls.values())/1e6)
