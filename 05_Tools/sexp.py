import re
TOK=re.compile(r'\s*(\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+)')
def parse(s):
    pos=0;stack=[[]]
    for m in TOK.finditer(s):
        t=m.group(1)
        if t=='(':stack.append([])
        elif t==')':
            x=stack.pop();stack[-1].append(x)
        else:
            if t.startswith('"'):t=Str(bytes(t[1:-1],'utf8').decode('unicode_escape') if '\\' in t else t[1:-1])
            stack[-1].append(t)
    return stack[0]
class Str(str):pass
def dump(x,ind=0):
    if isinstance(x,list):
        if not x:return '()'
        simple=all(not isinstance(i,list) for i in x)
        if simple or len(x)<=2 and not any(isinstance(i,list) and len(i)>3 for i in x):
            return '('+' '.join(dump(i) for i in x)+')'
        out='('+dump(x[0])
        for i in x[1:]:
            out+='\n'+'  '*(ind+1)+dump(i,ind+1)
        return out+')'
    if isinstance(x,Str):return '"'+x.replace('\\','\\\\').replace('"','\\"')+'"'
    return str(x)
def find(x,key):
    return [i for i in x if isinstance(i,list) and i and i[0]==key]
def find1(x,key):
    r=find(x,key);return r[0] if r else None
