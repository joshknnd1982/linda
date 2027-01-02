import json, subprocess, sys, time, types, collections, os
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
import importlib.util, wx
_sp=importlib.util.spec_from_file_location("pkg.textPicture","textPicture.py"); tp=importlib.util.module_from_spec(_sp); sys.modules["pkg.textPicture"]=tp; _sp.loader.exec_module(tp)
src=open("silentWindows.py",encoding="utf-8").read()
B=collections.namedtuple("RectLTRB","left top right bottom")
for n in ("config","locationHelper","logHandler","pkg","pkg.tesseract","pkg.x11Windows"): sys.modules[n]=types.ModuleType(n)
sys.modules["locationHelper"].RectLTRB=B; sys.modules["logHandler"].log=None; sys.modules["pkg"].__path__=[]; sys.modules["pkg"].textPicture=tp
m=types.ModuleType("pkg.s"); m.__package__="pkg"; sys.modules["pkg.s"]=m; exec(compile(src,"s","exec"),m.__dict__)
def clean(im,how,M=12):
    w,h=im.size; b=bytearray(im.convert("RGBA").tobytes("raw","BGRA")); b[3::4]=bytes(w*h); b=bytes(b); rows=[b[i*w*4:(i+1)*w*4] for i in range(h)]
    plain=m._commonest(b,8); rows=m._withOneBackground(rows,plain)
    if "C" in how: rows=tp.withTextAlone(rows,plain)
    W,H=w+2*M,h+2*M; out=Image.new("RGB",(W,H),(plain[2],plain[1],plain[0])); out.paste(Image.frombytes("RGB",(w,h),b"".join(rows),"raw","BGRX"),(M,M)); return out
WX={"wx-spline":wx.IMAGE_QUALITY_BICUBIC,"wx-linear":wx.IMAGE_QUALITY_BILINEAR,"wx-near":wx.IMAGE_QUALITY_NEAREST}
def enlarge(im,w,h,by):
    if by in WX:
        i=wx.Image(im.width,im.height,bytearray(im.tobytes())); i.Rescale(w,h,WX[by]); return Image.frombytes("RGB",(w,h),bytes(i.GetData()))
    if by=="double-linear": return enlarge(enlarge(im,im.width*2,im.height*2,"wx-near"),w,h,"wx-linear")
    return im.resize((w,h),{"cubic":Image.BICUBIC,"lanczos":Image.LANCZOS}[by])
def read(im,scale,psm,by):
    f=min(scale,(6e6/(im.width*im.height))**.5); im=enlarge(im,int(im.width*f),int(im.height*f),by).convert("L")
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
LABELS=["Delete the old letters?","Save as","Cancel","Options and settings","No","Yes","OK","Print 24 pages","Good morning"]
for fn in sorted(os.environ["FONTS"].split()):
    short=os.path.basename(fn)[:-4]
    for z in (9,10,11,12,13,14,16,18,20,24,30,40):
        font=ImageFont.truetype(fn,z)
        for k,(fg,bg,btn,edge) in enumerate((((0,0,0),(240,240,240),(225,225,225),(160,160,160)),((235,235,235),(40,40,45),(60,60,66),(110,110,120)))):
            im=Image.new("RGB",(z*34+40,z*16+70),bg); d=ImageDraw.Draw(im)
            for i,t in enumerate(LABELS):
                x,y=12+(i%3)*z*11,10+(i//3)*z*5; w=d.textlength(t,font=font)
                if i in (1,2,4,5,6): d.rounded_rectangle((x-6,y-5,x+w+6,y+z*1.4+3),4,fill=btn,outline=edge)
                d.text((x,y),t,font=font,fill=fg)
            name=f"made_{short}_{z}_{'light' if k==0 else 'dark'}.png"; im.save("pics/"+name); cases.append([name,None,LABELS])
REAL=[c for c in cases if not c[0].startswith("made")]; MADE=[c for c in cases if c[0].startswith("made")]
MARGINS=(8,10,12,14,16); CLEAN={}
def job(k):
    (f,box,want),M=k; im=Image.open("pics/"+f).convert("RGB"); im=im.crop(box) if box else im; return clean(im,"C",M)
def judge(got,want):
    joined=" | ".join(got); miss=[]
    for x in sorted(want,key=len,reverse=True):
        if x in joined: joined=joined.replace(x,"",1)
        else: miss.append(x)
    return miss,[x.strip() for x in joined.split("|") if x.strip()]
KEYS=[("wx-linear",2),("wx-linear",2.5),("wx-linear",3),("wx-spline",2),("wx-spline",2.5),("wx-spline",3),("wx-spline",4),("cubic",2),("cubic",2.5),("lanczos",2.5)]
todo=[(c,M) for c in REAL for M in MARGINS]+[(c,12) for c in MADE]
def one(key):
    return key,[read(job(t),key[1],11,key[0]) for t in todo]
with ThreadPoolExecutor(4) as pool: table=dict(pool.map(one,KEYS))
n=len(REAL)*len(MARGINS); print("real pictures",len(REAL),"with",len(MARGINS),"margins, texts",sum(len(c[2]) for c in REAL)*len(MARGINS),"; made pictures",len(MADE),"texts",sum(len(c[2]) for c in MADE))
def tell(name,got):
    res=[judge(g,t[0][2]) for g,t in zip(got,todo)]
    none=sum(1 for g,t in zip(got,todo) if t[0][2] and not g and not t[0][0].startswith("made"))
    print("RESULT",name,"real missing",sum(len(a) for a,b in res[:n]),"extra",sum(len(b) for a,b in res[:n]),"nothing read",none,"; made missing",sum(len(a) for a,b in res[n:]),"extra",sum(len(b) for a,b in res[n:]))
    return res
results={k:tell(k,table[k]) for k in KEYS}
for a in KEYS:
    for b in KEYS:
        if a!=b and a[0]!=b[0] and a[0].startswith("wx") and b[0].startswith("wx"): tell(("first",a,"and if nothing",b),[x or y for x,y in zip(table[a],table[b])])
for k in KEYS:
    print("DETAIL",k); by=collections.Counter()
    for (miss,more),((f,box,want),M) in list(zip(results[k],todo))[:n]:
        if miss or more: by[(f,"part" if box else "whole",tuple(miss),tuple(more))]+=1
    for x,c in sorted(by.items()): print("   ",c,x)
