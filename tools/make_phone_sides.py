# tools/make_phone_sides.py <out.png>: draws what an ultrawide display (--screen_ratio) shows left and right of the
# phone (src/phone_sides.cpp). The game's phone is one 16:9 picture that stops in the middle of its pad and of its
# maker's name; this goes on from there after the real handset (a Sony Ericsson C902 on its side): the shortcut and C
# keys, the trim and the 1 2 3 keys on the left, the rest of the casing and the phone's end on the right.
#
# Our own art, with nothing from the game's files in it. The pad's other half is not here: the picture is see-through
# there but for a shade, and the game mirrors its own.
#
# Units: the game's 1280x720 stage. Out: 512x1024 (1024 px = 720 units, both ways): x 0-320 is the 224 units left of
# the phone's picture, 324-512 the 132 right of it, with their inner edges repeated in between (filtering).
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

H, W2, SIDE, K = 720, 1728, 224, 2      # drawn as one wide picture at twice the size, cut up at the end
out = np.zeros((H * K, W2 * K, 4), np.float32)
out[..., 3] = 255
s = SIDE * K
rng = np.random.default_rng(5)
yy = np.arange(H * K) / K


def G(x): return int(round(x*K))
def fill(x0,x1,y0,y1,fn):                                   # fn(x array 0..1, y px array)->grey
    X0,X1,Y0,Y1=G(x0),G(x1),G(y0),G(y1)
    xs=(np.arange(X0,X1)+.5-X0)/(X1-X0); ys=(np.arange(Y0,Y1)+.5)/K
    g=fn(xs[None,:],ys[:,None])*np.ones((Y1-Y0,X1-X0)); g=g+rng.normal(0,.7,g.shape)
    out[Y0:Y1,X0:X1,:3]=g[...,None]*np.array([1,1,1.0])
PAD0,PAD1=203,516
# everything left of the pad's rim starts as dark casing
fill(0,133,0,720,lambda x,y:9+3*x)
# third row (shortcut key / C key): the soft keys' mirrored place without their slots
for y0,y1,end in((0,PAD0,0),(PAD1,720,1)):
    sheen=(lambda y:np.clip(1-y/115,0,1)) if end==0 else (lambda y:np.clip(1-(720-y)/115,0,1))
    fill(135,147,y0,y1,lambda x,y:8+0*x)
    fill(147,224,y0,y1,lambda x,y:25+7*x+13*sheen(y)*(0.4+0.6*x))
    fill(147,149,y0,y1,lambda x,y:58+20*sheen(y)); fill(222.5,224.5,y0,y1,lambda x,y:6+0*x)
    fill(224.5,227.5,y0,y1,lambda x,y:84+10*sheen(y))
    # the bright trim under the row
    fill(112,133,y0,y1,lambda x,y:(70+34*np.sin(np.pi*x)**.8)*(.78+.3*sheen(y)))
    fill(133,135,y0,y1,lambda x,y:4+0*x)
# the pad's place: see-through, with a shade that fades away from the picture's edge (its light comes from the right)
Y0, Y1, X0 = G(PAD0), G(PAD1), G(128)
near = np.clip(1 - (s - np.arange(X0, s)) / (88 * K), 0, 1) ** 1.5
# measured in the game (24 Dec) so that both halves meet at the same brightness: down the pad, in units
shade = np.interp(yy[Y0:Y1], [207, 211, 216, 221, 227, 232, 240, 264, 272, 278, 297, 420, 436, 450, 470, 485],
                  [0, .35, .54, .55, .42, .21, .17, .19, .14, .09, .08, .04, .03, .06, .02, 0])
out[Y0:Y1, X0:s, :3] = 0
out[Y0:Y1, X0:s, 3] = 255 * shade[:, None] * near[None, :]
# grooves between the pad's block and the number keys
fill(100,112,0,720,lambda x,y:7+0*x); fill(98.5,100.5,0,720,lambda x,y:44+0*x); fill(88,98.5,0,720,lambda x,y:12+0*x); fill(86.5,88.5,0,720,lambda x,y:34+0*x)
# number row: bright upper lip, black glossy keys, a gap between keys
keys=((0,205),(231,489),(515,720))
fill(0,86,0,720,lambda x,y:5+0*x)
for i,(y0,y1) in enumerate(keys):
    c0,c1=(y0-60 if i==0 else y0),(y1+60 if i==2 else y1)
    edge=lambda y:np.clip(np.minimum(y-c0,c1-y)/9,0,1)
    fill(70,85,y0,y1,lambda x,y:(66+44*np.sin(np.pi*x)**.7)*(.35+.65*edge(y)))
    fill(3,70,y0,y1,lambda x,y:(15+12*x**2)*(.5+.5*edge(y)))
    fill(1,3,y0,y1,lambda x,y:36*edge(y)+4)
for y in(205,489): 
    fill(8,82,y+8,y+18,lambda x,yy_:14+20*np.sin(np.pi*x))
# ---- glyphs, drawn upright as you'd hold the phone, then turned
Q=4*K; gl=Image.new('L',(720*Q,272*Q),0); d=ImageDraw.Draw(gl)
def P(pts,w,v=255,closed=False):
    p=[(u*Q,t*Q) for u,t in pts]; 
    if closed: p.append(p[0])
    d.line(p,fill=v,width=int(w*Q),joint='curve'); r=w*Q/2
    for x,y in p: d.ellipse((x-r,y-r,x+r,y+r),fill=v)
def rr(u,t,w,h,r): # rounded polyline helper corners
    return [(u+r,t),(u+w-r,t),(u+w,t+r),(u+w,t+h-r),(u+w-r,t+h),(u+r,t+h),(u,t+h-r),(u,t+r)]
B=170
# shortcut: two sheets and an arrow (x 160..198 -> d 74..112)
P([(63,84),(63,76),(97,76),(97,100),(88,100)],3.2,B); P(rr(52,86,34,24,2),3.2,B,True)
P([(62,103),(73,93)],3.2,B); P([(65,92),(74,92),(74,101)],3.2,B)
# C
P([(667,83),(662,78),(650,78),(643,85),(643,101),(650,108),(662,108),(667,103)],4.2,B)
T0,T1=213,252
P([(21,T0+7),(31,T0),(31,T1)],5,205)                                                  # 1
P([(305,T0),(330,T0),(336,T0+6),(336,T0+14),(330,T0+19),(311,T0+19),(305,T0+25),(305,T1),(337,T1)],5,205)   # 2
P([(578,T0),(604,T0),(610,T0+6),(610,T0+13),(604,T0+19),(588,T0+19)],5,205); P([(604,T0+19),(610,T0+25),(610,T1-6),(604,T1),(578,T1)],5,205) # 3
P(rr(76,T0+14,34,23,2),3,B,True); P([(77,T0+16),(93,T0+27),(109,T0+16)],3,B)              # voicemail: envelope + tape
P(rr(114,T1-10,8,8,3),2.6,B,True); P(rr(127,T1-10,8,8,3),2.6,B,True); P([(118,T1-1),(131,T1-1)],2.6,B)
f=ImageFont.truetype([l for l in subprocess.run(['fc-match','-f','%{file}','Inter Display:style=Regular'],capture_output=True,text=True).stdout.split('\n')][0],int(37*Q))
for t,u in(('ABC',366),('DEF',638)):
    im=Image.new('L',(400*Q,60*Q),0); ImageDraw.Draw(im).text((4*Q,6*Q),t,font=f,fill=B); b=im.getbbox(); im=im.crop(b)
    im=im.resize((int(im.width*.86),im.height),Image.LANCZOS); gl.paste(im,(int(u*Q),int(T1*Q+2*Q-im.height)),im)
gl=gl.transpose(Image.ROTATE_270).resize((272*K,720*K),Image.LANCZOS)      # clockwise
g=np.asarray(gl).astype(np.float32)/255
g=g[:,:s]; tint=np.array([176,177,180.]); 
sh=np.roll(g,(K,K),(0,1)); out[:,:s,:3]*=(1-.35*sh)[...,None]; out[:,:s,:3]=out[:,:s,:3]*(1-g[...,None])+tint*g[...,None]
# ---- right: the casing goes on past the lettering, then the phone's end
e = s + 1280 * K
t = yy / 720
casing = np.polyval([-83.1, 109.5, -37.1, 22.1, 49.8], t)[:, None] * np.ones(3)
PANEL, END = 1576, 1612
for X in range(e,W2*K):
    x=X/K
    if x<PANEL: v=casing*(1-.10*((x-1504)/(PANEL-1504)))+rng.normal(0,1.3,(H*K,1))
    elif x<PANEL+3: v=np.full((H*K,3),9.)
    elif x<END:
        t=(x-PANEL-3)/(END-PANEL-3); lum=16+96*np.exp(-((t-.62)/.17)**2)+30*np.exp(-((t-.12)/.07)**2)
        lum*=1-np.clip((t-.86)/.14,0,1)*.9; v=np.repeat((lum*(.80+.35*np.exp(-((yy-250)/260)**2)))[:,None],3,1)
    else: v=np.full((H*K,3),3.*np.exp(-(x-END)/25))
    out[:,X,:3]=v
# lettering: the strokes the picture's edge cut off (u0,u1 along the text; v from the cut)
le=Image.new('L',(140*Q,720*Q),0); L=ImageDraw.Draw(le);
def cap(u0,u1,v1=3.4,r=4):   # the top stroke's missing part, rounded outside
    L.rounded_rectangle((-12*Q,u0*Q,v1*Q,u1*Q),radius=r*Q,fill=255); 
for u0,u1 in((178.5,212.5),(219,251.5),(354,374),(396,422.5),(428.5,457.5),(464.5,494),(501,533.5),(540,573.5)): cap(u0,u1)
for u0,u1 in((259,267),(283.2,291),(380,388)): cap(u0,u1,3.4,.6)
L.rounded_rectangle((6.6*Q,380*Q,11.6*Q,388*Q),radius=1*Q,fill=255)
for u0,u1,h in((137.8,171,8),(313.2,345,8)):       # S and E: the left stroke up to the top one
    L.rounded_rectangle((-12*Q,u0*Q,11.8*Q,u1*Q),radius=5*Q,fill=255); L.rounded_rectangle((-20*Q,(u0+h)*Q,4.8*Q,(u1+30)*Q),radius=3*Q,fill=0)
# the block above cleared what the E's and S's neighbours have: draw those again
for u0,u1 in((178.5,212.5),(354,374)): cap(u0,u1)
L.rectangle((-12*Q,0,-0.01*Q,720*Q),fill=0)
m=np.asarray(le.resize((140*K,720*K),Image.LANCZOS)).astype(np.float32)/255
reg=out[:,e:e+m.shape[1],:3]
out[:,e:e+m.shape[1],:3]=reg*(1-m[...,None])+(casing[:,None]+16+rng.normal(0,1.2,m.shape)[...,None])*m[...,None]

# ---- the texture
def part(x0, x1, w):
    p = out[:, round(x0 * K):round(x1 * K)].clip(0, 255).copy()
    p[..., :3] *= p[..., 3:] / 255                      # scaled with the colour weighted by its opacity
    chans = [np.asarray(Image.fromarray(p[..., c]).resize((w, 1024), Image.LANCZOS)) for c in range(4)]
    q = np.stack(chans, -1).clip(0, 255)
    q[..., :3] /= np.maximum(q[..., 3:], 1) / 255
    return q
tex = np.zeros((1024, 512, 4), np.float32)
tex[:, :320] = part(0, 224, 320)
tex[:, 324:] = part(1504, 1504 + 188 * 720 / 1024, 188)
tex[:, 320:322], tex[:, 322:324] = tex[:, 319:320], tex[:, 324:325]
Image.fromarray((tex.clip(0, 255) + .5).astype(np.uint8), 'RGBA').save(sys.argv[1])
