"""Developer utility. Sample only a synthetic RGB lattice, never a user's media."""
import argparse
from array import array
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cutbrio import color, native

SIZE = 33


def reference(transfer, grid):
    # The whole input is one raw RGB test pattern. R varies fastest in a .cube file.
    params = f"setparams=range=pc:color_primaries=bt2020:color_trc={transfer}:colorspace=gbr"
    mapping = ("libplacebo=format=gbrp16le:range=pc:colorspace=gbr:color_primaries=bt709:"
               "color_trc=bt709:tonemapping=bt.2446a:peak_detect=false:contrast_recovery=0:"
               "apply_dolbyvision=false:dithering=none")
    cmd = ["-nostdin", "-hide_banner", "-v", "error", "-xerror", *color.DEVICE, "-f", "rawvideo",
           "-pix_fmt", "gbrp16le", "-s", f"{SIZE**2}x{SIZE}", "-i", "pipe:0",
           "-vf", f"{params},{mapping}", "-frames:v", "1", "-pix_fmt", "gbrp16le",
           "-f", "rawvideo", "pipe:1"]
    raw = array("H", native.render(cmd, data=grid)[0])
    n = SIZE**3
    if len(raw) != 3*n:
        raise ValueError("Incomplete colour lattice")
    return [(raw[2*n+i],raw[i],raw[n+i]) for i in range(n)]


def build(dest):
    dest.mkdir(parents=True, exist_ok=True)
    values = [round(i * 65535 / (SIZE-1)) for i in range(SIZE)]
    grid = array("H", (values[(i//stride) % SIZE] for stride in (SIZE, SIZE**2, 1)
                       for i in range(SIZE**3))).tobytes()
    for trc, name in color.HDR.items():
        rgb = reference(trc, grid)
        gray = rgb[::SIZE**2+SIZE+1]
        print(name, [tuple(round(v/257) for v in p) for p in gray[::4]])
        if any(max(p)-min(p)>512 for p in gray) or min(gray[-1])<62000 or max(gray[0])>512:
            raise ValueError("Invalid neutral ramp")
        with (dest/(name+".cube")).open("x", encoding="ascii", newline="\n") as f:
            f.write(f"LUT_3D_SIZE {SIZE}\n")
            for pixel in rgb:
                f.write(" ".join(f"{v/65535:.6f}" for v in pixel)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path, help="New directory for candidate lookup tables")
    build(parser.parse_args().directory)
