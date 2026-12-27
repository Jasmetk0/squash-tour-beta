# Disposable probe adapted from ed17376a606b23eba6aef13fe405d1e94dd1309a, .github/workflows/atp-phase4-focused.yml.
from pathlib import Path
import subprocess
import shutil
import sys
import os

root=Path("src/beta_engine/experiment_gen2")
other=Path(".checks/wc")
base=Path(".checks/base")
assert subprocess.check_output(["git","-C",str(other),"rev-parse","HEAD"],text=True).strip()=="e58230cadc415890d3933dd73429f54d79fd4e76"
def edit(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new,1)
def section(text,start,end):
    return text[text.index(start):text.index(end,text.index(start))]

# Compare the patch against the untouched common base and the current ATP stack.
wc=root/"native_initial_wild_cards.py"
# Keep the existing pre-season decision date logic exactly.
src=(other/wc).read_text()
pre="from beta_engine.domain.calendar.prestart_week import PrestartWeek\n"
assert pre in wc.read_text()
src=edit(src,"from beta_engine.domain.rankings.official import",pre+"from beta_engine.domain.rankings.official import")
date=section(wc.read_text(),"        decision_week=week if", "        decision_slot_ordinal=1,")+'        decision_slot_ordinal=1,'
src=edit(src,'        decision_week=RankingWeek(season_index=week.season_index, week=week.week), decision_slot_ordinal=1,',date)
wc.write_text(src)
ep=root/"native_entry_portfolio.py"
moved=root/"native_portfolio_editions.py"
incoming=(other/ep).read_text()
trial=subprocess.run(["diff3","-m",ep,base/ep,other/ep],capture_output=True)
assert trial.returncode==1 and b"<<<<<<<" in trial.stdout
print("Confirmed raw portfolio conflict. Resolving on the disposable tree only.")
old=moved.read_text()
v7='    schema_version: Literal["native_entry_portfolio_edition.v7"]'
v9='    schema_version: Literal["native_entry_portfolio_edition.v9"]'
start="    reviewed_initial_main_wild_cards:"
dest="    reviewed_initial_qualification_wild_cards:"
old_main=section(old[old.index(v7):],start,dest)
def body(t):
    return section(t,v7,"        if (len(self.initial_qualification_wild_cards.nominees)")
assert body((base/ep).read_text())==body(old)
classes=edit(old,"    ReviewedInitialWildCardFieldPositions,\n",
    "    ReviewedInitialWildCardFieldPositions, ReviewedInitialWildCardFieldPositionsV2,\n")
classes=edit(classes,body(old),body(incoming))
moved.write_text(classes)
test=r"""
import sys
import json
from pydantic import TypeAdapter,ValidationError
from beta_engine.experiment_gen2 import native_portfolio_editions as e
from beta_engine.experiment_gen2.native_initial_wild_cards import ReviewedInitialWildCardFieldPositionsV2 as V2
source=V2(nominees=(1,),max_reserve_count=0,operator_label="Synthetic",audit_reason="Boundary check").model_dump_json()
for model in (e.ReviewedQualificationWildCardPortfolioEdition,e.ReviewedFaxV03PortfolioEdition,
              e.TemplateSeedPortfolioEdition,e.SeededOpeningPortfolioEdition,e.SeededPhasePortfolioEdition,
              e.ReservedPhasePortfolioEdition):
    accepted=[]
    for field in ("reviewed_initial_main_wild_cards","reviewed_initial_qualification_wild_cards"):
        try:
            result=TypeAdapter(model.model_fields[field].annotation).validate_json(source)
            accepted.append(isinstance(result,V2))
        except ValidationError:
            accepted.append(False)
    expected=[True,True] if model in (e.ReviewedQualificationWildCardPortfolioEdition,e.ReviewedFaxV03PortfolioEdition) else [sys.argv[1]=="before",False]
    print(sys.argv[1],model.__name__,"Main/Q v2 field annotation accepts",accepted,flush=True)
    assert accepted==expected
"""
def check(mode):
    subprocess.run([sys.executable,"-B","-c",test,mode],check=True)
check("before")
# Re-declare the unchanged ATP Main union. Q already redeclares its own.
moved.write_text(edit(classes,v9+"\n",v9+"\n"+old_main))
check("after")

code=edit(ep.read_text(),"    remaining_reviewed_reserves,\n",
    "    remaining_reviewed_reserves, attach_wc_reserve_evidence, verify_wc_reserve_evidence,\n")
code=edit(code,'        next_editions = (\n            tuple(adopted',
    '        attach_wc_reserve_evidence(detail, spec, field, wild_cards, q_wc)\n        next_editions = (\n            tuple(adopted')
code=edit(code,"    wild_cards = q_wc = None\n    if spec.initial_main_wild_cards is not None:",
    "    field = wild_cards = q_wc = None\n    if spec.initial_main_wild_cards is not None:")
code=edit(code,'            field = TournamentEntryField.model_validate_json(u_text(receipt_row.result["approved_field"]))\n            q_wc =',
    '            if field is None:\n                field = TournamentEntryField.model_validate_json(u_text(receipt_row.result["approved_field"]))\n            q_wc =')
guard=section(incoming,"    try:\n        verify_wc_reserve_evidence(","def finals_admission_blocker").rstrip()
code=edit(code,"    return wild_cards, q_wc\n",guard+"\n    return wild_cards, q_wc\n")
ep.write_text(code)
fax=root/"native_fax_v03_season.py"
assert fax.read_bytes()==(base/fax).read_bytes()
shutil.copyfile(other/fax,fax)
for path in (other/"tests").rglob("*.py"):
    dest=path.relative_to(other)
    assert not dest.exists()
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(path,dest)
for f in (root/"managed_registry.py",wc):
    data=f.read_bytes()
    assert data.endswith(b"\n\n")
    f.write_bytes(data.rstrip(b"\n")+b"\n")
    print("Normalized trailing blank lines on disposable tree",f)
subprocess.run(["git","diff","--check","--",str(root)],check=True)
import hashlib
digest=hashlib.sha256()
for f in sorted(Path('src').rglob("*.py")):
    digest.update(str(f).encode()+b'\0'+hashlib.sha256(f.read_bytes()).digest())
print("Combined Python source digest",digest.hexdigest())
print("Combined checkout preserves PrestartWeek, both nomination stages and the ATP scope.")
