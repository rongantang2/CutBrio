"""Seeded sprite batches, source tiles and laid-out characters use the same local transforms."""
from math import sin,cos,tau,pi,hypot,atan2,degrees,exp,sqrt,ceil
from random import Random
from bisect import bisect_right
from PIL import Image, ImageDraw, ImageFilter as flt, ImageChops as ch
from .raster import BIC, text_image


def put(canvas,tile,center,scale=1,angle=0,alpha=1,ratio=1):
    if alpha<=0 or scale<.001:return
    if scale!=1 or ratio!=1:
        tile=tile.resize((max(1,round(tile.width*scale*ratio)),max(1,round(tile.height*scale))),BIC)
    if angle:tile=tile.rotate(angle,BIC,expand=True)
    if alpha<1:
        tile=tile.copy()
        tile.putalpha(tile.getchannel("A").point(lambda v:v*alpha))
    canvas.alpha_composite(tile,(round(center[0]-tile.width/2),round(center[1]-tile.height/2)))


def fragments(img,t,p,background=None):
    w,h=img.size
    rng=Random(p["seed"])
    number=p.get("count",64)
    cols=max(1,round(sqrt(number*w/h)))
    rows=ceil(number/cols)
    out=background.copy() if background is not None else Image.new("RGBA",img.size)
    for row in range(rows):
        y,b=round(h*row/rows),round(h*(row+1)/rows)
        for j in range(cols):
            x,a=round(w*j/cols),round(w*(j+1)/cols)
            if x>=a or y>=b:continue
            u=min(1,max(0,(t-rng.uniform(0,.31))/.69))
            xx,yy=(x+a)/2,(y+b)/2
            dx=(xx-w*.5)*1.5+rng.uniform(-w*.32,w*.32)
            dy=(yy-h*.64)*1.3+rng.uniform(-h*.5,h*.25)
            put(out,img.crop((x,y,a,b)),(xx+dx*u,yy+dy*u+h*u*u*.62),
                1-u*.65,u*rng.uniform(-235,235),1-u)
    return out


def particles(k,img,t,p):
    from .paint import noise
    w,h=img.size
    size=min(w,h)
    sec=p["phase"]
    seed=p["seed"]
    rng=Random(seed)
    num=p.get("count",42 if k in (112,113,115,116,117,120) else 106)
    layer=Image.new("RGBA",img.size)
    center=tuple(x*m for x,m in zip(p["center"],img.size))
    points=[]
    if k==118:
        # Sample the alpha contour on a bounded grid, then map back to canvas coordinates.
        from .fields import distance
        small=img.copy()
        small.thumbnail((384,384))
        d=distance(small)
        points=[((i%small.width+.5)*w/small.width,(i//small.width+.5)*h/small.height)
                for i,x in enumerate(d) if -.9<x<0]
    for j in range(num):
        a,b,phase,speed,spin=[rng.random() for _ in range(5)]
        s=seed+j*37
        age=(sec*(.46+speed*.67)+phase)%1
        fade=min(1,age*8,(1-age)*6)
        x,y=a*w,b*h
        r=size*(.004+.009*speed)
        angle=0
        alpha=fade
        rgb=p["rgb"]
        ratio=1
        shape="dot"
        if k in (106,107,108,118):
            x,y=center
            if k==108:
                age=t
                alpha=min(1,(1-age)*3)
            speed=.22+b*.5
            if k==118 and points:
                x,y=points[int(a*len(points))]
                speed*=.38
            if k==107:
                x+=size*(a-.5)*age*.57
                y+=size*(.37-speed*age*1.6+.82*age*age)
                rgb=(122,216,255)
            else:
                angle=a*tau if k!=118 else phase*tau
                x+=size*speed*age*cos(angle)
                y+=size*(speed*age*sin(angle)+age*age*.33)
                rgb=(255,round(123+122*b),round(44+138*phase)) if k!=118 else rgb
            r*=.64
            angle=0
        elif k==109:
            x+=sin(sec*1.7+tau*b)*size*.07
            y=(b+sec*(.13+speed*.24))%1*h
            alpha=.45+.53*phase
            rgb=(255,255,255)
        elif k==110:
            t0=sec*(.8+speed*.55)
            x=(a-.21*t0)%1*w
            y=(b+t0)%1*h
            shape="line"
            r*=4
            angle=104
            rgb=(195,225,255)
        elif k in (111,120):
            x+=size*.24*noise(s,sec*.7)
            y+=size*.25*noise(s+2,sec*.48)-size*.16*age
            if k==120:
                r=size*(.035+age*.13)
                shape="mist"
                alpha*=.28
                rgb=(225,235,248)
                ratio=1+.36*sin(phase*tau+sec*2)
            else:r*=.62
        elif k==112:
            x+=size*.026*sin(age*tau+phase)
            y=h*(1-age)
            r*=1+age*2.5
            rgb=(190,235,255)
            shape="bubble"
        elif k in (113,114,116):
            y=(h+size*.14)*((b+sec*(.15+.28*speed))%1)-size*.07
            x+=noise(s,sec)*size*.09
            r*=2
            alpha=.93
            shape={113:"heart",114:"paper",116:"petal"}[k]
            rgb=((255,88,140) if k==113 else (255,183,211) if k==116 else
                 [(255,110,91),(82,216,251),(255,205,45),(149,92,235)][j%4])
            angle=(sec*spin*260+phase*360) if k!=113 else 15*sin(age*tau)
            ratio=max(.08,abs(cos(sec*7+phase*tau))) if k==114 else 1
        elif k==115:
            shape="star"
            r*=3*(.18+.82*fade)
            alpha=sin(age*pi)**3
            angle=sec*22
        elif k==117:
            x=(a-sec*.54)%1*w
            y=(b+sec*.32)%1*h
            r*=7
            shape="line"
            angle=149
            rgb=(255,250,216)
        r=max(1,round(r))
        if shape=="line":
            u,v=cos(angle*pi/180)*r,sin(angle*pi/180)*r
            pen=ImageDraw.Draw(layer)
            for j in range(6):
                m=j/6
                pen.line((x-u*m,y-v*m,x-u*(m+1/6),y-v*(m+1/6)),
                         (*rgb,round(255*alpha*(1-m))),max(1,r//22))
            continue
        tile=Image.new("RGBA",(2*r+2,2*r+2))
        d=ImageDraw.Draw(tile)
        rect=(0,0,2*r,2*r)
        if shape=="star":
            d.polygon([(r+cos(j*pi/4)*r*(.25 if j%2 else 1),r+sin(j*pi/4)*r*(.25 if j%2 else 1))
                       for j in range(8)],rgb)
        elif shape=="heart":
            d.polygon([(r+r*sin(j*tau/36)**3,r-r*(13*cos(j*tau/36)-5*cos(j*tau/18)-2*cos(j*tau/12)-cos(j*tau/9))/17)
                       for j in range(36)],rgb)
        elif shape=="bubble":
            d.ellipse(rect,outline=rgb,width=max(1,r//9))
            d.ellipse((r*.42,r*.38,r*.78,r*.74),rgb)
        elif shape=="paper":d.rectangle((.5*r,0,1.5*r,2*r),rgb)
        elif shape=="petal":d.ellipse((.51*r,0,1.49*r,2*r),rgb)
        elif shape=="mist":
            tile=Image.new("RGBA",tile.size,rgb)
            tile.putalpha(Image.radial_gradient("L").resize(tile.size).point(lambda v:max(0,255-v*1.55)))
        else:d.ellipse(rect,rgb)
        put(layer,tile,(x,y),1,angle,alpha,ratio)
    if k in (106,108,115,117):
        layer=Image.alpha_composite(layer.filter(flt.GaussianBlur(max(1,size*.009))),layer)
    return Image.alpha_composite(img,layer)


def along(path,at):
    lengths=[0]
    for (a,b),(x,y) in zip(path,path[1:]):
        lengths.append(lengths[-1]+hypot(x-a,y-b))
    dist=at*lengths[-1]
    i=min(len(path)-2,max(0,bisect_right(lengths,dist)-1))
    (x,y),(a,b)=path[i:i+2]
    m=(dist-lengths[i])/max(.0001,lengths[i+1]-lengths[i])
    return (x+(a-x)*m,y+(b-y)*m),-degrees(atan2(b-y,a-x))

def letters(k,img,t,p,c,s,ref):
    from .paint import move,stroke,opacity,gradient,soft,blur,clamp,smooth
    from .fields import field
    w,h=img.size
    unit=min(w,h)
    rgb=p["rgb"]
    f=p["frame"]
    sec=p["phase"]
    box=img.getbbox() or (0,0,w,h)
    l,y,r,b=box
    anchor=((l+r)/2,(y+b)/2)
    if k in (151,152):return opacity(img,t if k==151 else 1-t)
    if k==153:return move(img,y=(1-smooth(t))*(h-y))
    if k==154:return move(img,x=t*t*(w-l))
    if k==155:return move(img,z=max(.01,1-exp(-5*t)*cos(13*t)),anchor=anchor)
    if k==156:return move(img,angle=8*sin(sec*tau*1.4),anchor=anchor)
    if k==157:
        rng=Random(p["seed"]+f)
        return move(img,x=unit*rng.uniform(-.035,.035),y=unit*rng.uniform(-.035,.035))
    if k in (163,164,166):
        edge=stroke(img,(25,20,45) if k!=166 else rgb,max(1,unit*.009))
        if k==163:return edge
        if k==164:return stroke(edge,rgb,unit*.01)
        return soft(edge,rgb,1,unit*.022)
    if k==165:
        d=round(unit*.032)
        return soft(img,(20,12,38),.84,unit*.007,(d,d))
    if k==167:
        out=Image.new("RGBA",img.size)
        pad=max(3,unit*.017)
        ImageDraw.Draw(out).rounded_rectangle((l-pad,y-pad,r+pad,b+pad),radius=pad,fill=(17,20,42,210))
        return Image.alpha_composite(out,img)
    if k==168:return gradient(img,(48,217,255),rgb)
    if k==169:
        out=Image.new("RGBA",img.size,rgb)
        out.putalpha(ch.invert(img.getchannel("A")))
        return out
    if k==170:
        out=ref.copy()
        out.putalpha(ch.multiply(out.getchannel("A"),img.getchannel("A")))
        return out
    if k in (162,171):
        if k==162:
            over=Image.new("RGBA",img.size,rgb)
            over.putalpha(img.getchannel("A"))
            out=img.copy()
        else:
            out=Image.new("RGBA",img.size)
            over=img
        pos=l+round(t*(r-l))
        if k==162 and p.get("ranges"):
            cells=[]
            text_image(s,c,f,cells)
            pos=l
            for i,j,start,stop in p["ranges"]:
                if not i<len(cells) or f<start:continue
                a=cells[i][1][0]-cells[i][2]/2
                z=cells[min(j,len(cells))-1]
                pos=round(a+(z[1][0]+z[2]/2-a)*clamp((f-start)/(stop-start)))
            pos=min(w,max(0,pos))
        out.paste(over.crop((0,0,pos,h)),(0,0))
        return out
    if k==172:return blur(img,unit*.04*(1-t))
    if k==180:return field(k,img,t,p)
    cells=[]
    text_image(s,c,f,cells)
    out=Image.new("RGBA",img.size)
    count=len(cells)
    path=[(w*a,h*b) for a,b in p.get("path",[(.09,.64),(.25,.44),(.5,.35),(.75,.44),(.91,.64)])]
    ranges=p.get("ranges",[])
    total=sum(cell[2] for cell in cells) or 1
    advance=0
    words=[]
    word=-1
    for i,cell in enumerate(cells):
        char=cell[3]
        if i==0 or cells[i-1][3].isspace() or ord(char)>255:word+=1
        words.append(word)
    for j,(tile,pos,width,char) in enumerate(cells):
        a,d=pos
        angle=0
        z=alpha=ratio=1
        delay=j/max(1,count-1)
        u=clamp((t-.64*delay)/.36)
        if k==158:alpha=float(j<t*count)
        elif k==159:alpha=u
        elif k==160:alpha=1-u
        elif k==161:
            lit=any(x<=j<y and i<=f<end for x,y,i,end in ranges) if ranges else j==min(count-1,int(t*count))
            if lit:
                tint=Image.new("RGBA",tile.size,rgb)
                tint.putalpha(tile.getchannel("A"))
                tile=tint
        elif k==173:z=max(.01,1-exp(-5*u)*cos(9*u))
        elif k==174:d+=unit*.045*sin(sec*6-j*.82)
        elif k==175:
            ratio=max(.01,abs(cos(u*pi)))
            if u<.5:tile=tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        elif k==176:
            if ranges:
                cue=next(((i,end) for x,y,i,end in ranges if x<=j<y),None)
                u=1 if cue is None else clamp((f-cue[0])/(cue[1]-cue[0]))
            else:u=clamp((t-.65*words[j]/max(1,word))/.35)
            a+=w*.42*(1-smooth(u))*(1 if words[j]%2 else -1)
            d-=h*.24*(1-smooth(u))
            alpha=u
        elif k in (177,178):
            m=(advance+width/2)/total
            if k==178:m=(m+t)%1
            (a,d),angle=along(path,m)
            advance+=width
        elif k==179:
            tile=fragments(tile,u,dict(p,seed=p["seed"]+j,count=p.get("count",9)))
            d+=u*u*.3*h
            angle=u*48
        else:raise KeyError(k)
        put(out,tile,(a,d),z,angle,alpha,ratio)
    return out
