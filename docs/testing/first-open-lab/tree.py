"""tree.py cmd... : run and sample the RSS and PSS of the process tree"""
import subprocess,sys,time,os
def kids(p):
    out=[p]
    try:
        for t in os.listdir(f'/proc/{p}/task'):
            for c in open(f'/proc/{p}/task/{t}/children').read().split(): out+=kids(int(c))
    except OSError: pass
    return out
def val(p,k):
    try: return next(int(l.split()[1]) for l in open(f'/proc/{p}/smaps_rollup') if l.startswith(k))
    except (OSError,StopIteration): return 0
q=subprocess.Popen(sys.argv[1:]); r=s=n=0
while q.poll() is None:
    k=kids(q.pid); r=max(r,sum(val(p,'Rss:') for p in k)); s=max(s,sum(val(p,'Pss:') for p in k)); n=max(n,len(k)); time.sleep(.5)
print('tree RSS',r//1024,'PSS',s//1024,'MiB, processes',n,'exit',q.returncode)
