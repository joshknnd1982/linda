import json, subprocess, sys, time, types, collections, os
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import parts
src=open("silentWindows.py",encoding="utf-8").read()
B=collections.namedtuple("RectLTRB","left top right bottom")
for n in ("config","locationHelper","logHandler","pkg","pkg.tesseract","pkg.x11Windows"): sys.modules[n]=types.ModuleType(n)
sys.modules["locationHelper"].RectLTRB=B; sys.modules["logHandler"].log=None; sys.modules["pkg"].__path__=[]
m=types.ModuleType("pkg.s"); m.__package__="pkg"; sys.modules["pkg.s"]=m; exec(compile(src,"s","exec"),m.__dict__)
def clean(im,how):
    w,h=im.size; b=bytearray(im.convert("RGBA").tobytes("raw","BGRA")); b[3::4]=bytes(w*h); b=bytes(b); rows=[b[i*w*4:(i+1)*w*4] for i in range(h)]
    plain=m._commonest(b,8); rows=m._withOneBackground(rows,plain)
    if "C" in how: rows=parts.withoutOther(rows,plain)
    if "L" in how: rows=m._withoutFrames(rows,plain)
    M=12; W,H=w+2*M,h+2*M; out=Image.new("RGB",(W,H),(plain[2],plain[1],plain[0])); out.paste(Image.frombytes("RGB",(w,h),b"".join(rows),"raw","BGRX"),(M,M)); return out
def read(im,scale,psm):
    f=min(scale,(6e6/(im.width*im.height))**.5); im=im.resize((int(im.width*f),int(im.height*f)),Image.BICUBIC).convert("L")
    s=im.tobytes()[::97]
    if sum(s)<128*len(s): im=im.point(lambda v:255-v)
    p=subprocess.run(["tesseract","stdin","stdout","-l","eng","--dpi",str(int(96*f)),"--psm",str(psm),"tsv"],input=b"P5\n%d %d\n255\n"%im.size+im.tobytes(),capture_output=True,env={**os.environ,"OMP_THREAD_LIMIT":"1"})
    L={}
    for r in p.stdout.decode().splitlines()[1:]:
        q=r.split("\t",11)
        if len(q)==12 and q[0]=="5" and q[11].strip() and float(q[10])>=50: L.setdefault(tuple(q[1:5]),[]).append(((m.RectLTRB(0,0,0,0)),q[11]))
    out=[" ".join(t for _r,t in l).strip("|[]{}_~ ") for l in L.values()]
    return [t for t in out if any(c.isalnum() for c in t)]
cases=json.load(open("cases.json")); table=[]
def one(key):
    how,scale,psm=key; wrong=[]; t=time.time()
    for f,box,want in cases:
        im=Image.open("pics/"+f).convert("RGB"); im=im.crop(box) if box else im
        got=read(clean(im,how),scale,psm)
        miss=[x for x in want if x not in got]; more=[x for x in got if x not in want]
        if miss or more: wrong.append((f,"part" if box else "whole",len(miss),miss,more))
    return key,sum(w[2] for w in wrong),sum(len(w[4]) for w in wrong),time.time()-t,wrong
keys=[(h,s,p) for h in ("-","L","C","CL") for s in (2,3,4,5) for p in (11,6,3)]
with ThreadPoolExecutor(4) as pool: table=list(pool.map(one,keys))
table.sort(key=lambda r:(r[1]+r[2],r[3]))
for key,miss,more,t,wrong in table: print("RESULT",key,"missing",miss,"extra",more,f"{t:.0f} s")
for key,miss,more,t,wrong in table[:4]+[r for r in table if r[0]==("L",3,11)]:
    print("DETAIL",key)
    for w in wrong: print("   ",w)
