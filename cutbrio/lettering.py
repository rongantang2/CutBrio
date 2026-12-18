"""Parameterized lettering library. Designers edit the families and shared visual primitives here."""
from copy import deepcopy
from pathlib import Path
import os
from . import timeline as tl
from .cues import bind
from .media import number,ROOT

# A family supplies a coordinated ink, keyline, plate, accent and four independent design choices.
# Layouts then vary geometry, ornament, material, entrance, sustain and exit.
FAMILIES = {
"口播重点强调": """
重点来了 FFF669 1F202A E94634 FFFFFF burst rays pop 17
必看清单 FFFFFF 0A2342 295CF4 77FAEB tag check rise 01
荧光笔记 122923 FFFFFF DCFF50 216C52 brush tick draw 33
关键一句 FFFFFF 301A4B 8449EA FFE855 round bolts spring 25
高亮时刻 FFC32A 171C26 202531 FDF4DE underline stars zoom 58
记牢这点 28212A FFFFFF FFB08C EF433B ticket pin drop 02
划重点 FFFFFF 152754 1976C9 7EFFD0 flag arrow slide 13
要点速览 16263C FFFFFF FFE760 143A79 label brackets fold 43
""",
"健康科普": """
健康提示 FFFFFF 0B5649 169A80 A5FFD2 pill plus rise 05
知识卡片 113952 FFFFFF E1F5FF 177BC1 card book slide 08
日常养护 FFFCE9 355329 678A3B F9DA61 oval leaf float 06
饮食参考 482B16 FFFAD8 FFD77D DA6735 tape seed draw 03
生活小贴士 0F4842 FAFFFA A3E7C9 109580 bubble check spring 01
温馨提醒 FFF7FA 7E2858 DF5F86 FFF2BC ribbon heart fade 56
""",
"综艺搞笑": """
笑出声 FFE341 211E34 FF4949 FFFFFF burst drops wobble 26
满头问号 FFFFFF 372647 976EDC FFE360 cloud question tilt 55
尴尬现场 DFFBFF 1E333B 429899 78E0FA drip sweat drop 29
真的假的 FF8E35 2C2030 FFF1BF E8255C slash bolts slam 27
我惊呆了 FFFFFF 30132A E21E78 FFF24B jag rays spring 28
秒懂 FFFF94 1C2D69 6454EF 74FFFF pill bulb pop 30
无语时刻 E8EAFF 1C254A 536187 D1A2FF tag dots float 36
""",
"爆炸冲击": """
能量爆发 FFFF71 270E23 FF380E FFA442 burst bolts slam 17
重拳出击 FFFFFF 1E1721 BF142A FFD236 jag speed punch 18
火力全开 FFE1A4 360E09 FF592C FFD42F slash fire zoom 21
冲上热榜 FEFFEC 25265C 533DDA F245AD flag up spring 19
闪电突袭 FAFF58 101D37 0764FF FFFFFF bolt bolts tilt 47
""",
"警告提醒": """
务必注意 FFFFFF 410E15 E8342F FFD152 tag warn slam 49
避坑提醒 121923 FFFFFF FFCD32 161D26 hazard warn rise 51
容易误解 FFF9DF 60132B A8193C FFAF52 ribbon cross wobble 50
重要通知 FFFCDE 132038 253B61 FFC633 frame bell drop 54
""",
"数字与倒计时": """
倒数时刻 FEFDF2 162136 212D46 FF5F48 clock clock punch 52
数据增长 D1FFDA 073D30 106B4E 7BFF80 panel up rise 41
排名揭晓 FFE889 693414 A9461B FFF6D4 medal crown spring 67
进度加载 E6FEFF 0B3063 144888 35E5EF screen bars draw 44
""",
"对话气泡": """
心里话 302239 FFFFFF FFE9F5 E05387 thought heart float 25
有人说 172343 FFFFFF FFF4D9 2378F3 bubble quote pop 04
提个问题 FFFFFF 2F1C54 8050C2 FEE56E cloud question tilt 55
悄悄告诉你 193E42 FFFFFF B4F0EB 278C8C whisper dots fade 10
弹幕飘过 FFFFFF 202138 282C47 92EEFE pill speed slide 09
""",
"标题与封面": """
头条现场 FFFFFF 2C0D20 D42528 FFDA56 flag bars slide 11
城市片段 FFF8DF 182B37 183B55 FFA941 frame skyline fade 70
主角登场 FFFFFF 422A58 7138CB FFE06C marquee stars zoom 59
故事开始 261D1A FFF8D9 F4DEAE B05A29 ticket quote fold 68
今日主题 132045 E6FCFF BBC7FF 3B54DB card brackets rise 65
章节标题 FFFEF8 24262E 222332 FBB537 underline diamond draw 12
""",
"手写与涂鸦": """
随手一记 192942 FFFFFF FDE683 314EAF paper pen draw 33
粉笔黑板 F7FFF4 103F37 1C5D52 FDE570 frame tick fade 35
涂鸦时光 FF6BA9 2B103A FFEFFF 18B4BA brush sparkle wobble 30
便签留言 4A321F FFF8CD FFE391 F4684E tape pin drop 12
""",
"科技与未来感": """
数字信号 74FFFB 07192D 123957 39D3FE screen circuit glitch 41
霓虹脉冲 FFA1F6 270B44 45136F 54F7FF panel brackets zoom 43
系统提示 C1FF68 0C271E 113731 99FF57 cut bars draw 44
""",
"可爱与卡通": """
元气满满 FFFFFF 862949 FF7795 FFF6AD cloud heart pop 27
软糖星球 FFF8B2 503384 9261ED 79F9ED drip sparkle spring 61
奶油饼干 633C26 FFFFF1 FFDBAB F99459 scallop seed wobble 31
""",
"电影与高级感": """
金色序章 FFDE98 3C2817 1A151B C99651 frame diamond fade 70
银幕片名 EEF3FF 111925 172535 A7C3ED underline film float 69
静谧旁白 FFFFFF 1A2B38 283944 E8EBF3 bare quote fade 56
""",
"关注点赞引导": """
喜欢就点赞 FFFFFF 87283F F84869 FFF299 pill heart spring 06
一起关注 FFFFFF 1E2A64 3566F5 71FCF2 bubble plus pop 65
"""
}

# Name, plate alternative, accessory alternative, ink material, entry, hold, exit.
FORMATS = [
    ("原色",None,None,"solid",None,"still","fade"),
    ("流光","cut","sparkle","gradient","slide","shine","right"),
    ("跳色","bare","rays","extrude","spring","pulse","shrink"),
    ("印花","sticker","stars","stripe","tilt","rock","up"),
    ("描金","outline","diamond","dots","draw","float","wipe")]
BANK={}
for category,rows in FAMILIES.items():
    for line in rows.strip().splitlines():
        title,ink,edge,plate,accent,shape,deco,enter,snd=line.split()
        for j,(label,alt,ornament,material,motion,hold,exit_mode) in enumerate(FORMATS):
            code=f"HZ{len(BANK)+1:03}"
            if j==1:alt={"bubble":"whisper","cloud":"thought","pill":"label","round":"ribbon",
                         "burst":"jag","cut":"screen","tape":"paper","underline":"flag"}.get(shape,alt)
            if j==3:ornament=deco
            BANK[code]=dict(name=title+"·"+label,category=category,ink=ink,edge=edge,plate=plate,accent=accent,
                            shape=alt or shape,decor=ornament or deco,material=material,enter=motion or enter,
                            hold=hold,exit=exit_mode,sound=f"S{int(snd):03}",variant=j)


def lookup(name):
    key=str(name)
    if key.isdigit():key=f"HZ{int(key):03}"
    if key in BANK:return key
    for k,r in BANK.items():
        if name==r["name"] or r["variant"]==0 and r["name"].split("·")[0]==name:return k
    raise ValueError("请用 templates 查询模板名称或编号")


def templates(template=None,category=None,query=""):
    """列出花字，按分类或名称筛选。传 template 查完整样式、推荐音效和可运行操作参数。"""
    if template is None:
        return {k:v["name"] for k,v in BANK.items() if (not category or category==v["category"])
                and query.casefold() in (k+v["name"]+v["category"]).casefold()}
    key=lookup(template)
    choices={f:sorted({r[f] for r in BANK.values()}) for f in ("shape","decor","material","enter","hold","exit")}
    for attr in ("shape","decor","enter","hold","exit"):choices[attr].append("none")
    return dict(template=key,**BANK[key],choices=choices,
        example=dict(op="headline",text="这是重点",template=key,start=0,length=45,cues=[{"sound":BANK[key]["sound"]}]))


def checked_style(style):
    if not isinstance(style,dict):raise ValueError("style 需要对象")
    for k,v in style.items():
        if k in ("ink","edge","plate","accent"):tl.hexc(v)
        elif k in ("shape","decor","material","enter","hold","exit"):
            if v not in templates("1")["choices"][k]:raise ValueError(f"未知样式 {k}={v}")
        elif k in ("size","intro","outro","outline","outer","shadow","glow"):
            number(v,1 if k=="size" else 0,1024 if k=="size" else 600 if k in ("intro","outro") else 64,True)
        elif k in ("x","y","intensity","opacity"):number(v,0,1)
        elif k=="width":number(v,.1,1)
        elif k=="font":
            font_path(v)
        elif k in ("bold","background","decoration","visible"):
            if type(v)!=bool:raise ValueError("需要布尔值")
        elif k in ("texture","panel"):
            if not isinstance(v,str):raise ValueError("纹理和背景需要已登记的图片编号")
        elif k=="insets":
            if not isinstance(v,list) or len(v)!=4:raise ValueError("insets 为左上右下四个边距")
            for x in v:number(x,0,8192,True)
        else:raise ValueError("未知花字字段 "+k)
    return deepcopy(style)


def font_path(name):
    if not name or Path(name).name!=name or Path(name).suffix.lower() not in (".ttc",".ttf",".otf"):
        raise ValueError("字体使用系统或 resources/fonts 下的字体文件名")
    for root in (ROOT/"resources"/"fonts",Path(os.environ["WINDIR"])/"Fonts"):
        if (root/name).is_file():return root/name
    raise ValueError("未找到字体 "+name)


def timing(style,n,fps):
    a=style.get("intro",max(1,round(.3*fps)))
    b=style.get("outro",max(1,round(.2*fps)))
    if a+b>n-1:
        a=round((n-1)*a/(a+b))
        b=n-1-a
    return [a,b]


def configure(s,c,allocate,template,style,cues):
    if "text" not in c or not c["text"].strip() or len(c["text"])>2048:
        raise ValueError("花字需要 1 到 2048 个字符")
    old=c.get("lettering",{})
    key=lookup(template or old.get("template"))
    values=checked_style({**old.get("style",{}),**(style or {})})
    for prop in ("texture","panel"):
        if prop in values:
            asset=s["assets"][values[prop]]
            if asset["kind"]!="image":raise ValueError("花字背景或纹理需要静态图片")
    c["lettering"]=dict(template=key,style=values,timing=timing(values,c["length"],s["fps"]))
    if cues is not None:
        if not isinstance(cues,list) or len(cues)>24:raise ValueError("cues 需要 0 至 24 个音效事件")
        c["cues"]=[bind(s,allocate,**cue) for cue in cues]
    return dict(id=c["id"],**c["lettering"],cues=c.get("cues",[]),name=BANK[key]["name"])


@tl.action("TEMPLATE")
def headline(s,allocate,text,template,start,length,id=None,track="T1",style=None,cues=None):
    """新建自适应花字。style 可改位置、字号、样式和入退场帧数，cues 可绑定音效，默认静音。"""
    from .properties import title
    item=title(s,allocate,text,start,number(length,1,integer=True),track,id=id)
    c=s["clips"][item["id"]]
    return configure(s,c,allocate,template,style,cues)


@tl.action("TEMPLATE")
def headline_change(s,allocate,ids,template=None,text=None,start=None,length=None,style=None,cues=None,reset=False):
    """批量修改或为普通文字套用花字。reset 清空自定义样式，cues=[] 清除声音。"""
    if not isinstance(ids,list) or not ids:raise ValueError("ids 不能为空")
    result=[]
    for key in ids:
        c=tl.get(s,key)
        if text is not None:c["text"]=text
        if start is not None:c["start"]=number(start,0,integer=True)
        if length is not None:c["length"]=number(length,1,integer=True)
        if reset and "lettering" in c:c["lettering"]["style"]={}
        old=c.get("lettering",{})
        info=configure(s,c,allocate,template,style,cues)
        if length is None and "duration" in old:
            c["lettering"].update(duration=old["duration"],phase=old["phase"],
                timing=timing(c["lettering"]["style"],old["duration"],s["fps"]))
            info.update(c["lettering"])
        result.append(info)
    return result


@tl.action("TEMPLATE")
def headline_save(s,allocate,id,name):
    """保存自定义花字和声音绑定，供本工程复用。"""
    c=tl.get(s,id)
    if not tl.ID.fullmatch(name):raise ValueError("配方名需要英数字、横线或下划线")
    s.setdefault("headlines",{})[name]=deepcopy(dict(lettering=c["lettering"],cues=c.get("cues",[])))
    return name


@tl.action("TEMPLATE")
def headline_load(s,allocate,name,ids):
    """对多个已有文字应用保存的配方，按片长重算动画时间。"""
    data=s["headlines"][name]
    for key in ids:
        c=tl.get(s,key)
        if "text" not in c:raise ValueError("需要文字层")
        c.update(deepcopy(data))
        for field in ("duration","phase"):c["lettering"].pop(field,None)
        c["lettering"]["timing"]=timing(c["lettering"]["style"],c["length"],s["fps"])
    return ids


def references(c):
    style=c.get("lettering",{}).get("style",{})
    return [style[x] for x in ("texture","panel") if x in style]+[x["asset"] for x in c.get("cues",[]) if "asset" in x]
