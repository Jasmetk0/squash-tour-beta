import json,sys,sqlite3,glob,zlib
a,b=(json.load(open(f'/tmp/rev4/{sys.argv[1]}-{w}-{sys.argv[2]}.json')) for w in ('n1x','n1s'))
for k in a:
    if k not in('raw',): print(k,a[k]==b[k])
c=sqlite3.connect('file:'+glob.glob('/tmp/rev4/base/owned/runs/*/career.sqlite')[0]+'?mode=ro',uri=True)
for d in a.get('raw',{}):
    if a['raw'][d]!=b['raw'][d] or '-v' in sys.argv and a['raw'][d]!=200:
        body=c.execute('select body from l5_blobs where digest=?',(d,)).fetchone()[0]
        try: t=zlib.decompress(body)[:110]
        except Exception as e: t=body[:80]
        print(d[:8],len(body),a['raw'][d],b['raw'][d],t)
