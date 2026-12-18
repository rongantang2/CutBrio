"""Threaded field kernels on bounded, tightly packed RGBA buffers."""
from ctypes import CDLL, c_int, c_float, c_void_p, c_char_p, c_ubyte
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import os
from PIL import Image
from .native import LIB

THREADS = min(8, max(1, (os.cpu_count() or 4)//2))
pool = ThreadPoolExecutor(THREADS, thread_name_prefix="cutbrio-fx")


@lru_cache(1)
def kernels():
    dll = CDLL(str(LIB/"CutBrioFX.dll"), winmode=0x1100)
    dll.ac_rows.argtypes = [c_int]*5 + [c_void_p]*6 + [c_int]*2
    dll.ac_rows.restype = None
    dll.ac_distance.argtypes = [c_void_p,c_int,c_int,c_void_p]
    dll.ac_distance.restype = None
    return dll


def distance(img):
    w,h = img.size
    data = (c_float*(w*h))()
    kernels().ac_distance(img.convert("RGBA").tobytes(),w,h,data)
    return data


def field(mode,img,t,settings,other=None,history=(),radius=.24,outline=None):
    w,h = img.size
    lib = kernels()
    def raw(im):
        if im.mode!="RGBA" or im.size!=(w,h):
            raise ValueError("特效需要同尺寸的 RGBA 画面")
        return im.tobytes()
    if mode in (53,147) or 124<=mode<=133 or 141<=mode<=150:
        if other is None:
            raise ValueError("缺少特效参考层")
    if mode in (25,88,89,90,149,200) and (not history or mode==149 and len(history)%2):
        raise ValueError("时间取样数量错误")
    if mode==150 and outline is None:
        outline=field(150,img,t,settings,other,outline=False)
    d = distance(outline if isinstance(outline,Image.Image) else img) if (
        mode in (74,105,180,199) or mode==150 and outline is not False) else None
    args = (c_float*9)(t,*settings["center"],settings["strength"],settings["phase"],
                       settings.get("radius",radius),*settings["rgb"])
    src = raw(img)
    ref = raw(other) if other is not None else None
    series = (c_char_p*len(history))(*(raw(f) for f in history))
    out = (c_ubyte*(w*h*4))()
    def band(y):
        lib.ac_rows(mode,w,h,y,min(y+rows,h),src,ref,out,args,d,series,len(history),settings["seed"])
    rows = h if w*h<65000 else (h+THREADS-1)//THREADS
    if rows==h:
        band(0)
    else:
        list(pool.map(band,range(0,h,rows)))
    return Image.frombuffer("RGBA",(w,h),out,"raw","RGBA",0,1)
