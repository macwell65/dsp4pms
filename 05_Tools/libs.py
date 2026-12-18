import os,sys,copy
sys.path.insert(0,os.path.dirname(__file__))
from sexp import *
SYMDIR='/usr/share/kicad/symbols'
_cache={}
def load_lib(lib):
    if lib not in _cache:
        _cache[lib]=parse(open(f'{SYMDIR}/{lib}.kicad_sym').read())[0]
    return _cache[lib]
def get_symbol(libid):
    lib,name=libid.split(':')
    L=load_lib(lib)
    syms={s[1]:s for s in find(L,'symbol')}
    s=copy.deepcopy(syms[name])
    ext=find1(s,'extends')
    if ext:
        base=copy.deepcopy(syms[ext[1]])
        # merge: take base geometry, override properties from s
        props={p[1]:p for p in find(s,'property')}
        nb=[base[0],Str(name)]
        for it in base[2:]:
            if isinstance(it,list) and it[0]=='property' and it[1] in props:
                nb.append(props.pop(it[1]))
            elif isinstance(it,list) and it[0]=='symbol':
                it=copy.deepcopy(it); it[1]=Str(it[1].replace(ext[1],name,1)); nb.append(it)
            else: nb.append(it)
        for p in props.values(): nb.append(p)
        s=nb
    return s
def pins(sym):
    out=[]
    for sub in find(sym,'symbol'):
        unit=int(sub[1].split('_')[-2])
        for p in find(sub,'pin'):
            at=find1(p,'at');num=find1(p,'number')[1];nm=find1(p,'name')[1]
            hide='hide' in p
            out.append(dict(num=num,name=nm,type=p[1],x=float(at[1]),y=float(at[2]),ang=float(at[3]) if len(at)>3 else 0,unit=unit,hide=hide,length=float(find1(p,'length')[1])))
    return out
def fp(sym):
    for p in find(sym,'property'):
        if p[1]=='Footprint':return p[2]
if __name__=='__main__':
    for lid in sys.argv[1:]:
        s=get_symbol(lid);P=pins(s)
        print('##',lid,'FP=',fp(s),'npins',len(P))
        print('  '+' | '.join(f"{p['num']}:{p['name']}:{p['type'][:3]}{'(H)' if p['hide'] else ''}{'u'+str(p['unit']) if p['unit']>1 else ''}" for p in sorted(P,key=lambda p:(len(p['num']),p['num']))))
