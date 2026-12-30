import json,sys
from pathlib import Path
p=json.loads(Path('/app/config/printer.json').read_text())
base='.1.3.6.1.2.1.43.'
rows={base+'5.1.1.16.1':('string',p['model']),base+'5.1.1.17.1':('string',p['serial']),base+'10.2.1.4.1.1':('counter',p['page_count']),base+'11.1.1.6.1.1':('string','Black toner'),base+'11.1.1.8.1.1':('integer',100),base+'11.1.1.9.1.1':('integer',p['toner_percent'])}
def key(s):return tuple(map(int,s.strip('.').split('.')))
for line in sys.stdin:
    try:
        state=json.loads(Path('/app/logs/state.json').read_text())['device']
        rows[base+'10.2.1.4.1.1']=('counter',state['page_count'])
        rows[base+'11.1.1.9.1.1']=('integer',state['toner_percent'])
        rows[base+'8.2.1.10.1.1']=('integer',state['paper_percent'])
    except (OSError,ValueError,KeyError): pass
    rows[base+'8.2.1.9.1.1']=('integer',100)
    rows[base+'8.2.1.10.1.1']=rows.get(base+'8.2.1.10.1.1',('integer',85))
    cmd=line.strip()
    if cmd=='PING': print('PONG',flush=True);continue
    if cmd not in ('get','getnext'):print('NONE',flush=True);continue
    oid=sys.stdin.readline().strip(); found=oid if cmd=='get' and oid in rows else next((x for x in sorted(rows,key=key) if key(x)>key(oid)),None) if cmd=='getnext' else None
    if found: print(found,*rows[found],sep='\n',flush=True)
    else: print('NONE',flush=True)
