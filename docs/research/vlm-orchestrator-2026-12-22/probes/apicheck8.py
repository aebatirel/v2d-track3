"""Every call and keyword shown in a library document exists in that library. python3 probes/apicheck8.py lib61 lib61/API_v61.md"""
import sys, re, inspect, importlib
sys.path[:0]=['.','probes']; import primitives7                 # noqa: F401 (sets the paths)
L=importlib.import_module(sys.argv[1]); s=open(sys.argv[2]).read(); bad=set(); n_=0
for m in re.finditer(r'(?<![\w.])([a-z_]+)\(([^()`]*(?:\([^()]*\)[^()`]*)*)\)',s):
    n,args=m.groups()
    if n in ('run','rows','range','dict','xy','list','print','float'): continue
    f=getattr(L,n,None)
    if f is None: bad.add(n); continue
    n_+=1
    try: sg=inspect.signature(f)
    except (TypeError,ValueError): continue
    names=set(sg.parameters); var=any(p.kind==p.VAR_KEYWORD for p in sg.parameters.values())
    for k in re.findall(r'(?<![\w\'"])([a-z_]+)=(?!=)',re.sub(r"\([^()]*\)",'',args)):
        if k not in names and not var: bad.add(f'{n}({k}=)')
print(n_,'calls checked; not in the library:',sorted(bad))
