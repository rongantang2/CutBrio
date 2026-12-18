"""Build a self-contained preview catalog from this installation and synthetic graphics."""
from pathlib import Path
import json
import sys
import os
from tempfile import TemporaryDirectory
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cutbrio import api,lettering
from cutbrio.typeart import render_tile
from cutbrio.raster import Canvas


def showcase(out):
    out.mkdir(parents=True,exist_ok=False)
    media=out/"media"
    media.mkdir()
    canvas=Canvas()
    s=dict(width=480,height=230,fps=30,assets={})
    font=ImageFont.truetype(str(lettering.font_path("msyhbd.ttc")),20)
    titles=[]
    samples=[1,41,86,108,131,152,181,216,241,246,264,280,296]
    grid=Image.new("RGB",(4*320,4*176),"#0E1727")
    for i,(key,row) in enumerate(lettering.BANK.items()):
        text=row["name"].split("·")[0]
        c=dict(text=text,length=42,lettering=dict(template=key,style=dict(size=40)))
        tile,pos=render_tile(canvas,s,c,14)
        card=Image.new("RGBA",(480,230),"#172438")
        card.alpha_composite(tile,pos)
        path="media/"+key+".png"
        card.convert("RGB").save(out/path)
        titles.append([key,row["name"],row["category"],path,row["sound"]])
        if i+1 in samples+[11,66,111]:
            j=(samples+[11,66,111]).index(i+1)
            x,y=j%4*320,j//4*176
            grid.paste(card.resize((318,152)),(x,y))
            ImageDraw.Draw(grid).text((x+160,y+161),key,font=font,fill="#96DECE",anchor="mm")
    grid.save(out/"overview.png")
    sounds=[]
    for k,v in api.sounds().items():
        if v["kind"]=="user":continue
        path="media/a%03d.wav"%len(sounds)
        api.sound_preview(str(out/path),sound=k)
        sounds.append([k,v["name"],v["category"],path,v["seconds"]])
    index=PAGE.replace("TITLE_DATA",json.dumps(titles)).replace("AUDIO_DATA",json.dumps(sounds))
    (out/"index.html").write_text(index,"utf8")
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        p=str(root/"sample.cutbrio")
        api.create(p,960,540,30)
        ops=[]
        for i,n in enumerate(samples):
            key="HZ%03d"%n
            row=lettering.BANK[key]
            code=row["sound"]
            if i in (1,6,12):
                external={1:"叮",6:"疑惑",12:"叮铃"}[i]
                if any(s[0]=="builtin:"+external+".mp3" for s in sounds):code="builtin:"+external+".mp3"
            bg=Image.new("RGB",(960,540),"#121D2D")
            d=ImageDraw.Draw(bg)
            for j in range(540):d.line((0,j,960,j),(18+j//46,29+j//27,45+j//24))
            d.text((42,39),"CutBrio     /     0.7.0",font=font,fill="#F5F8FE")
            d.text((918,39),"%02d   /   %02d"%(i+1,len(samples)),font=font,fill="#85E7CD",anchor="ra")
            d.text((42,461),key+"    "+row["name"]+"    /    "+row["category"],font=font,fill="#BED2E5")
            d.text((918,461),code,font=font,fill="#85E7CD",anchor="ra")
            d.line((42,501,918,501),fill="#425066",width=3)
            d.line((42,501,42+876*(i+1)/len(samples),501),fill="#85E7CD",width=3)
            file=root/(key+".png")
            bg.save(file)
            ops.extend([dict(op="import",id=key,path=str(file)),
                        dict(op="place",asset=key,start=42*i,length=42),
                        dict(op="headline",start=42*i,length=42,text=row["name"].split("·")[0],template=key,
                             style=dict(size=84),cues=[dict(sound=code,offset=2)])])
        api.edit(p,ops)
        output=str(out/"demo.mp4")
        api.export(p,output)
        info=api.verify(output)
        assert info["decoded"] and info["audio"] is not None and int(info["frames"])==len(samples)*42
        print(len(titles),len(sounds),info["frames"],info["tagged_sdr709"])

PAGE="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>CutBrio · 花字与音效</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0e1725;color:#f1f6fb;font:15px "Microsoft YaHei",sans-serif}
main{max-width:1440px;margin:auto;padding:28px 4%}header,nav,footer{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header{justify-content:space-between}h1{font-size:25px;margin:0}small{color:#86e5cd;font-weight:600;letter-spacing:2px}
button,input,select,a{font:inherit;border-radius:8px;padding:10px 14px;color:inherit;background:#1d2f49;border:1px solid #314561;cursor:pointer;text-decoration:none}
nav{padding:18px 0;position:sticky;top:0;background:#0e1725f5;z-index:1}input{flex:1;min-width:165px}
button:hover,a:hover{border-color:#80e9ce}.on{background:#80e9ce;color:#102939}
section{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,270px),1fr));gap:16px}
article{border-radius:13px;overflow:hidden;background:#172438;border:1px solid #23354c}
img{width:100%;display:block}footer{padding:14px;justify-content:space-between;gap:9px}b{font-weight:500}
span,i{color:#9eafc6;font-style:normal;font-size:13px}span{display:block;margin-top:6px}footer button{font-size:13px;padding:7px 10px}
</style><main><header><div><small>CUTBRIO   /   0.7.0</small><h1>花字与音效</h1></div><a href="demo.mp4">▶ 播放动态样片</a></header>
<nav><button id="v">花字</button><button id="a">音效</button><select aria-label="分类" id="cat"></select><input type="search" id="q" placeholder="搜索名称、分类或编号"><button id="stop">停止试听</button><i id="total"></i></nav>
<section id="list"></section></main><script>
const titles=TITLE_DATA,sounds=AUDIO_DATA,$=k=>document.getElementById(k),player=new Audio();
let items=titles,last;
function stop(){player.pause();if(last)last.className=''}
$('stop').onclick=stop;player.onended=stop;
function draw(){
 stop();let rows=items.filter(r=>(!$('cat').value||r[2]===$('cat').value)&&r.slice(0,3).join(' ').toLowerCase().includes($('q').value.trim().toLowerCase()));
 $('total').textContent=rows.length+' 项';let list=$('list');list.replaceChildren();
 for(let [id,name,cat,path,s] of rows){
 let node=document.createElement('article'),f=document.createElement('footer'),b=document.createElement('b'),sub=document.createElement('span'),btn=document.createElement('button');
 if(items===titles){let im=new Image();im.loading='lazy';im.src=path;im.alt=name;im.style.aspectRatio='480 / 230';node.append(im);path=sounds.find(x=>x[0]===s)[3]}
 b.textContent=name;sub.textContent=id+'  ·  '+cat;b.append(sub);
 btn.textContent=items===titles?'试听 '+s:'▶ '+s.toFixed(2)+' 秒';
 btn.onclick=()=>{stop();last=btn;btn.className='on';player.src=path;player.play().catch(()=>{btn.textContent='请检查音频文件';stop()})};
 f.append(b,btn);node.append(f);list.append(node)
 }}
function tab(rows){items=rows;$('v').className=items===titles?'on':'';$('a').className=items===sounds?'on':'';
 $('cat').replaceChildren(new Option('全部分类',''));for(let x of new Set(items.map(x=>x[2])))$('cat').add(new Option(x,x));$('q').value='';draw()}
$('v').textContent='花字 '+titles.length;$('a').textContent='音效 '+sounds.length;
$('v').onclick=()=>tab(titles);$('a').onclick=()=>tab(sounds);$('q').oninput=draw;$('cat').onchange=draw;tab(titles)
</script></html>"""

if __name__=="__main__":
    with TemporaryDirectory() as isolated:
        os.environ["CUTBRIO_SOUNDS"]=isolated
        showcase(Path(sys.argv[1]).resolve())
