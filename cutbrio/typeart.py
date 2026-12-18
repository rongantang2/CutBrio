"""Render a compact, reusable RGBA tile, then animate just that rectangle."""
from math import sin, cos, pi, tau, ceil, exp
import json
from PIL import Image,ImageDraw,ImageFilter,ImageFont,ImageOps,ImageChops
from .lettering import BANK, font_path, timing
from .media import check_asset
from .raster import BIC,rgba


def nine(img,size,insets):
    left,top,right,bottom=insets
    w,h=size
    if left+right>=img.width or top+bottom>=img.height:
        raise ValueError("九宫格四边需为背景图留下中心区域")
    a=min(left,w//2);b=min(top,h//2);c=min(right,w//2);d=min(bottom,h//2)
    xx=(0,left,img.width-right,img.width);yy=(0,top,img.height-bottom,img.height)
    dx=(0,a,w-c,w);dy=(0,b,h-d,h)
    out=Image.new("RGBA",size)
    for i in range(3):
        for j in range(3):
            width=dx[i+1]-dx[i];height=dy[j+1]-dy[j]
            if width and height:
                part=img.crop((xx[i],yy[j],xx[i+1],yy[j+1]))
                out.paste(part.resize((width,height),BIC),(dx[i],dy[j]))
    return out


def star(x,y,r,n=4,q=.38):
    return [(x+sin(i*pi/n)*r*(q if i%2 else 1),y-cos(i*pi/n)*r*(q if i%2 else 1)) for i in range(2*n)]


def plate(out,shape,rect,em,colors):
    if shape in ("none","bare"):return
    x,y,a,b=rect
    w,h=a-x,b-y
    ink,edge,base,accent=colors
    pad=round(.25*em)
    pen=max(1,round(em*.054))
    d=ImageDraw.Draw(out)
    solid=dict(fill=base,outline=edge,width=pen)
    def poly(points):
        d.polygon([(x+w*u,y+h*v) for u,v in points],**solid)
    if shape=="underline":
        d.polygon([(x,b-.33*em),(a,b-.43*em),(a-em*.19,b-.1*em),(x+.07*em,b)],accent)
        d.line((x,b+pen,a-.35*em,b-pen),fill=base,width=pen)
    elif shape in ("burst","jag","brush"):
        if shape=="brush":
            d.polygon([(x,y+.14*em),(a-.2*em,y),(a,b-.3*em),(x-.09*em,b)],base)
            for j in range(6):
                d.line((x+em*.11*j,b+j*pen*.7-pen*3,a-em*.13*j,b+j*pen*.6-pen*6),base,pen)
        else:
            vertices=[]
            count=19 if shape=="burst" else 12
            for j in range(count*2):
                angle=tau*j/(count*2)
                co,si=cos(angle),sin(angle)
                k=.99 if j%2 else 1.03+.15*(.5+.5*sin(j*7.4))
                scale=k/(abs(co)**4+abs(si)**4)**.25
                vertices.append((x+w*(1+co*scale)/2,y+h*(1+si*scale)/2))
            d.polygon(vertices,**solid)
    elif shape in ("flag","slash","bolt","cut","tag","ribbon","panel","screen","hazard"):
        v=min(.16,.39*em/w)
        if shape=="ribbon":
            for i,sign in ((x,-1),(a,1)):
                d.polygon([(i,y+h*.25),(i+pad*sign*1.55,y+h*.25),(i+pad*sign,b-pad),
                           (i+pad*sign*1.8,b+pad),(i,b)],**{**solid,"fill":accent})
            d.rounded_rectangle(rect,pad*.3,**solid)
        elif shape=="flag":poly([(0,0),(1,0),(1-v,.5),(1,1),(0,1)])
        elif shape=="slash":poly([(v,0),(1,0),(1-v,1),(0,1)])
        elif shape=="bolt":poly([(0,.08),(.8,.08),(.87,-.13),(.84,.08),(1,.04),(.96,.94),(.25,.94),(.13,1.17),(.15,.96),(0,1)])
        elif shape=="tag":
            poly([(v,0),(1,0),(1,1),(v,1),(0,.5)])
            d.ellipse((x+pen*2,y+h/2-pen,x+pen*4,y+h/2+pen),accent)
        else:
            poly([(v,0),(1-v,0),(1,.25),(1,.75),(1-v,1),(v,1),(0,.75),(0,.25)])
            if shape=="hazard":
                for z in range(x+pad,a-pad,pen*4):
                    d.line((z,b-2*pen,z+pen,b-4*pen),edge,pen)
            if shape in ("screen","panel"):
                d.line((x+pad,y+pen*2,x+w*.41,y+pen*2),accent,pen)
                for j in range(3):
                    d.rectangle((a-pad-j*pen*3,b-pen*3,a-pad-j*pen*3+pen,b-pen*2),accent)
    elif shape=="outline":
        d.rounded_rectangle(rect,radius=pad,fill=(*edge[:3],204),outline=accent,width=pen)
        d.rounded_rectangle((x+pen*2,y+pen*2,a-pen*2,b-pen*2),radius=pad//2,outline=ink,width=max(1,pen//3))
    else:
        roundness=h/2 if shape in ("pill","oval","medal","clock","whisper") else pad*.24 if shape in ("paper","card","tape","frame","marquee") else pad
        d.rounded_rectangle(rect,radius=roundness,**solid)
        if shape in ("bubble","whisper","thought"):
            xx=x+w*.73
            if shape=="thought":
                for j in (0,1):
                    r=pad*(.62-.26*j)
                    cy=b+(j+1)*r*1.32+j*pad*.5
                    d.ellipse((xx-r,cy-r,xx+r,cy+r),**solid)
                    xx+=pad
            else:
                d.polygon([(xx-pad,b-pen*2),(xx+pad,b-pen*2),(xx+1.35*pad,b+pad*1.28)],base)
                d.line((xx-pad,b-pen,xx+1.35*pad,b+1.28*pad,xx+pad,b-pen),edge,pen)
        if shape in ("cloud","scallop","drip"):
            for side in ([b] if shape=="drip" else [y,b]):
                count=max(3,round(w/em*(1.2 if shape=="cloud" else 2.2)))
                for j in range(count):
                    xx=x+(j+.5)*w/count
                    r=min(pad*1.13,w/count*.48)*(.72+.25*cos(j*7))
                    if shape=="drip":
                        d.rounded_rectangle((xx-r*.6,b-pen*2,xx+r*.6,b+r*(2 if j%2 else 1)),radius=r/2,fill=base)
                    else:d.ellipse((xx-r,side-r,xx+r,side+r),base)
        if shape=="tape":
            for xx in (x+pad,a-pad):
                d.polygon([(xx-pad*.9,y+pad),(xx-pad*.6,y+pad*1.3),(xx+pad,y-pad*.5),(xx+pad*.6,y-pad)],accent)
        if shape in ("frame","card","clock","medal","paper","sticker","label"):
            d.rounded_rectangle((x+2*pen,y+2*pen,a-2*pen,b-2*pen),radius=roundness*.75,outline=accent,width=max(1,pen//2))
        if shape in ("marquee","ticket"):
            for xx in range(x+pad,a-pad,pen*4):
                for yy in (y+pen*2,b-pen*2):d.ellipse((xx-pen*.6,yy-pen*.6,xx+pen*.6,yy+pen*.6),accent)
            if shape=="ticket":
                for xx in (x,a):d.ellipse((xx-pad*.6,y+h/2-pad*.6,xx+pad*.6,y+h/2+pad*.6),(0,0,0,0))


def decor(out,name,rect,em,colors,face):
    if name=="none":return
    x,y,a,b=rect
    ink,edge,base,col=colors
    d=ImageDraw.Draw(out)
    pen=max(1,round(.065*em))
    r=.30*em
    def line(points,color=col,width=pen):
        d.line(points,edge,width+max(2,pen),joint="curve")
        d.line(points,color,width,joint="curve")
    def poly(points,color=col):
        d.polygon(points,fill=color,outline=edge,width=max(1,pen//2))
    for j,(u,v,sign) in enumerate([(x+.05*em,y+.1*em,-1),(a-.04*em,b-.1*em,1)]):
        def at(dx,dy):return (u+dx*r*sign,v+dy*r)
        def ring(dx,dy,size,fill=col):
            xx,yy=at(dx,dy);s=r*size
            d.ellipse((xx-s,yy-s,xx+s,yy+s),fill,edge,max(1,pen//2))
        if name in ("stars","sparkle","diamond","seed"):
            poly(star(u,v,r*1.27,5 if name=="stars" else 4,.62 if name=="diamond" else .36))
            ring(1.3,-.82,.22,ink)
        elif name in ("drops","sweat","leaf","fire","heart"):
            if name=="heart":
                poly([(u+r*sin(i*tau/40)**3,v-r*(13*cos(i*tau/40)-5*cos(i*tau/20)-2*cos(i*tau*3/40)-cos(i*tau/10))/17) for i in range(40)])
            elif name=="leaf":
                poly([at(-.8,.96),at(-.9,-.35),at(.13,-1),at(1.16,-1.1),at(.81,.31)])
                line([at(-.62,.7),at(.67,-.63)],edge,max(1,pen//2))
            else:
                poly([at(0,-1.4),at(.84,.2),at(.59,.86),at(-.08,1),at(-.7,.65),at(-.76,.06)])
                ring(.13,.39,.3,ink)
        elif name in ("rays","speed","bars","skyline","circuit"):
            for q in range(-1,2):
                if name in ("bars","skyline"):line([at(q*.62,.8),at(q*.62,-.4-abs(q-1)*.32)],col,pen*2)
                else:
                    line([at(.35,.36*q),at(1.65-abs(q)*.25,q*(1.2 if name=="rays" else .42))])
                    if name=="circuit":ring(1.6,.42*q,.21)
        elif name in ("bolts","crown","arrow","up","pen"):
            pts={"bolts":[(-.66,-1.36),(.49,-1.36),(-.04,-.22),(.82,-.22),(-.68,1.5),(-.18,.32),(-.96,.32)],
                 "crown":[(-1,.72),(-1.25,-.78),(-.48,-.21),(0,-1.21),(.48,-.21),(1.25,-.78),(1,.72)],
                 "arrow":[(-1,-.35),(.08,-.35),(.08,-.96),(1.27,0),(.08,.96),(.08,.35),(-1,.35)],
                 "up":[(-.33,.95),(-.33,-.08),(-1,-.08),(0,-1.3),(1,-.08),(.33,-.08),(.33,.95)],
                 "pen":[(-1,1),(-.8,.27),(.66,-1.24),(1.2,-.67),(-.25,.78)]}[name]
            poly([at(*q) for q in pts])
        elif name in ("check","tick","plus","cross","brackets","film","book"):
            if name in ("check","tick"):line([(u-r,v),(u-.23*r,v+.68*r),(u+r,v-r)],col,pen*2)
            elif name in ("plus","cross"):
                m=1 if name=="cross" else 0
                line([at(-1,-m),at(1,m)],col,pen*2);line([at(m,-1),at(-m,1)],col,pen*2)
            else:
                line([at(-.36,-.93),at(.6,-.93),at(.6,.93),at(-.36,.93)])
                if name!="brackets":line([at(-.43,-.85),at(-.43,.85)])
        elif name in ("warn","question","quote"):
            ring(0,0,1.11)
            d.text((u,v),{"warn":"!","question":"?","quote":"“" if not j else "”"}[name],font=face,fill=edge,anchor="mm")
        elif name=="dots":
            for q in range(-1,2):ring(.84*q,0,.34)
        elif name in ("pin","clock","bell","bulb"):
            ring(0,-.13,.95)
            if name=="clock":d.line([at(0,-.68),at(0,0),at(.51,.34)],edge,pen)
            else:
                line([at(-.47,.87),at(.47,.87)])
                ring(-.35,-.34,.19,ink)

def style_for(c):
    spec=c["lettering"]
    return {**BANK[spec["template"]],**spec["style"]}


def wrap(text,face,available):
    lines=[]
    for paragraph in text.split("\n"):
        row=""
        for ch in paragraph:
            if row and face.getlength(row+ch)>available:
                lines.append(row)
                row=""
            row+=ch
        lines.append(row)
    return lines


def pattern(s,key,sz,panel=False,insets=None):
    asset=s["assets"][key]
    check_asset(asset)
    with Image.open(asset["path"]) as source:
        img=source.convert("RGBA")
    if panel:
        return nine(img,sz,insets or [img.width//4,img.height//4]*2)
    return ImageOps.fit(img,sz,BIC)


def tile(s,c,style,sz):
    """Measure line after line at a bounded working scale. Cache the cropped result in Canvas."""
    w,h=sz
    base=min(w,h)
    requested=style.get("size",max(12,round(base*.092)))
    factor=2 if requested<60 and max(w,h)<3200 else 1
    em=max(12,min(round(base*.34),requested)*factor)
    path=font_path(style.get("font","msyhbd.ttc" if style.get("bold",True) else "msyh.ttc"))
    max_width=max(8,round(w*style.get("width",.91)*factor))
    text=c["text"].replace("\r","")
    if len(text)>2048:raise ValueError("花字超出长度限制")
    while True:
        face=ImageFont.truetype(str(path),em)
        lines=wrap(text,face,max(1,max_width-round(2.7*em)))
        tw=max(1,ceil(max(face.getlength(row) for row in lines)))
        lh=round(1.23*em)
        th=lh*len(lines)
        if em<=10 or (th+2*em<=h*factor*.9 and tw+2.7*em<=max_width):break
        em=max(10,round(em*.86))
    if th>max(8192,h*factor*3) or (tw+3*em)*(th+3*em)>36000000:
        raise ValueError("花字过大，请拆成多张标题")
    ink,edge,bg,accent=colors=tuple(rgba(style[key]) for key in ("ink","edge","plate","accent"))
    outline=style.get("outline",max(1,round(em*.059/factor)))*factor
    outer=style.get("outer",round(em*.036/factor) if style["material"] in ("stripe","extrude") else 0)*factor
    shadow=style.get("shadow",round(.055*em/factor))*factor
    glow=style.get("glow",0)*factor
    pad=max(ceil(em*.91),outline+outer+shadow+glow*2+2)
    pw=tw+round(em*1.02)
    ph=th+round(em*.41)
    full=(pw+pad*2,ph+pad*2)
    rect=(pad,pad,pad+pw,pad+ph)
    out=Image.new("RGBA",full)
    if style.get("background",True):
        if "panel" in style:
            out.alpha_composite(pattern(s,style["panel"],(pw,ph),True,style.get("insets")),(pad,pad))
        else:plate(out,style["shape"],rect,em,colors)
    if style.get("decoration",True):
        decor(out,style["decor"],rect,em,colors,ImageFont.truetype(str(path),round(.48*em)))
    def mask(stroke=0):
        m=Image.new("L",full)
        d=ImageDraw.Draw(m)
        for i,row in enumerate(lines):
            d.text((full[0]/2,full[1]/2+(i-(len(lines)-1)/2)*lh),row,
                   anchor="mm",fill=255,font=face,stroke_width=stroke,stroke_fill=255)
        return m
    def coat(rgb,alpha,offset=(0,0)):
        layer=Image.new("RGBA",full,rgb)
        layer.putalpha(alpha)
        out.alpha_composite(layer,offset)
    material=style["material"]
    outer_mask=mask(outline+outer)
    if glow:
        coat(accent,outer_mask.filter(ImageFilter.GaussianBlur(glow)))
    if shadow:
        coat((12,9,26),outer_mask.filter(ImageFilter.GaussianBlur(shadow*.72)).point(lambda v:v*.69),
             (round(shadow*.57),shadow))
    if material=="extrude":
        for z in range(max(1,round(em*.12)),0,-max(1,em//38)):
            coat(bg if bg!=edge else accent,outer_mask,(z//2,z))
    if outer:coat(accent,outer_mask)
    if outline:coat(edge,mask(outline) if outer else outer_mask)
    fill=Image.new("RGBA",full,ink)
    d=ImageDraw.Draw(fill)
    if "texture" in style:
        fill=pattern(s,style["texture"],full)
    elif material=="gradient":
        for i in range(full[1]):
            u=min(1,max(0,(i-pad)/ph))
            color=tuple(round(a+(b-a)*u) for a,b in zip(ink,accent))
            d.line((0,i,full[0],i),color)
    elif material=="stripe":
        for i in range(-full[1],full[0],max(3,em//5)):
            d.line((i,full[1],i+full[1],0),accent,max(1,em//22))
    elif material=="dots":
        size=max(3,em//6)
        for y in range(pad,pad+ph,size):
            for x in range(pad,pad+pw,size):d.ellipse((x,y,x+size//4,y+size//4),accent)
    fill.putalpha(ImageChops.multiply(mask(),fill.getchannel("A")))
    out.alpha_composite(fill)
    box=out.getbbox()
    if not box:return Image.new("RGBA",(1,1))
    out=out.crop(box)
    z=min(1/factor,max_width/(factor*out.width),h*.92/out.height)
    if z!=1:
        out=out.resize((max(1,round(out.width*z)),max(1,round(out.height*z))),Image.Resampling.LANCZOS)
    return out


def motion(img,style,f,n,fps):
    a,b=timing(style,n,fps)
    intro=style["enter"]
    hold=style["hold"]
    exit_mode=style["exit"]
    strength=style.get("intensity",1.)
    alpha=style.get("opacity",1.)
    u=min(1,f/a) if a else 1
    v=max(0,1-(n-1-f)/b) if b else 0
    sec=f/fps
    x=y=angle=0
    zoom=ratio=1
    reveal=1
    if u<1 and intro!="none":
        e=(1-u)**3
        alpha*=min(1,u*4)
        if intro=="pop":zoom=1-.74*e+.16*sin(u*pi)*sin(2*pi*u)
        if intro=="spring":zoom=1-.86*exp(-4*u)*cos(u*10)
        if intro=="punch":zoom=1+.55*e
        if intro=="slam":zoom=1+.95*e;y=-.42*e;angle=-7*e
        if intro=="zoom":zoom=.43+.57*(1-e)
        if intro=="slide":x=-e*.87
        if intro=="rise":y=e*.99
        if intro=="draw":reveal=u;alpha=style.get("opacity",1.)
        if intro=="drop":y=-1.1*e+.13*sin(u*4*pi)*(1-u)
        if intro=="wobble":angle=20*sin(3*pi*u)*(1-u)
        if intro=="tilt":angle=-17*e;zoom=1-.43*e
        if intro=="fold":ratio=max(.02,1-e)
        if intro=="float":y=.37*e;alpha*=u
        if intro=="glitch":x=(.18 if f%2 else -.14)*(1-u);ratio=1-(.4 if f%3 else .01)*(1-u)
        if intro=="fade":alpha=style.get("opacity",1.)*u
    if hold=="pulse":zoom*=1+.047*sin(sec*tau*1.6)
    if hold=="float":y+=.045*sin(sec*tau*.81)
    if hold=="rock":angle+=3*sin(sec*tau*1.2)
    if v>0 and exit_mode!="none":
        alpha*=1-v*v
        if exit_mode=="right":x+=.94*v*v
        if exit_mode=="up":y-=.92*v*v
        if exit_mode=="shrink":zoom*=1-.92*v*v
        if exit_mode=="wipe":reveal=1-v
    zoom=1+(zoom-1)*strength
    ratio=1+(ratio-1)*strength
    w,h=img.size
    if hold=="shine" and strength:
        u=(sec*.88)%1
        if u<.7:
            overlay=Image.new("L",img.size)
            d=ImageDraw.Draw(overlay)
            xx=round((w+h)*u/.7)
            d.line((xx,0,xx-h,h),round(98*strength),max(1,w//9))
            light=Image.new("RGBA",img.size,"white")
            light.putalpha(img.getchannel("A"))
            img=Image.composite(light,img,overlay.filter(ImageFilter.GaussianBlur(max(1,w*.023))))
    if zoom!=1 or ratio!=1:
        img=img.resize((max(1,round(w*zoom*ratio)),max(1,round(h*zoom))),BIC)
    if angle and strength:img=img.rotate(angle*strength,BIC,expand=True)
    if reveal<1 or alpha<1:
        img=img.copy()
        m=img.getchannel("A")
        if reveal<1:m.paste(0,(round(img.width*reveal),0,img.width,img.height))
        if alpha<1:m=m.point(lambda i:i*max(0,alpha))
        img.putalpha(m)
    return img,x*w*strength,y*h*strength


def render_tile(canvas,s,c,f):
    style=style_for(c)
    w,h=s["width"],s["height"]
    if not style.get("visible",True):return Image.new("RGBA",(1,1)),(0,0)
    key=("lettering",w,h,c["text"],json.dumps(style,sort_keys=True),s.get("active"))
    img=canvas.cached_tile(key,lambda:tile(s,c,style,(w,h)))
    art=c["lettering"]
    data,dx,dy=motion(img,style,f+art.get("phase",0),art.get("duration",c["length"]),s["fps"])
    x=round(style.get("x",.5)*w-data.width/2+dx)
    y=round(style.get("y",.5)*h-data.height/2+dy)
    return data,(x,y)
