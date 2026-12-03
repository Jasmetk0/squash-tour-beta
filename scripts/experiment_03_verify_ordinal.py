"""Compare exact base/candidate RunCalendar modules without repo dependencies beyond their imports.

Use paths to modules exported from the respective revisions. Import their own
classes separately, preserving each module's RunCalendar exact-type test.
"""
import argparse
import importlib.util
import sys


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def outcome(call):
    try:
        value=call()
        if hasattr(value,'season_week'):
            value=(value.season_index,value.season_week,value.calendar_year,value.year_week)
        return ('ok',value)
    except ValueError as exc:
        return ('error',str(exc))


def compare(a,b):
    valid=invalid=positions=0
    for width in (1,8,52,61,80,400):
        for offset in sorted({1,width,max(1,width//2)}):
            for count in (1,12):
                c1=a.RunCalendar(width,offset,2030,count);c2=b.RunCalendar(width,offset,2030,count)
                for i in range(count):
                    for w in range(1,width+1):
                        assert c1.ordinal(i,w)==c2.ordinal(i,w)==i*width+w-1
                        assert outcome(lambda:c1.season_to_calendar(i,w))==outcome(lambda:c2.season_to_calendar(i,w))
                        valid+=1;positions+=1
                for i in (-1,count,True,False,None,1.0,'1',[],0,count-1):
                    for w in (-1,0,width+1,True,False,None,1.0,'1',[],1,width):
                        x=outcome(lambda:c1.ordinal(i,w));y=outcome(lambda:c2.ordinal(i,w))
                        assert x==y,(i,w,x,y)
                        if x[0]=='error':invalid+=1
                        assert outcome(lambda:c1.season_to_calendar(i,w))==outcome(lambda:c2.season_to_calendar(i,w));positions+=1
    for module in (a,b):
        class Override(module.RunCalendar):
            def season_to_calendar(self, season_index, season_week):
                raise ValueError('custom validation')
        assert outcome(lambda:Override(52,1,2030,2).ordinal(0,1))==('error','custom validation')
    print(dict(valid_ordinals=valid,invalid_ordinals=invalid,positions_checked=positions,subclass_checks=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base',required=True);p.add_argument('--candidate',required=True)
    args=p.parse_args()
    compare(load(args.base,'base_calendar'),load(args.candidate,'candidate_calendar'))
