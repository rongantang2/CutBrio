"""Self-contained audio cues. User media stays separate from the synthesizer and source tree."""
from array import array
from functools import lru_cache
import hashlib
import io
import json
from math import sin, cos, pi, tau, exp, ceil
import os
from pathlib import Path
from random import Random
import shutil
import wave

from . import timeline as tl
from .media import ROOT, ffmpeg, source_info, number, output_file

RATE = 48000
FORMATS = {".mp3",".wav",".m4a",".flac",".aac",".ogg",".opus",".aif",".aiff",".wma"}
FACTORY = ROOT/"resources"/"sounds"/"factory"
CONFIG = ROOT/"resources"/"sound-settings.json"

# name, nominal time in ms, base frequency, pitch ratio, pulse count
VOICES = {
    "提示": [
        ("水晶叮",460,1175,1,1),("清脆双铃",570,988,1.5,2),("上行确认",430,660,2,3),("玻璃轻敲",340,1568,1,1),
        ("柔和提醒",690,523,1.25,2),("金币入袋",410,1320,1.333,2),("晨钟",1000,392,1,1),("消息到达",380,880,1.5,2)],
    "滑动": [
        ("短促掠过",170,255,6,1),("向左飞入",360,150,8,1),("向右飞出",420,1710,.1,1),("翻动纸片",280,2750,.5,3),
        ("低空呼啸",710,115,4,1),("双重滑动",530,225,7,2),("空气收束",650,1400,.15,1),("轻风转场",920,280,3,1)],
    "冲击": [
        ("低频重击",680,142,.26,1),("干脆落点",215,226,.35,1),("重锤两下",600,186,.24,2),("鼓面弹击",375,165,.54,1),
        ("重物落地",850,100,.42,1),("木箱碰撞",285,296,.58,1),("加速三击",620,196,.46,3),("深沉轰鸣",1100,88,.38,1)],
    "弹跳": [
        ("小气泡",160,420,3,1),("果冻回弹",480,275,1.5,1),("泡泡连发",490,438,2.6,3),("滑稽下坠",470,790,.29,1),
        ("橡皮筋",580,310,1.8,2),("卡通跳起",370,246,3.25,1),("水滴落下",300,850,.56,1),("弹簧颤动",695,455,.68,4)],
    "点击": [
        ("鼠标单击",68,1760,.44,1),("按钮双击",155,1800,.32,2),("键盘轻敲",96,970,.42,1),("按键连打",520,1200,.54,7),
        ("开关合上",189,875,.39,2),("快门声",240,2300,.28,3),("秒针跳动",130,680,.6,1),("机械卡扣",205,1300,.55,2)],
    "科技": [
        ("电子启动",570,330,4,5),("信号发送",390,909,1.96,3),("雷达扫过",740,1470,.3,1),("数据载入",760,460,2.32,8),
        ("扫描通过",410,510,3,2),("数字解锁",540,640,1.5,4),("激光短脉冲",210,2000,.09,1),("复古像素",625,245,3.7,6)],
    "警示": [
        ("轻声警示",425,618,.84,2),("短暂错误",325,315,.67,2),("注意三声",694,840,1.2,3),("倒计时滴答",1000,980,1,4),
        ("低音警报",700,238,1.29,2),("紧急提醒",695,990,.75,5),("疑问上扬",495,405,1.65,1),("禁止提示",510,189,.78,3)],
    "闪光": [
        ("星点闪烁",810,1319,1.5,5),("星尘散落",940,1661,.5,7),("魔法降临",1130,662,2,6),("亮片飞舞",640,1760,1.333,4),
        ("高光闪现",400,1568,2,2),("仙气上升",1320,440,3,8),("星轨划过",875,1175,.75,5),("光圈绽放",990,523,2.5,5)],
    "旋律": [
        ("任务完成",760,523,2,4),("小小胜利",680,659,1.5,3),("通关奖励",1040,392,3,6),("思考一下",970,440,1.25,4),
        ("搞怪失落",790,554,.5,4),("温暖结尾",1220,330,1.5,3),("轻快开场",890,587,2,5),("答案揭晓",945,494,2,4)],
    "节奏": [
        ("轻拍节拍",210,950,.46,1),("沙锤两下",380,3150,.7,2),("开镲",440,5650,.65,1),("鼓槌连击",750,580,.74,6),
        ("碎拍填充",610,1260,.68,5),("转场滚奏",1020,335,.66,10),("合成拍手",330,1120,.69,3),("结束重拍",590,220,.38,2)]
}
BANK = {f"S{i:03}": (kind,*row) for i,(kind,row) in enumerate(
        ((k,r) for k,items in VOICES.items() for r in items),1)}


@lru_cache(maxsize=80)
def synth(code):
    """Deterministic 48 kHz PCM with independent oscillator, noise, envelope and note scheduling."""
    kind,_,ms,hz,ratio,count=BANK[code]
    rng=Random(1200+int(code[1:]))
    n=round(ms*RATE/1000)
    data=[0.]*n
    sweep=kind=="滑动"
    for j in range(count):
        m=j/max(1,count-1)
        step=n/(count+(.7 if kind in ("闪光","旋律","提示") else 0))
        start=round(step*j)
        length=min(n-start,round(step*(1.78 if kind in ("闪光","旋律","提示") else 1)))
        f=hz*ratio**m
        if kind in ("闪光","旋律"):
            scale=[0,4,7,12,16,19,24,28] if ratio>1 else [0,-3,-5,-7,-10,-12,-15,-17]
            f=hz*2**(scale[j]/12)
        if kind=="点击":f*=rng.uniform(.81,1.22)
        phase=smoothed=old=0.
        for i in range(length):
            u=i/length
            a=min(1,i/48,(length-1-i)/96)
            pitch=f
            if kind=="冲击":pitch=hz*(ratio+(1-ratio)*exp(-15*u))
            elif kind=="弹跳":pitch=hz*ratio**u*(1+.19*sin(tau*(3+int(code[1:])%4)*u)*exp(-3*u))
            elif sweep or count==1 and kind in ("点击","科技","警示"):pitch=hz*ratio**u
            phase+=min(12000,pitch)*tau/RATE
            tone=sin(phase)
            if kind in ("提示","闪光","旋律"):
                v=tone+.29*sin(phase*2.006)*exp(-3*u)+.12*sin(phase*3.98)*exp(-7*u)
                a*=exp(-u*(3.8 if kind=="旋律" else 5.4))
            elif sweep:
                raw=rng.uniform(-1,1)
                smoothed+=min(.93,pitch*5/RATE)*(raw-smoothed)
                v=smoothed+.018*tone
                a*=sin(pi*u)**(1.1 if ratio<1 else 1.9)
            elif kind=="冲击":
                v=tone+.32*sin(phase*2.1)+rng.uniform(-1,1)*exp(-25*u)
                a*=exp(-6.8*u)
            elif kind in ("点击","节奏"):
                raw=rng.uniform(-1,1)
                smoothed+=min(.94,f*8/RATE)*(raw-smoothed)
                v=(raw-old)*.42 if f>2200 else smoothed+.5*tone
                old=raw
                a*=exp(-u*(7 if kind=="点击" else 4.6))
            elif kind=="科技":
                v=tone+.27*sin(phase*3)+.2*sin(phase*5)
                a*=min(1,(1-u)*4)*(.7+.3*cos(phase*.04))
            elif kind=="警示":
                v=tone+.42*sin(phase*2.01)+.2*sin(phase*3)
                a*=min(1,max(0,(.83-u)*10))
            else:
                v=tone+.19*sin(phase*2)
                a*=sin(pi*u)**.58*exp(-1.5*u)
            data[start+i]+=v*a
    gain=24900/max(.00001,max(map(abs,data)))
    pcm=array("h")
    for i,x in enumerate(data):
        pan=(i/n-.5)*1.6*(1 if code=="S011" else -1) if code in ("S010","S011") else 0
        pcm.extend((round(x*gain*min(1,1-pan)),round(x*gain*min(1,1+pan))))
    buf=io.BytesIO()
    with wave.open(buf,"wb") as out:
        out.setparams((2,2,RATE,0,"NONE","not compressed"))
        out.writeframes(pcm.tobytes())
    return buf.getvalue()


def custom():
    if os.getenv("CUTBRIO_SOUNDS"):return Path(os.environ["CUTBRIO_SOUNDS"]).resolve()
    if CONFIG.exists():return Path(json.loads(CONFIG.read_text("utf8"))["folder"])
    return CONFIG.parent/"sounds"/"user"


def sound_settings(folder=None,reset=False):
    """查看音效包设置。folder 指定独立用户音效目录，reset 恢复默认路径。不会迁移或删除已有文件。"""
    if reset or folder is not None:
        if os.getenv("CUTBRIO_SOUNDS"):raise ValueError("用户目录已由 CUTBRIO_SOUNDS 指定")
        if reset and folder is not None:raise ValueError("folder 和 reset 只能选择一个")
        if reset:CONFIG.unlink(missing_ok=True)
        else:
            path=Path(folder).expanduser().resolve()
            if path==FACTORY or path.is_relative_to(FACTORY) or FACTORY.is_relative_to(path):
                raise ValueError("用户目录与内置目录不得重叠")
            path.mkdir(parents=True,exist_ok=True)
            CONFIG.parent.mkdir(parents=True,exist_ok=True)
            from uuid import uuid4
            tmp=CONFIG.with_suffix("."+uuid4().hex)
            tmp.write_text(json.dumps({"folder":str(path)},ensure_ascii=False),encoding="utf8")
            tmp.replace(CONFIG)
    return dict(factory=str(FACTORY),folder=str(custom()),formats=sorted(FORMATS),synth=len(BANK))


def files(root):
    if not root.is_dir():return
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in FORMATS and path.resolve().is_relative_to(root.resolve()):
            yield path


def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def audio_file(path):
    if path.suffix.lower() not in FORMATS:raise ValueError("仅支持独立音频文件")
    meta=source_info(path)
    if meta["kind"]!="audio" or meta["seconds"]<=0:raise ValueError("无有效时长或含视频流")
    return meta


def audio_index():
    for prefix,root in (("builtin",FACTORY),("user",custom())):
        for path in files(root):
            yield prefix+":"+path.relative_to(root).as_posix(),path


def sound_add(path):
    """向当前用户包复制一个音效或递归导入目录。跳过同内容，不覆盖同名文件，返回添加、跳过与失败清单。"""
    src=Path(path).expanduser().resolve(strict=True)
    dest=custom()
    if dest.is_relative_to(FACTORY) or FACTORY.is_relative_to(dest):raise ValueError("内置目录只读")
    candidates=list(files(src)) if src.is_dir() else [src]
    if not candidates:raise ValueError("没有找到支持的音频文件")
    seen={digest(file):key for key,file in audio_index()}
    added,skipped,failed=[],[],[]
    for file in candidates:
        try:
            info=audio_file(file)
            sha=digest(file)
            if sha in seen:
                skipped.append(dict(file=file.name,existing=seen[sha]))
                continue
            target=dest/file.name
            if target.exists():target=dest/(file.stem+"-"+sha[:10]+file.suffix)
            with output_file(target,FORMATS) as tmp:
                shutil.copyfile(file,tmp)
                if sha!=digest(tmp):raise ValueError("音效在复制期间发生变化")
                ffmpeg(["-protocol_whitelist","file","-i",tmp,"-map","0:a:0","-f","null","-"])
            key="user:"+target.name
            seen[sha]=key
            added.append(dict(sound=key,seconds=info["seconds"],sha256=sha))
        except (ValueError,OSError,RuntimeError) as exc:
            failed.append(dict(file=file.name,reason=str(exc)))
    return dict(folder=str(dest),added=added,skipped=skipped,failed=failed)


def sounds(query="",category=None):
    """按名称或分类列出合成、内置和用户音效。使用返回的完整编号可避免同名歧义。"""
    result={code:dict(name=v[1],category=v[0],seconds=v[2]/1000,kind="synth") for code,v in BANK.items()}
    for code,path in audio_index():
        try:meta=audio_file(path)
        except (ValueError,OSError):continue
        result[code]=dict(name=path.stem,category="内置录音" if code.startswith("builtin:") else "用户音效",
                          seconds=meta["seconds"],kind=code.split(":")[0])
    return {k:v for k,v in result.items() if (category is None or v["category"]==category)
            and query.casefold() in (k+" "+v["name"]+" "+v["category"]).casefold()}


def resolve(sound,path):
    if (sound is None)==(path is None):raise ValueError("请选择 sound 或单文件 path")
    if path is not None:
        file=Path(path).resolve(strict=True)
        return file.name,file,audio_file(file)["seconds"]
    if sound in BANK:return sound,None,BANK[sound][2]/1000
    index=dict(audio_index())
    if sound in index:key=sound
    else:
        found=[k for k,v in index.items() if v.stem==sound]+[k for k,r in BANK.items() if r[1]==sound]
        if len(found)!=1:raise ValueError("音效不存在或重名，请用 sounds 查询完整编号")
        key=found[0]
    if key in BANK:return key,None,BANK[key][2]/1000
    return key,index[key],audio_file(index[key])["seconds"]


def sound_preview(output,sound=None,path=None):
    """试听内置、合成或文件音效，写出 48 kHz 立体声 WAV。"""
    key,src,seconds=resolve(sound,path)
    with output_file(output,{".wav"}) as tmp:
        if src is None:tmp.write_bytes(synth(key))
        else:ffmpeg(["-protocol_whitelist","file","-i",src,"-map","0:a:0","-ar",RATE,"-ac",2,"-c:a","pcm_s16le",tmp])
    return dict(path=str(Path(output).resolve()),sound=key,seconds=seconds)

def bind(s,allocate,sound=None,path=None,gain=-9,at="in",offset=0):
    code,file,seconds=resolve(sound,path)
    if at not in ("in","accent","out"):number(at,0,integer=True)
    cue=dict(sound=code,seconds=seconds,gain=number(gain,-96,12),at=at,offset=number(offset,integer=True))
    if file is not None:
        cue["asset"]=tl.import_(s,allocate,str(file))["id"]
    return cue


def event(cue,start,length,track,id):
    return dict(id=id,layer="sound",kind="audio",track=track,start=start,length=length,
                speed=1,offset=0,reverse=False,phase=0,enabled=True,audio=True,
                props={"gain":cue["gain"]},keys={},effects=[],sound=cue["sound"],
                **({"asset":cue["asset"]} if "asset" in cue else {}))


@tl.action("SFX")
def sfx(s,allocate,start,sound=None,path=None,track="A2",gain=-9,length=None,id=None):
    """插入单个音效。sound 为编号或名称，path 直接使用本地音频，不加入用户包。时长默认取完整音效。"""
    if tl.track_by_id(s,track)["kind"]!="audio":raise ValueError("需要音轨")
    cue=bind(s,allocate,sound,path,gain)
    frames=max(1,ceil(cue["seconds"]*s["fps"])) if length is None else number(length,1,integer=True)
    clip=event(cue,number(start,0,integer=True),frames,track,id)
    return {**tl.put(s,allocate,clip,id),"sound":cue["sound"]}


def tied(c,fps):
    """Expand at render time so moving or stretching a title keeps sound cues aligned."""
    from .lettering import timing
    art=c["lettering"]
    n=art.get("duration",c["length"])
    phase=art.get("phase",0)
    intro,outro=timing(art["style"],n,fps)
    for j,cue in enumerate(c.get("cues",[])):
        f={"in":0,"accent":min(intro,n-1),"out":max(0,n-max(1,outro))}.get(cue["at"],cue["at"])
        f+=cue["offset"]-phase
        span=max(1,ceil(cue["seconds"]*fps))
        begin=max(f,0)
        count=min(c["length"],f+span)-begin
        if count<=0:continue
        item=event(cue,c["start"]+begin,count,c["track"],"@"+c["id"]+str(j))
        item["offset"]=(begin-f)/fps
        item["props"]["fade_out"]=min(1,count) if f+span>c["length"] and phase+c["length"]>=n else 0
        yield item


def materialize(s,item,folder):
    if item.get("asset"):
        return s["assets"][item["asset"]]
    code=item["sound"]
    if code not in BANK:raise ValueError("工程引用了不存在的合成音效")
    dest=folder/(code+".wav")
    if not dest.exists():dest.write_bytes(synth(code))
    return source_info(dest)
