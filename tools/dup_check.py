"""Flag articles whose hero and inline stills are (near) duplicates. Usage: python3 tools/dup_check.py"""
import sys,re,os
sys.path.insert(0,os.path.dirname(__file__))
import build_static as b
from PIL import Image
import imagehash
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def local(u):
    if not u: return None
    u=re.sub(r'^https?://journal\.cinema\.ua','',u).lstrip('/')
    p=os.path.join(ROOT,u)
    if not os.path.exists(p) and p.endswith('.m.jpg'): p=p[:-6]+'.jpg'
    return p if os.path.exists(p) else None
def h(p):
    try: return imagehash.phash(Image.open(p).convert('RGB'))
    except Exception: return None
bad=0
for it in b.collect():
    imgs=[('hero',local(it['hero']))]+[('inline',local(m)) for m in re.findall(r'<img src="([^"]+)"',' '.join(map(str,it['body'])))]
    hs=[(k,p,h(p)) for k,p in imgs if p]
    for i in range(len(hs)):
        for j in range(i+1,len(hs)):
            if hs[i][2] is not None and hs[j][2] is not None and hs[i][2]-hs[j][2]<=10:
                bad+=1; print('DUP',it['slug'],os.path.basename(hs[i][1]),os.path.basename(hs[j][1]),hs[i][2]-hs[j][2])
print('duplicates:',bad)
