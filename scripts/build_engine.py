"""Compile the CutBrio Windows engine using pinned FFmpeg 9.1 sources and matching shared SDK."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "build" / "native050"
NATIVE = ROOT / "native"
SRC_SHA = "1a4d394ae63d190a526cd052eb4415c156b5c5e2df37efab41a7de0b8fde2433"
SDK_SHA = "6bc6f09cd4379ed914489728044c1e0115861a9d47f7a1c07d71b8bec02708d7"


FILTER_ARCHIVES = {
    "218c42a98673874def81eca896f457c262983ba369f2caccc9e6e089ea1bfb93",
    "23ef0844f2fcf952eac50a7cdf34e374be8afd83a080d42c2c2006dabe30f385",
}


def copy_filters(archive, target):
    # Use the same FFmpeg 9.1 release branch, x64 UCRT and public library ABI.
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() not in FILTER_ARCHIVES:
            raise ValueError("Unexpected FFmpeg-Builds archive")
    with zipfile.ZipFile(archive) as z:
        for item in ("avfilter-12.dll", "avdevice-63.dll", "LICENSE.txt"):
            entry, = (n for n in z.namelist() if n.endswith("/"+item))
            dest = target/("FILTER-LICENSE.txt" if item=="LICENSE.txt" else item)
            with z.open(entry) as src, dest.open("wb") as out:
                shutil.copyfileobj(src,out)


def unpack(archive, digest, destination):
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"Wrong archive {archive}")
    destination.mkdir(parents=True, exist_ok=True)
    subprocess.run(["tar.exe", "-xf", archive, "-C", destination], check=True)


def prepare(src, gen):
    # Compile the upstream scheduler as a callable DLL. No main, argv from
    # GetCommandLineW, signal handlers, global chdir or stdio redirection.
    (gen/"libavutil").mkdir(parents=True, exist_ok=True)
    (gen/"libavutil"/"ffversion.h").write_text('#define FFMPEG_VERSION "9.1"\n')
    (gen/"libavutil"/"avconfig.h").write_text('#define AV_HAVE_BIGENDIAN 0\n#define AV_HAVE_FAST_UNALIGNED 1\n')
    tools = src/"fftools"
    main = (tools/"ffmpeg.c").read_text(encoding="utf8")
    lo = main.index("static void\nsigterm_handler")
    hi = main.index("/* read a key without blocking */", lo)
    main = main[:lo] + """
void term_init(void) {}
__declspec(dllexport) void ac_cancel(void) {
    atomic_store(&received_nb_signals, 2);
}
""" + main[hi:]
    main = main.replace("static volatile int received_nb_signals", "static atomic_int received_nb_signals")
    main = main.replace("int main(int argc", "__declspec(dllexport) int ac_run(int argc")
    main = main.replace("    avdevice_register_all();","")
    main = main.replace("    init_dynload();","").replace("    setvbuf(stderr,NULL,_IONBF,0);","")
    main += "\nconst unsigned char ff_graph_css_data[]={0}, ff_graph_html_data[]={0};\n"
    main += "const unsigned int ff_graph_css_len=0, ff_graph_html_len=0;\n"
    (gen/"render.c").write_text(main,encoding="utf8")
    util = (tools/"cmdutils.c").read_text(encoding="utf8")
    util = util.replace('env = getenv_utf8("FFREPORT");', 'env = NULL;')
    (gen/"cmdutils.c").write_text(util,encoding="utf8")
    # Only the per-pixel LUT is independent of slice boundaries. Retain the
    # previous number of slices for zscale dithering, resizers and other filters.
    filters = (tools/"ffmpeg_filter.c").read_text(encoding="utf8")
    filters = filters.replace("    cleanup_filtergraph(fg, fgt);\n    fgt->graph = avfilter_graph_alloc();",
        """    const int parallel_lut = !simple && filter_complex_nbthreads == 2 &&
                             graph_desc && strstr(graph_desc, "lut3d=file=");
    cleanup_filtergraph(fg, fgt);
    fgt->graph = avfilter_graph_alloc();""")
    filters = filters.replace("fgt->graph->nb_threads = filter_complex_nbthreads;",
        "fgt->graph->nb_threads = parallel_lut ? 8 : filter_complex_nbthreads;")
    marker = "    if ((ret = avfilter_graph_config(fgt->graph, NULL)) < 0)"
    filters = filters.replace(marker, """    if (parallel_lut) {
        for (unsigned k=0; k<fgt->graph->nb_filters; k++) {
            AVFilterContext *ctx = fgt->graph->filters[k];
            if (strcmp(ctx->filter->name, "lut3d"))
                ctx->nb_threads = 2;
        }
        if ((ret=av_opt_set(fgt->graph, "scale_sws_opts", "threads=2", 0)) < 0)
            goto fail;
    }
""" + marker)
    (gen/"ffmpeg_filter.c").write_text(filters,encoding="utf8")
    return [gen/"render.c", gen/"cmdutils.c", tools/"opt_common.c", tools/"sync_queue.c",
            tools/"thread_queue.c", tools/"resources"/"resman.c", tools/"graph"/"graphprint.c",
            gen/"ffmpeg_filter.c", *sorted(f for f in tools.glob("ffmpeg_*.c") if f.name!="ffmpeg_filter.c"), *sorted((tools/"textformat").glob("*.c"))]


def build(zig, src, sdk, target, compile_only):
    gen = WORK / "generated"
    files = prepare(src, gen)
    flags = [zig,"cc","-target","x86_64-windows-gnu","-O2","-fno-sanitize=undefined","-std=gnu17",
             "-DNDEBUG","-Wno-switch","-Wno-parentheses","-Wno-pointer-sign","-Wno-deprecated-declarations",
             "-I",gen,"-I",src/"compat"/"stdbit","-I",NATIVE,"-I",src,"-I",src/"fftools"]
    flags.append(f"-ffile-prefix-map={ROOT}=.")
    def compile_one(srcfile):
        obj = gen/(srcfile.stem+".obj")
        subprocess.run([*flags,"-c",srcfile,"-o",obj],check=True)
        return obj
    with ThreadPoolExecutor(5) as ex:
        objects = list(ex.map(compile_one, [NATIVE/"core.c",*files]))
    if compile_only:
        return
    target.mkdir(exist_ok=True,parents=True)
    names = ("avcodec","avutil","avformat","avdevice","avfilter","swresample","swscale")
    libs = [sdk/"lib"/(n+".lib") for n in names]
    for name, objs in [("CutBrioCore",objects[:1]),("CutBrioRender",objects[1:])]:
        dest = gen/(name+".dll")
        subprocess.run([zig,"cc","-target","x86_64-windows-gnu","-shared","-s","-o",dest,*objs,*libs],check=True)
        shutil.copy2(dest,target/dest.name)
    copy_filters(WORK/"bt.zip", target)
    for name in names:
        if name in ("avfilter", "avdevice"):
            continue
        dll, = (sdk/"bin").glob(name+"-*.dll")
        shutil.copy2(dll,target/dll.name)
    for name in ("LICENSE","README.txt"):
        shutil.copy2(sdk/name,target/name)
    subprocess.run([sys.executable, '-I', '-B', ROOT/'scripts'/'build_fx.py',
                    '--zig', zig, '--out', target], check=True)
    print(target)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--zig",type=Path,default=WORK/"compiler"/"ziglang"/"zig.exe")
    parser.add_argument("--out",type=Path,default=ROOT/"runtime"/"engine")
    parser.add_argument("--compile-only",action="store_true")
    parser.add_argument("--unpack",action="store_true")
    args = parser.parse_args()
    if args.unpack:
        unpack(WORK/"ffsrc.tar.xz",SRC_SHA,WORK/"sdk")
        unpack(WORK/"gyan.7z",SDK_SHA,WORK/"gyan")
    sdk = next((WORK/"gyan").glob("ffmpeg-*-shared*"),None)
    if not args.compile_only and not sdk:
        raise SystemExit("Missing shared SDK, see docs/开发.md")
    build(args.zig.resolve(), WORK/"sdk"/"ffmpeg-9.1",sdk,args.out.resolve(),args.compile_only)


if __name__ == "__main__":
    main()
