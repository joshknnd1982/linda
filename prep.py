# run from src/linda: crops of the real screenshots, with the parts that a key changed
import sys, glob, re, json, os
sys.argv=["x"]
src=open("../../try_move.py",encoding="utf-8").read().split("def menu(")[0]; exec(src)
T={"java-ask":["Delete the old letters?","No","Yes"],"java":["Good morning","Send it"],"xmessage":["The printer is out of paper","Okay","Cancel"],
"tk":["Letter","Good morning","Send it","Throw away"],"tk-message":["The disk is almost full. Delete","some files?","OK"],
"fixture-controls":["Delete the old letters?","Keep the letters","Throw them away"],"fixture-menu":["Start a new journey","Continue the journey","Choose the language"],"game":["Space game","New game","Load game","Options"]}
P={"java-ask":["No"],"java":["Send it","","Send it"],"tk":["","Send it","Throw away","","","Print letter","Throw away"],"fixture-controls":["Throw them away","Keep the letters","Throw them away"],"fixture-menu":["Continue the journey","Choose the language","Continue the journey"],"game":["Load game","Options"]}
os.makedirs("../../ocrtry/pics",exist_ok=True); out=[]
for f in sorted(glob.glob("../../shots/shots-*/*.txt")):
    name=f.replace("\\","/").split("/")[-1][:-4]; g=open(f).read(); v=dict(re.findall(r"(\w+)=(-?\d+)",g)); base=f[:-4]
    fr=[Image.open(x).convert("RGB") for x in sorted(glob.glob(base+"_*.png"))]
    x,y,w,h=(int(v[k]) for k in ("X","Y","WIDTH","HEIGHT")) if v else (0,0,*fr[0].size)
    X,Y=x,y; fr=[i.crop((x,y,x+w,y+h)) for i in fr]; last=[]
    for i,im in enumerate(fr):
        im.save(f"../../ocrtry/pics/{name}_{i}.png")
        if name!="tk" or i<5: out.append([f"{name}_{i}.png",None,T[name]])
        if i:
            a,b=pic(fr[i-1]),pic(im)
            if name=="tk" and i in (5,6): a=a if i==5 else m._Picture(a.area,(R(431,344,534,390),),a.pixels); b=m._Picture(b.area,(R(431,344,534,390),),b.pixels)
            if name=="tk" and i==7: a=m._Picture(a.area,(R(431,344,534,390),),a.pixels)
            parts=m._changedParts(a,b,last) or []; last=parts or last
            for q in parts:
                want=P.get(name,[""]*9)[i-1]; want=[want] if want else []
                if name=="tk" and i==5: want=["Open letter","Print letter"]
                out.append([f"{name}_{i}.png",[q[0]-X,q[1]-Y,q[2]-X,q[3]-Y],want])
json.dump(out,open("../../ocrtry/cases.json","w"),indent=0); print(len(out)); print([c for c in out if c[1]])
