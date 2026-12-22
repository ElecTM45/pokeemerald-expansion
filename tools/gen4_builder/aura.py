"""Arma un personaje con las piezas del paquete Gen 4 de Top Down Sprite Maker (mismas reglas que su manifest.tds).

    aura.py CARPETA_DEL_PAQUETE graphics/object_events/pics/people/may_gen4.png
"""
import colorsys, sys
from PIL import Image
B=sys.argv[1].rstrip('/')+'/bases/'  # carpeta del paquete, que no va en el repositorio
hx=lambda s:tuple(int(s[i:i+2],16) for i in (0,2,4))
CL=[['f08080','f8b0b0','c84848','703030'],['f0b880','f8d4b0','c88848','705030'],['f0f080','f8f8b0','c8c848','707030'],['b8f080','d4f8b0','88c848','507030']]
SK=['b8f8b8','98e898','70d870','557840','364030'];HA=['b0b0f8','8080f0','4848c8','303070'];IR=['ff0000','884848'];EW=['00ffff','a8d8d8']
def tint(inp,base,c):
    f=lambda t:colorsys.rgb_to_hsv(*[v/255 for v in t]); i,b,k=f(inp),f(base),f(c)
    return tuple(round(v*255) for v in colorsys.hsv_to_rgb(k[0],min(1,k[1]*i[1]/b[1]),min(1,k[2]*i[2]/b[2])))
def recolor(im,groups):
    m={}
    for tones,c in groups:
        for j,t in enumerate(tones): m[hx(t)]=tint(hx(t),hx(tones[0]),hx(c)) if isinstance(c,str) else hx(c[j])
    im=im.convert('RGBA'); im.putdata([(0,0,0,0) if p[3]==0 else m.get(p[:3],p[:3])+(255,) for p in im.getdata()]); return im
def load(d,n,g): return recolor(Image.open(f'{B}{d}/{n}.png'),g)
def mask(im,mk):
    im=im.copy(); q=im.load(); k=mk.convert('RGBA').load()
    for y in range(im.height):
        for x in range(im.width):
            if k[x,y][3]: q[x,y]=(0,0,0,0)
    return im
def cloth(cs): return list(zip(CL,cs))
def build(c, extra=None):
    sk=(SK,c['skin']); head=Image.new('RGBA',(160,32)); back=head.copy()
    hg=cloth(c.get('acc',[]))+[sk,(HA,c['hair'])]
    hair=load('hair',c['hairstyle'],hg); hb=load('hair-back',c['hairstyle'],hg); hf=load('hair-front',c['hairstyle'],hg)
    if c.get('hat'):
        hat=load('hat',c['hat'],cloth(c['hatc'])); hbk=load('hat-back',c['hat'],cloth(c['hatc']))
        hair=mask(hair,Image.open(f"{B}hat-mask/{c['hat']}.png")); hb=mask(hb,Image.open(f"{B}hat-back-mask/{c['hat']}.png")); back.alpha_composite(hbk)
    back.alpha_composite(hb)
    head.alpha_composite(load('head',c['head'],[sk])); eyes=load('eyes',c['eyes'],[sk,(HA,c['brow']),(IR,c['iris']),(EW,'e8e8f8')])
    head.alpha_composite(eyes.crop((0,0,128,32))); head.alpha_composite(eyes.crop((0,0,32,32)),(128,0))
    head.alpha_composite(hair)
    if c.get('hat'): head.alpha_composite(hat)
    head.alpha_composite(hf)
    if extra: extra(head,back)
    p='sm' if c['body']=='small-body' else 'av'
    body=load('body',c['body'],[sk])
    parts=[load(f'{p}-{k}',c[k][0],cloth(c[k][1])) for k in ('bottom','shoes','top') if k in c]
    order=['top','bottom','shoes']; parts=[load(f'{p}-{k}',c[k][0],cloth(c[k][1])) for k in order if k in c]
    comp=1 if p=='sm' else 0
    out={}
    for r,d in enumerate('SWEN'):
        for f,x in (('stand',0),('step1',1),('step2',2)):
            s=Image.new('RGBA',(48,48)); y=8+comp+(1 if f=='stand' else 0)
            s.alpha_composite(back.crop((r*32,0,r*32+32,32)),(8,y))
            box=(x*48,r*48,x*48+48,r*48+48); s.alpha_composite(body.crop(box))
            for q in parts: s.alpha_composite(q.crop(box))
            s.alpha_composite(head.crop((r*32,0,r*32+32,32)),(8,y)); out[d,f]=s
    return out

# Aura (May): piezas del paquete, con el pañuelo, los guantes y la riñonera de su sprite de Esmeralda
PAL=['73c5a4','ffdecd','eebba4','cd8373','7b5a52','4a3139','a46a52','6ad541','41ac20','ffffff','cdcdde','ff625a','c54141','293941','3860b0','000000']
C=dict(o='4a3139',g='6ad541',G='41ac20',w='ffffff',e='cdcdde',s='7b5a52',h='a46a52',k='000000',r='c54141',R='ff625a',d='293941')
RED=['ff625a','ff625a','c54141','4a3139']; DARK=['293941','293941','293941','000000']
skin=['ffdecd','eebba4','cd8373','7b5a52','4a3139']
A=dict(skin=skin,hair=['a46a52','a46a52','7b5a52','4a3139'],brow='704020',iris=['3860b0','293941'],head='round-head',eyes='lashes',body='small-body',hairstyle='framed',
  top=('vest',[RED,DARK]),bottom=('shorts',[DARK]),shoes=('simple',[['c54141','ff625a','c54141','4a3139']]*2))
# pañuelo y moño (col 0 = columna 6 de la cabeza); fila inicial 3
S='''...oooo.....oooo...
..oggggoooooggggo..
..oggGGogggggoGGggo
...oGGogggggoGGo...
...oogggggggwwoo...
...GggggggwwwwwG...
...GGeewwwwwwweG...
....sssssssssss....'''.split('\n')
S[2]='..oggGGogggoGGggo..'
N='''...oooo.....oooo...
..oggGGoooooGGggo..
..ogGGGoogooGGGgo..
...oGGGoGGGoGGGo...
...GoooogGgooooG...
...wGGGGoooGGGGw...
...wwGGGGgGGGGww...
....wwGGGGGGGww....
......oGGGGGo......
........ooo........'''.split('\n')
W='''..............oooo....
........oooooogggGoo..
......oogggggwoGGGgggo
.....ogggggggweoGGGGo.
....oggggggwwwweoGGo..
....ogggwwwwwwweGoo...
....wwwwwwweeessss....
....sssssssssss.......'''.split('\n')
HAIR={hx('a46a52'),hx('7b5a52')}
def scarf(head,back):
    for r,rows in ((0,S),(1,W),(3,N)):
        cell=head.crop((r*32,0,r*32+32,32)); q=cell.load()
        for y,row in enumerate(rows):
            for x,c in enumerate(row):
                if c=='.': continue
                p=q[x+6,y+3]
                if y<4 or (r==1 and x>=15) or p[:3] in HAIR: q[x+6,y+3]=hx(C[c])+(255,)
        head.paste(cell,(r*32,0))
        if r==1: head.paste(cell.transpose(0),(64,0))
def make():
    o=build(A,scarf); SK_={hx(s) for s in skin[:3]}
    RD={hx('ff625a'),hx('c54141')}; DK={hx('293941')}
    for (d,f),im in o.items():
        q=im.load(); up=0 if f=='stand' else 1
        at=lambda x,y:q[x+11,y+10]
        def put(x,y,c): q[x+11,y+10]=hx(C[c])+(255,)
        for y in range(20,26):        # guantes blancos: las manos (no las piernas)
            for x in range(28):
                if at(x,y)[3] and at(x,y)[:3] in SK_ and glove(d,f,x,y): put(x,y,'w' if at(x,y)[:3]==hx(skin[0]) else 'e')
        if d=='S':
            for x in range(28):       # cinturón
                if at(x,23-up)[:3] in RD: put(x,23-up,'g' if 11<=x<=13 else 'G')
        if d=='N':                    # riñonera
            for y,row in ((21,'..GGGGG..'),(22,'.GgggggG.'),(23,'..gGGGg..')):
                for x,c in enumerate(row):
                    if c!='.' and (at(x+8,y)[:3] in RD|DK): put(x+8,y,c)
        if d in 'WE':
            for y in (22,23):
                for x in range(28):
                    b=x if d=='W' else 24-x
                    if b>=14 and at(x,y)[3] and at(x,y)[:3] in RD|DK: put(x,y,'g' if y==22 else 'G')
    return o
def glove(d,f,x,y):
    if d in 'SN': return y>=(22 if f=='stand' else 20) and (x<=7 or x>=17)
    return y<=24-(f!='stand')
def quant(im):
    P=[hx(p) for p in PAL]; bad=set()
    out=Image.new('P',im.size,0); out.putpalette([v for p in P for v in p])
    M={p:i for i,p in enumerate(P) if i}
    d=[]
    for p in im.convert('RGBA').get_flattened_data():
        if p[3]==0: d.append(0); continue
        if p[:3] not in M: bad.add('%02x%02x%02x'%p[:3])
        d.append(M.get(p[:3]) or min(range(1,16),key=lambda i:sum((a-b)**2 for a,b in zip(P[i],p[:3]))))
    out.putdata(d); return out,bad
if __name__=='__main__':
    o=make(); sheet=Image.new('P',(288,32),0); sheet.putpalette([v for p in PAL for v in hx(p)])
    order=[('S','stand'),('N','stand'),('W','stand'),('S','step1'),('S','step2'),('N','step1'),('N','step2'),('W','step1'),('W','step2')]
    for i,k in enumerate(order): sheet.paste(quant(o[k])[0].crop((8,7,40,39)),(i*32,0))
    sheet.save(sys.argv[2],bits=4)
