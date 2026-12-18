import sys,os
sys.path.insert(0,os.path.dirname(__file__))
from sexp import parse,find,find1
import design as D
t=parse(open(sys.argv[1]).read())[0]
nets=find1(t,'nets')
K={}
for n in find(nets,'net'):
    name=find1(n,'name')[1]
    nodes={(find1(x,'ref')[1],find1(x,'pin')[1]) for x in find(n,'node')}
    K[name]=nodes
# map node->kicad net
node2k={}
for k,v in K.items():
    for nd in v: node2k[nd]=k
want=D.nets()
bad=0
for n,nodes in want.items():
    ks={node2k.get(nd) for nd in nodes}
    if len(ks)!=1 or None in ks:
        print('SPLIT/MISSING',n,ks);bad+=1;continue
    k=ks.pop()
    extra=K[k]-set(nodes)
    # extras allowed only if they are hidden stacked pins of same parts
    extra2=[e for e in extra if e[0] not in {x[0] for x in nodes}]
    if extra2: print('MERGED',n,'with',k,sorted(extra2)[:6]);bad+=1
print('design nets',len(want),'kicad nets',len(K),'problems',bad)
# unconnected pins in kicad (unconnected-...)
unc=[k for k in K if k.startswith('unconnected')]
print('kicad unconnected pins',len(unc))
