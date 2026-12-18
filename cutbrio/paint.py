"""Reusable clip-local presets. Time is measured at the project's output frame rate."""
from math import cos, sin, pi, tau, radians, exp, hypot, floor, ceil
from random import Random
from PIL import Image, ImageOps, ImageFilter as flt, ImageDraw, ImageChops as ch, ImageEnhance
from .fields import field
from .raster import warp, BIC
from .presets import at, active, reference, TEMPORAL
from .instances import particles, fragments, letters

CLEAR=(0,0,0,0)


def clamp(x):
    return min(1,max(0,x))


def smooth(x):
    x=clamp(x)
    return x*x*(3-2*x)


def noise(seed,u):
    i=floor(u)
    a,b=(Random(seed+j*982451653).uniform(-1,1) for j in (i,i+1))
    return a+(b-a)*smooth(u-i)


def move(img,x=0,y=0,z=1,angle=0,anchor=None,sy=None,skew=0):
    """One resampling pass for translation, scaling and rotation around a pivot."""
    w,h=img.size
    cx,cy=anchor or (w/2,h/2)
    if x==y==angle==skew==0 and z==1 and sy in (1,None):return img
    a,b=cos(radians(angle)),sin(radians(angle))
    zy=sy if sy is not None else z
    A=(a+b*skew)/z
    B=(b-a*skew)/z
    D=-b/zy
    E=a/zy
    return img.transform(img.size,Image.Transform.AFFINE,
            (A,B,cx-A*(cx+x)-B*(cy+y),D,E,cy-D*(cx+x)-E*(cy+y)),BIC)


def opacity(img,amount):
    out=img.copy()
    out.putalpha(img.getchannel("A").point(lambda a:a*clamp(amount)))
    return out


def colored(img,rgb):
    out=Image.new("RGBA",img.size,rgb)
    out.putalpha(img.getchannel("A"))
    return out


def blur(img,r):
    if r<.05:return img
    return img.convert("RGBa").filter(flt.GaussianBlur(r)).convert("RGBA")


def soft(img,rgb,amount,radius,offset=(0,0)):
    under=Image.new("RGBA",img.size,rgb)
    under.putalpha(img.getchannel("A").filter(flt.GaussianBlur(radius)).point(lambda a:a*amount))
    layer=Image.new("RGBA",img.size)
    layer.alpha_composite(under,offset)
    layer.alpha_composite(img)
    return layer


def stroke(img,rgb,width):
    under=Image.new("RGBA",img.size,rgb)
    # Repeated small kernels are much cheaper than a large rank filter.
    mask=img.getchannel("A")
    for _ in range(max(1,round(width))):
        mask=mask.filter(flt.MaxFilter(3))
    under.putalpha(mask)
    return Image.alpha_composite(under,img)


def gradient(img,a,b):
    strip=Image.new("RGB",(256,1))
    strip.putdata([tuple(round(x+(y-x)*n/255) for x,y in zip(a,b)) for n in range(256)])
    out=strip.resize(img.size)
    out.putalpha(img.getchannel("A"))
    return out


def matte(ref):
    alpha=ref.getchannel("A")
    return ref.convert("L") if alpha.getextrema()==(255,255) else alpha


def cut(img,ref):
    out=img.copy()
    out.putalpha(ch.multiply(matte(ref),img.getchannel("A")))
    return out


def pixelate(img,v):
    w,h=img.size
    return img.resize((max(1,round(w/v)),max(1,round(h/v))),Image.Resampling.BOX).resize(img.size,Image.Resampling.NEAREST)


def flip(img,t,other=None):
    w,h=img.size
    side=cos(pi*t)
    d=w*.5*max(.002,abs(side))
    b=h*.115*sin(pi*t)*(1 if side>=0 else -1)
    return warp(img if t<.5 or other is None else other,
                [(w/2-d,b),(w/2+d,-b),(w/2+d,h+b),(w/2-d,h-b)])


def camera(k,img,ref,t,p,track):
    w,h=img.size
    unit=min(w,h)
    e=smooth(t)
    sec=p["phase"]
    seed=p["seed"]
    cx,cy=p["center"]
    ax,ay=cx*w,cy*h
    bx,by=p.get("to",[.65,.45])
    x=y=a=0
    z=1
    if k==1:z=1+.12*e
    elif k==2:z=1+.24*(1-e)
    elif k==3:z,x=1.26,w*.12*(2*e-1)
    elif k==4:z,y=1.26,h*.12*(1-2*e)
    elif k==5:z,x,y=1.12+.25*e,-w*.09*e,h*.09*e*e
    elif k==6:return move(img,z=1+.65*e,anchor=(ax,ay))
    elif k==7:z,x,y=1.34,w*.15*cos(pi*e),h*.12*sin(pi*e)
    elif k==8:z,a=1+.5*e,12*e
    elif k==9:a=at([[0,-14],[.68,3],[1,0]],t,"smooth");z=1+abs(a)*.034
    elif k==10:z=1.04-.04*cos(sec*tau*.8)
    elif k==11:z,a=1.18,4*sin(sec*tau*.95)
    elif k==12:z,x,y=1.11,w*.032*sin(sec*4),h*.045*sin(sec*3)
    elif k==13:
        z=1.095
        x=w*.025*noise(seed,sec*5)
        y=h*.025*noise(seed+1,sec*6)
        a=1.1*noise(seed+2,sec*4)
    elif k==14:z,x=1.3,w*at([[0,-.14],[.55,.09],[.8,.036],[1,.05]],t,"smooth")
    elif k==15:
        r=sin(pi*t)**4
        return blur(move(img,(e-.5)*w*.4,z=1.46),unit*.019*r)
    elif k==16:z,a=1.17,Random(seed+p["frame"]).uniform(-4,4)
    elif k==17:z=1+.17*(1-exp(-4*t)*cos(15*t))
    elif k==18:
        z=1.58
        x=w*(.5-cx-(bx-cx)*e)*(z-1)
        y=h*(.5-cy-(by-cy)*e)*(z-1)
    elif k==19:
        x,y=-track[0],-track[1]
        z=1+max(abs(x)/w,abs(y)/h)*2.05
    elif k==20:
        back=move(ref,(e-.5)*w*.09,z=1.12)
        return Image.alpha_composite(back,move(img,(e-.5)*w*.29,z=1.06))
    elif k==21:return move(img,z=1.35,angle=(e-.5)*10,anchor=(.5*w,1.38*h))
    elif k==22:
        r=(e-.5)*.36
        return warp(img,[(r*w,0),(w-r*w,0),(w+r*w,h),(-r*w,h)])
    elif k==23:
        focal=1+.7*e
        back=move(ref,z=1.7/focal)
        return Image.alpha_composite(back,move(img,z=focal/(1+.63*e)))
    elif k==26:
        x=unit*.04*sin(t*22)*exp(-4*t)
        z=1+at([[0,0],[.16,.18],[.34,.10],[.72,.025],[1,0]],t)
    elif k==35:
        beats=p.get("beats")
        u=sec*2%1
        if beats:
            prev=max((f for f in beats if f<=p["frame"]),default=None)
            if prev is None:return img
            u=(p["frame"]-prev)/(.5*p["fps"])
        z=1+.2*exp(-6*u)
    elif k==36:
        y=h*at([[0,-.17],[.72,.14],[.84,.095],[1,.12]],t,"smooth")
        return blur(move(img,y=y,z=1.38),unit*.013*sin(t*pi)**3)
    else:raise KeyError(k)
    return move(img,x,y,z,a)


def transition(k,img,other,t,p,history):
    if t<=0:return img
    if t>=1:return other
    w,h=img.size
    unit=min(w,h)
    z=sin(t*pi)
    src=img if t<.5 else other
    if k==121:return Image.blend(img,other,t)
    if k in (122,123):
        return Image.blend(src,Image.new("RGBA",img.size,"black" if k==122 else "white"),1-abs(2*t-1))
    if k==134:return move(src,z=1+z*z*.94)
    if k==135:return move(src,z=1+1.9*z,angle=180*(t if t<.5 else t-1))
    if k==136:
        return field(42,move(src,x=w*.36*(t if t<.5 else t-1),z=1+.58*z),t,p,radius=.12*z**4)
    if k==137:
        y=h*at([[0,1],[.53,-.13],[.73,.05],[.9,-.016],[1,0]],t,"smooth")
        return Image.alpha_composite(img,move(other,y=y))
    if k==138:return pixelate(src,1+unit*.095*z**4)
    if k==139:return blur(Image.blend(img,other,smooth((t-.35)/.3)),unit*.06*z*z)
    if k==140:return flip(img,t,other)
    if k==148:return fragments(img,t,p,other)
    return field(k,img,t,p,other,history)


def aperture(size,center,r,feather=0,rect=False):
    mask=Image.new("L",size)
    x,y=center
    draw=ImageDraw.Draw(mask)
    (draw.rectangle if rect else draw.ellipse)((x-r,y-r,x+r,y+r),255)
    return mask.filter(flt.GaussianBlur(feather)) if feather else mask


def lights(k,img,other,t,p):
    w,h=img.size
    unit=min(w,h)
    rgb=p["rgb"]
    if k==56:
        from .filters import effect
        return effect(img,"F09",dict(radius=unit*.025,threshold=.72),None,None,None,0)
    if k==57:
        light=ch.screen(img.convert("RGB"),blur(img,unit*.028).convert("RGB"))
        light.putalpha(img.getchannel("A"))
        return Image.blend(img,light,.56)
    if k in (58,59,66):
        mask=Image.radial_gradient("L").resize(img.size).point(lambda v:v*(.58 if k==58 else .85))
        out=Image.composite(colored(img,(255,255,255) if k==58 else (0,0,0)),img,mask)
        if k==66:
            out=ImageOps.colorize(out.convert("L"),"#031206","#7bff81")
            out.putalpha(img.getchannel("A"))
            return field(k,out,t,p)
        return out
    if k==62:return soft(stroke(img,rgb,unit*.006),rgb,1,unit*.023)
    if k==63:return Image.composite(colored(img,(4,5,12)),colored(img,rgb),matte(other))
    if k in (64,65,80):
        from .filters import effect
        lum=ImageOps.grayscale(img)
        if k==64:out=ImageEnhance.Contrast(lum).enhance(1.25).convert("RGB")
        elif k==65:out=Image.blend(img.convert("RGB"),ImageOps.colorize(lum,"#362f42","#ffe5bb"),.46)
        else:out=img.copy()
        out.putalpha(img.getchannel("A"))
        return effect(out,"F13",dict(alls=68 if k==80 else 8,all_seed=p["seed"]),None,None,None,p["frame"])
    if k==67:
        out=ImageEnhance.Brightness(img).enhance(1+1.8*exp(-7*t))
        return Image.blend(out,colored(img,(255,255,255)),.48*exp(-7*t))
    if k==70:
        from .filters import direction
        base=img.convert("RGB")
        high=Image.composite(base,Image.new("RGB",img.size),img.convert("L").point(lambda x:clamp((x-180)/60)*255))
        for x,y in ((1,.4),(-1,-.4),(.4,-1),(-.4,1)):
            base=ch.screen(base,direction(high,x*.09*unit,y*.09*unit))
        base.putalpha(img.getchannel("A"))
        return base
    return field(k,img,t,p,radius=.69)

def graphic(k,img,t,p):
    w,h=img.size
    x,y=[v*n for v,n in zip(p["center"],img.size)]
    unit=min(w,h)
    rgb=p["rgb"]
    layer=Image.new("RGBA",img.size)
    draw=ImageDraw.Draw(layer)
    thick=max(1,round(unit*.012))
    if k==37:
        r=unit*(.06+.65*t)
        draw.ellipse((x-r,y-r,x+r,y+r),outline=(*rgb,round(255*(1-t))),width=thick)
    elif k==39:
        rng=Random(p["seed"])
        for j in range(52):
            a=j*tau/52
            r=unit*(rng.uniform(.23,.45)+t*.14)
            d=h+w
            draw.polygon([(x+r*cos(a),y+r*sin(a)),(x+d*cos(a-.017),y+d*sin(a-.017)),
                          (x+d*cos(a+.017),y+d*sin(a+.017))],(*rgb,198))
    elif k==192:
        x+=unit*.04*sin(p["phase"]*tau*2)
        draw.polygon([(x+a*unit,y+b*unit) for a,b in
                      [(-.28,-.025),(-.11,-.025),(-.11,-.073),(0,0),(-.11,.073),(-.11,.025),(-.28,.025)]],rgb)
    elif k==193:
        r=unit*p.get("radius",.21)*(1+.14*sin(5*pi*t)*exp(-4*t))
        pts=[(x+r*cos(a*.0628)*1.32,y+r*sin(a*.0628)*(.94+.001*a)-r*.14*cos(a*.0628)) for a in range(109)]
        draw.line(pts,rgb,width=thick,joint="curve")
    elif k==197:
        path=p.get("path",[[.14,.62],[.3,.41],[.48,.56],[.83,.32]])
        pts=[(a*w,b*h) for a,b in path]
        lengths=[hypot(a-c,b-d) for (a,b),(c,d) in zip(pts,pts[1:])]
        rem=t*sum(lengths)
        for ((x,y),(u,v)),length in zip(zip(pts,pts[1:]),lengths):
            if rem<=0:break
            z=min(1,rem/max(length,1e-6))
            draw.line((x,y,x+(u-x)*z,y+(v-y)*z),rgb,width=thick)
            rem-=length
    return Image.alpha_composite(img,layer)


def paint(k,img,ref,t,p,history,track,c,s):
    w,h=img.size
    unit=min(w,h)
    x,y=[v*n for v,n in zip(p["center"],img.size)]
    base=(x,y)
    rgb=p["rgb"]
    sec=p["phase"]
    f=p["frame"]
    if k in (24,25,38,74,76,77,79,81,82,83,86,87,88,89,90,91,92,94,105,199,200) or 97<=k<=104:
        return field(k,img,t,p,ref,history,radius=.22)
    if k<=23 or k in (26,35,36):
        return camera(k,img,ref,t,p,track)
    if k in (27,51):
        r=sin(pi*t)**2 if k==51 else min(1,8*t)*exp(-3*t)
        return field(k,move(img,z=1+.34*r),t,p,radius=.36*r)
    if k in (28,29,30,31):
        if k==30:
            out=ImageOps.invert(img.convert("RGB"))
            out.putalpha(img.getchannel("A"))
            return Image.blend(img,out,1 if f%5<3 else .07)
        color=(255,255,255) if k==28 else (0,0,0) if k==29 else rgb if f%6<3 else tuple(255-v for v in rgb)
        return Image.blend(img,colored(img,color),.44 if k==31 else exp(-6*t))
    if k in (32,33,34,84,85):
        return move(history[0],z=1+.25*smooth(t)) if k==32 else history[0]
    if k in (37,39,192,193,197):return graphic(k,img,t,p)
    if k==40:
        a,b,c0=img.split()[:3]
        return Image.merge("RGBA",(history[-1].getchannel("R"),b,history[len(history)//2].getchannel("B"),img.getchannel("A")))
    if k==41:return Image.blend(img,blur(img,.019*unit),.62)
    if k in (42,43):return field(k,img,t,p,radius=.075)
    if k in (44,45,52,53,54,55):return field(k,img,t,p,ref,radius={44:.26,45:.29,52:.026,53:.019,54:.42,55:.51}[k])
    if k==46:
        m=Image.new("L",(1,h))
        m.putdata([round(255*smooth((abs(j-y)/h-.09)*5)) for j in range(h)])
        return Image.composite(blur(img,unit*.026),img,m.resize(img.size))
    if k in (47,48):
        a,b=track
        circle=aperture(img.size,(x+a,y+b),unit*p.get("radius",.17),unit*.015,k==48)
        return Image.composite(blur(img,unit*.035) if k==47 else pixelate(img,max(3,unit*.035)),img,circle)
    if k==49:return Image.composite(img,blur(img,.025*unit),matte(ref))
    if k==50:return blur(img,unit*.04*sin(pi*t)**2)
    if 56<=k<=75 or k==80:return lights(k,img,ref,t,p)
    if k==78:
        a,b,g,alpha=img.split()
        return Image.merge("RGBA",(b,g,a,alpha) if f%6<3 else (g,a,b,alpha))
    if k==93:
        from .filters import effect
        return effect(img,"F19",dict(x=3,y=3),None,s,c,f)
    if k==95:return move(img,sy=.74,skew=.34)
    if k==96:return warp(img,[(w*.19,h*.09),(w*.81,h*.09),(w,h),(0,h)])
    if k==119:return fragments(img,t,p)
    if 106<=k<=120:return particles(k,img,t,p)
    if 121<=k<=150:return transition(k,img,ref,t,p,history)
    if 151<=k<=180:
        return letters(k,img,t,p,c,s,ref)
    box=img.getbbox() or (0,0,w,h)
    l,b,r,d=box
    anchor=((l+r)/2,(b+d)/2)
    if k==181:return move(img,z=max(.012,1-exp(-5*t)*cos(t*12)),anchor=anchor)
    if k==182:return move(img,y=unit*.065*sin(sec*5))
    if k==183:return move(img,z=max(.01,smooth(t)),angle=230*(1-smooth(t)),anchor=anchor)
    if k==184:return move(img,angle=16*sin(t*12)*(1-t),anchor=(anchor[0],d))
    if k==185:return move(img,*track)
    if k==186:return stroke(img,rgb,unit*.011)
    if k==187:return soft(img,(0,0,0),.75,unit*.017,(round(unit*.018),round(unit*.028)))
    if k in (188,189,190):
        obj=cut(img,ref) if ref is not None else img
        if k==188:
            edge=soft(stroke(obj,rgb,unit*.007),rgb,1,unit*.025)
            return Image.alpha_composite(img,edge)
        out=Image.new("RGBA",img.size) if ref is None else img.copy()
        for j in (-1,1):
            tint=obj if k==189 else colored(obj,rgb if j==1 else (35,222,249))
            out.alpha_composite(move(tint,x=w*.21*j))
        return Image.alpha_composite(out,obj)
    if k in (191,194):
        radius=unit*p.get("radius",.21)
        m=aperture(img.size,base,radius,unit*.023 if k==194 else 0)
        if k==194:return Image.composite(img,ImageEnhance.Brightness(img).enhance(.27),m)
        out=Image.composite(move(img,z=1.85,anchor=base),img,m)
        ImageDraw.Draw(out).ellipse((x-radius,y-radius,x+radius,y+radius),outline=rgb,width=max(1,round(.007*unit)))
        return out
    if k==195:
        return opacity(move(img,x=w*(.68-.39*smooth(min(1,t*2))),y=h*.29,z=.35),smooth(t*3))
    if k==196:return flip(img,t,ref or ImageOps.mirror(img))
    if k==198:
        v=.36*sin(t*17)*exp(-3*t)
        return move(img,z=1+v,sy=1-v,anchor=(anchor[0],d))
    raise KeyError(k)


def apply(canvas,s,c,img,n,stack,get):
    """Render only active time ranges. Historical samples exclude the preset chain."""
    original=img
    key=c["id"]
    for item,f in active(c,n-c["start"]):
        k=item["preset"]
        length=item["length"]
        p=dict(item["params"])
        t=f/max(1,length-1)
        if p.get("easing")=="smooth":t=smooth(t)
        cx,cy=item["center"]
        p.update(frame=f,fps=s["fps"],phase=f/s["fps"],seed=item["seed"],strength=item["strength"],
                 progress=t,cx=cx,cy=cy,rgb=tuple(bytes.fromhex(item["color"])))
        for name,points in p.get("curves",{}).items():
            p[name]=at(points,f,p.get("easing","linear"))
        t=p["progress"]
        p["center"]=(p["cx"],p["cy"])
        amount=p["strength"]
        if amount<=0:continue
        p["strength"]=1.
        ref=None
        other=None
        if item.get("source"):
            other=reference(s,c,item)
            if other is s["clips"][item["source"]]:
                ref=get(other["id"])
            else:
                ref=canvas.draw({**s,"clips":{**s["clips"],other["id"]:other}},n,True,other["id"],stack+(key,"pre"))
        track=(0,0)
        if item.get("data"):
            rows=s["objects"][item["data"]]["track"]
            track=min(rows,key=lambda row:abs(row[0]-n))[1:]
        history=[]
        if k in TEMPORAL:
            first=n-f
            samples=p.get("samples",6)
            # Bound history for UHD. The two sources of a ripple share the budget.
            samples=min(samples,max(2,100_000_000//(img.width*img.height*4*(2 if k==149 else 1))))
            def fetch(layer,frame):
                frame=max(layer["start"],min(layer["start"]+layer["length"]-1,frame))
                if frame==n:return original if layer is c else ref
                return canvas.sample_layer(s,layer,frame,stack)
            if k in (32,33,34,84,85):
                target={32:first,33:first+f//4*4,34:first+round((length-1)*at([[0,0],[.38,.48],[.63,.17],[1,1]],t)),
                        84:n-samples if f%6<2 else n,85:first+at([[0,0],[.28,.36],[.42,.49],[.8,.84],[.96,1]],t,"hold")*(length-1)}[k]
                history=[fetch(c,round(target))]
            else:
                for layer in ([c,other] if k==149 else [c]):
                    history.extend(fetch(layer,n-j) for j in range(samples))
                if k==89:
                    # Freeze each pixel on a noise-selected sample until the next block.
                    history=[history[min(j,f%samples)] for j in range(samples)]
                if k==25:
                    history=[move(a,x=img.width*.03*sin((f-j)/s["fps"]*12),z=1.07) for j,a in enumerate(history)]
        out=paint(k,img,ref,t,p,history,track,c,s)
        img=out if amount==1 else Image.blend(img,out,amount)
    return img
