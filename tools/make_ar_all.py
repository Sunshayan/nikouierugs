#!/usr/bin/env python3
"""Build the AR (augmented reality) "View in your room" models for every carpet that can have one.

  python3 tools/make_ar_all.py            build what is missing
  python3 tools/make_ar_all.py --all      rebuild everything (except the hand-made ones in KEEP)

For each premium or modern carpet with a full size in cm that is not sold:
  1. cut the flat photo (img/<id>-full.jpg, else -view.webp, else -list.webp) to the woven edges, fringes off;
  2. compare the cut's proportions with the listed size. More than 10% apart = the listed length is kept
     and the width is taken from the photo (Shayan's rule, 14 Dec 2026); these are listed in data/ar-skipped.json;
  3. write ar/<id>.glb and ar/<id>.usdz at exactly the listed size (tools/make_ar.py);
  4. rewrite `const AR={...}` in index.html so the button shows on those carpets.
Needs: numpy, Pillow, usd-core, qrcode.
"""
import json,re,os
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')
def load():
    s=open(R+'/index.html',encoding='utf-8').read()
    C=json.loads(re.search(r'const C=/\*DATA\*/(\[.*?\]);?\n',s,re.S).group(1))
    o=json.load(open(R+'/data/overrides.json'))
    by={c['id']:c for c in C}
    for i,e in o['edit'].items():
        if i in by: by[i].update(e)
    for c in o['add']:
        if c and c.get('id'): by[c['id']]=c
    for i in o['remove']: by.pop(i,None)
    return by
def size(c):
    m=re.findall(r'(\d+(?:\.\d+)?)',(c.get('size') or '').replace(',','.'))
    if len(m)>=2 and 'cm' in c['size']: return float(m[0]),float(m[1])
    return None
def photo(c):
    for suf in ('-full.jpg','-view.webp','-list.webp'):
        p=f"{R}/img/{c['id']}{suf}"
        if os.path.exists(p): return p

import sys, tempfile
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_ar
KEEP={"0403":[270,350]}   # made by hand; never rebuilt here
TOL=0.10; LONG=1000; Q=74
# Cuts set by eye where the automatic cut left fringe or background in (fractions of the photo: left, top, right, bottom).
CROP={"9a95":(.02,.172,.985,.80),"s7044":(.157,.11,.84,.89),"1087":(.026,.073,.972,.92),"s0469":(.027,.163,.92,.888),
      "sf30":(.057,.096,.946,.908),"sf42":(.015,.054,.97,.938),"s1648":(.01,.10,.99,.875),"6518":(.03,.075,.97,.92),
      "s7032":(.014,.08,.99,.90),"s7041":(.01,.04,.99,.927)}
def edges(frac,thr,n):
    k=max(3,int(n*0.008)); sm=np.convolve(frac,np.ones(k)/k,mode='same'); idx=np.where(sm>thr)[0]
    return (int(idx[0]),int(idx[-1])) if len(idx) else None
def autocrop(p,thr=0.5):
    im=Image.open(p)
    if im.mode in('RGBA','LA','P'):
        im=im.convert('RGBA'); bgc=Image.new('RGBA',im.size,(255,255,255,255)); im=Image.alpha_composite(bgc,im)
    im=im.convert('RGB'); a=np.asarray(im).astype(int); H,W,_=a.shape
    lum=a.mean(2); sat=a.max(2)-a.min(2)
    b=max(2,int(min(H,W)*0.012))
    ring=np.concatenate([a[:b].reshape(-1,3),a[-b:].reshape(-1,3),a[:,:b].reshape(-1,3),a[:,-b:].reshape(-1,3)])
    bg=np.median(ring,0); flat=float((np.abs(ring-bg).max(1)<22).mean())   # share of the border that is plain background
    full=(0,0,W,H)
    isflat=not(flat<0.45 or bg.mean()<150 or (bg.max()-bg.min())>45)
    strong=((sat>55)|(lum<135))
    if isflat: strong&=(np.abs(a-bg).max(2)>40)
    x0,x1,y0,y1=0,W-1,0,H-1
    for _ in range(3):
        sub=strong[y0:y1+1,x0:x1+1]
        r=edges(sub.mean(1),thr,H); c=edges(sub.mean(0),thr,W)
        if not r or not c: return im,full,bg,'nofind'
        y0,y1=y0+r[0],y0+r[1]; x0,x1=x0+c[0],x0+c[1]
    if (x1-x0)*(y1-y0)<(0.25 if isflat else 0.72)*W*H: return im,full,bg,'small'
    if not isflat: x0,x1=0,W-1   # tight photo: only the fringes at top and bottom come off
    return im,(x0,y0,x1+1,y1+1),bg,'ok' if isflat else 'trim'

def main():
    by=load(); AR=dict(KEEP); skipped=[]; built=0
    ard=os.path.join(R,'ar')
    for i,c in by.items():
        if i in KEEP: continue
        z=size(c)
        if not z or c.get('sold'): continue
        im,box,bg,how=autocrop(photo(c))
        if how!='ok' and ('modern' in ((c.get('design') or '')+(c.get('type') or '')).lower() or c.get('shop')=='Forouzan'): box=(0,0)+im.size
        if i in CROP: f=CROP[i]; box=(round(f[0]*im.width),round(f[1]*im.height),round(f[2]*im.width),round(f[3]*im.height))
        cw,ch=box[2]-box[0],box[3]-box[1]; r=cw/ch; lo,hi=min(z),max(z)
        w,l=(lo,hi) if r<=1 else (hi,lo)
        err=r/(w/l)-1
        if abs(err)>TOL:
            # Shayan, 14 Dec 2026: keep the listed length, take the width from the photo's proportions
            long=hi; short=round(long*min(r,1/r))
            w,l=(short,long) if r<=1 else (long,short)
            skipped.append((i,c.get('en'),c.get('size'),round(err,3),f'{int(w)} x {int(l)}'))
        AR[i]=[int(w),int(l)]
        if '--all' not in sys.argv and os.path.exists(f'{ard}/{i}.glb') and os.path.exists(f'{ard}/{i}.usdz'): continue
        t=im.crop(box); k=LONG/max(t.size)
        if k<1: t=t.resize((round(t.width*k),round(t.height*k)),Image.LANCZOS)
        f=tempfile.mktemp(suffix='.jpg'); t.save(f,quality=Q,optimize=True)
        make_ar.glb(f'{ard}/{i}.glb',w/100,l/100,0.008,f); make_ar.usdz(f'{ard}/{i}.usdz',w/100,l/100,0.008,f); os.remove(f); built+=1
    import qrcode   # desktop visitors get a QR code that opens the carpet's page on their phone
    for i in AR:
        q=f'{ard}/{i}-qr.png'
        if not os.path.exists(q): qrcode.make('https://nikouierugs.com/#carpet-'+i,box_size=6,border=2).save(q)
    p=os.path.join(R,'index.html'); s=open(p,encoding='utf-8').read()
    s2,n=re.subn(r'const AR=\{.*?\};','const AR='+json.dumps(dict(sorted(AR.items())),separators=(',',':'))+';',s,count=1)
    assert n==1; open(p,'w',encoding='utf-8').write(s2)
    json.dump({'derived_width':skipped},open(os.path.join(R,'data','ar-skipped.json'),'w'),ensure_ascii=False,indent=1)
    print('with AR',len(AR),'built now',built,'width taken from photo',len(skipped))
    for x in skipped: print(' ',x)
if __name__=='__main__': main()
