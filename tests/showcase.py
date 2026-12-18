"""Render a labeled test reel from the same Canvas as export, using only synthetic layers."""
import sys
import os
from pathlib import Path
import tempfile
from copy import deepcopy
from time import perf_counter
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_presets import fixtures, recipe, BANK, fx, Canvas, api
from cutbrio import native, color, media


def fonts(size,bold=False):
    return ImageFont.truetype(str(Path(os.environ["WINDIR"])/"Fonts"/("msyhbd.ttc" if bold else "msyh.ttc")),size)


def board(root):
    project,state=fixtures(root,256,144,25)
    state["clips"]["caption"]["style"].update(size=32)
    cases=[]
    for k in range(1,201):
        s=deepcopy(state)
        args=recipe(k)
        fx(s,lambda n:"FX",**args)
        cases.append((k,s,args["id"]))
    return cases


def main(folder):
    folder.mkdir(parents=True,exist_ok=True)
    framecount=0
    start=perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        cases=board(Path(tmp))
        canvas=Canvas()
        first,sub,tag,small=fonts(29,True),fonts(20,True),fonts(17),fonts(15)
        W,H=1392,862
        dest=folder/"CutBrio-0.6.0-200FX.mp4"
        args=["-v","error","-nostdin","-n","-f","rawvideo","-pixel_format","rgb24",
              "-video_size",f"{W}x{H}","-framerate","25","-i","pipe:0",
              "-vf","format=rgba,"+color.ENCODE,*color.TAGS,
              "-c:v","libx264","-preset","medium","-crf","16","-movflags","+faststart"]
        try:
            with media.output_file(dest,{".mp4"}) as out,native.Session(args+[str(out)]) as enc:
                enc.start()
                for group in range(10):
                    header=Image.new("RGB",(W,H),"#101621")
                    pen=ImageDraw.Draw(header)
                    pen.text((25,17),"CutBrio    /    0.6.0",font=first,fill="#f4f7ff")
                    pen.text((314,26),"逐项渲染测试    ·    合成素材",font=tag,fill="#b9cadc")
                    pen.text((W-26,37),f"{group+1:02d}   /   10",anchor="rm",font=sub,fill="#58e1c1")
                    for k in range(group*20+1,group*20+21):
                        x,y=28+(k-1)%5*270,82+((k-1)%20)//5*191
                        pen.rounded_rectangle((x,y,x+255,y+143),8,fill="#253047")
                        pen.text((x+2,y+151),f"{k:03d}",font=small,fill="#58e1c1")
                        pen.text((x+46,y+149),BANK[str(k)][0],font=tag,fill="#ebf1fd")
                    for f in range(25):
                        frame=header.copy()
                        for k,s,key in cases[group*20:group*20+20]:
                            x,y=28+(k-1)%5*270,82+((k-1)%20)//5*191
                            layer=canvas.draw(s,f,True,key)
                            frame.paste(layer,(x,y),layer)
                        if f==10:frame.save(folder/f"group-{group+1:02d}.png")
                        # Hold each visual test sample for two ticks to make brief effects legible.
                        data=frame.tobytes()
                        enc.writer.write(data)
                        enc.writer.write(data)
                        framecount+=2
                    print(group+1,round(perf_counter()-start,2),flush=True)
                enc.finish()
        finally:canvas.close()
    info=api.verify(dest)
    assert info["decoded"] and info["tagged_sdr709"] and int(info["frames"])==framecount
    print("Verified",framecount,"frames, BT.709",dest)


if __name__=="__main__":main(Path(sys.argv[1]).resolve())
