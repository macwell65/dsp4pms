import sys,os
sys.path.insert(0,os.path.dirname(__file__))
from sexp import parse,find,find1
t=parse(open(sys.argv[1]).read())[0]
nets=find1(t,'nets')
issues=[]
for n in find(nets,'net'):
    name=find1(n,'name')[1]
    nodes=[(find1(x,'ref')[1],find1(x,'pin')[1],(find1(x,'pintype') or [0,''])[1],(find1(x,'pinfunction') or [0,''])[1]) for x in find(n,'node')]
    types=[x[2] for x in nodes]
    drivers=[x for x in nodes if x[2] in('output','power_out')]
    if len({(d[0]) for d in drivers})>1: issues.append(('E','multiple drivers',name,[(d[0],d[3]) for d in drivers]))
    if name.startswith('unconnected'): continue
    if any(t.startswith('power_in') for t in types) and not any(t in('power_out',) for t in types) and not any(x[0].startswith('#FLG') for x in nodes):
        issues.append(('W','power_in not driven',name,[(x[0],x[3]) for x in nodes if x[2].startswith('power_in')][:4]))
    if any(t.startswith('input') for t in types) and not any(t in('output','power_out','bidirectional','tri_state','open_collector','passive','power_in') for t in types):
        issues.append(('W','input-only net',name,[(x[0],x[3]) for x in nodes]))
    if len(nodes)<2: issues.append(('E','single pin',name,nodes))
for i in issues: print(*i)
print('total',len(issues),'errors',sum(1 for i in issues if i[0]=='E'))
