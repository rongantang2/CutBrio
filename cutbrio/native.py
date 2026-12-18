"""In-process Windows media engine. Public calls only accept CutBrio-generated options."""
import _ctypes
import ctypes as ct
from functools import lru_cache
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Lock, Thread

LIB = Path(__file__).resolve().parents[1] / "runtime" / "engine"
CORE = LIB / "CutBrioCore.dll"
RENDER = LIB / "CutBrioRender.dll"
VISITOR = ct.CFUNCTYPE(None, ct.c_int, ct.c_int, ct.c_char_p, ct.c_char_p)
_INTS = {"index", "width", "height", "channels", "rotation", "attached_pic", "rpu_present_flag",
         "bl_present_flag", "el_present_flag"}
_first = Lock()
_init = Lock()


SHARED = ("avcodec-63.dll", "avformat-63.dll", "avutil-61.dll", "swresample-7.dll",
          "swscale-10.dll", "avfilter-12.dll", "avdevice-63.dll")


def check_install():
    missing = [name for name in SHARED if not (LIB / name).is_file()]
    if missing:
        raise RuntimeError("安装尚未完成。请在 CutBrio 目录运行 Setup.cmd，再运行 运行自检.cmd。"
                           " Setup incomplete. Run Setup.cmd, then CutBrio.exe doctor. Missing: "
                           + ", ".join(missing))
    for name in ("CutBrioFX.dll", CORE.name, RENDER.name):
        if not (LIB / name).is_file():
            raise RuntimeError(f"安装包不完整，请重新解压并运行 Setup.cmd。 Extract the full ZIP. Missing: {name}")


@lru_cache(maxsize=1)
def core():
    with _init:
        check_install()
        # Restrict DLL lookups to the engine directory and Windows system libraries.
        dll = ct.CDLL(str(CORE), winmode=0x1100)
        dll.ac_version.restype = ct.c_char_p
        dll.ac_inspect.argtypes = [ct.c_char_p, VISITOR, ct.c_char_p, ct.c_int]
        dll.ac_enumerate.argtypes = [ct.c_int, VISITOR]
        dll.ac_enumerate.restype = None
        dll.ac_filter.argtypes = [ct.c_char_p]
        dll.ac_log.argtypes = [ct.c_char_p, ct.c_int]
        dll.ac_init.restype = None
        dll.ac_init()
        return dll


def capabilities(kind):
    found = []
    def visit(index, side, name, about):
        found.append((name+b"  "+about).decode("utf8","replace"))
    core().ac_enumerate({"filters": 0, "encoders": 1}[kind], VISITOR(visit))
    return found


def describe(path):
    streams, fmt = [], {}
    def accept(index, side, key, value):
        k, v = key.decode(), value.decode("utf-8", "replace")
        if index < 0:
            obj = fmt
        else:
            while len(streams) <= index:
                streams.append({})
            obj = streams[index]
            if side >= 0:
                sides = obj.setdefault("side_data_list", [])
                while len(sides) <= side:
                    sides.append({})
                obj = sides[side]
        if k == "duration_us":
            obj["duration"] = int(v) / 1_000_000
        elif k == "comment":
            obj["tags"] = {"comment": v}
        elif k == "attached_pic":
            obj["disposition"] = {k: int(v)}
        else:
            obj[k] = int(v) if k in _INTS or k.startswith("dv_") else v

    error = ct.create_string_buffer(1024)
    if core().ac_inspect(str(path).encode(), VISITOR(accept), error, len(error)) < 0:
        raise ValueError(f"无法读取媒体 {path} {error.value.decode('utf-8', 'replace')}")
    return {"streams": streams, "format": fmt}


def _bind(args, cwd):
    args = ["cutbrio", *map(str, args)]
    if cwd and "-/filter_complex" in args:
        # No process-wide chdir. libass needs both graph- and option-level escaping.
        i = args.index("-/filter_complex")
        graph = (Path(cwd) / args[i+1]).read_text(encoding="utf-8")
        title = (Path(cwd) / "titles.ass").resolve().as_posix()
        title = title.replace(":", r"\:").replace("'", r"\'")
        graph = graph.replace("ass=filename=titles.ass", "ass=filename='" + title.replace("'",r"'\''") + "'")
        args[i:i+2] = ["-filter_complex", graph]
    if any("\x00" in a for a in args):
        raise ValueError("参数包含空字符")
    return args


class Session:
    """Isolate scheduler globals per live job. The large codec libraries remain shared."""
    def __init__(self, args, cwd=None):
        self.args = _bind(args, cwd)
        self.lib = None
        self.folder = None
        self.primary = False
        self.result = None
        self.message = ""
        self.thread = None
        self.fds = []
        self.reader = self.writer = None

    def __enter__(self):
        self.engine = core()
        self.primary = _first.acquire(blocking=False)
        try:
            path = RENDER
            if not self.primary:
                # Concurrent layer decoders need independent front-end state.
                self.folder = TemporaryDirectory(prefix="cutbrio-job-")
                path = Path(self.folder.name) / RENDER.name
                shutil.copyfile(RENDER, path)
            with os.add_dll_directory(str(LIB)):
                self.lib = ct.CDLL(str(path), winmode=0x1500)
            self.lib.ac_run.argtypes = [ct.c_int, ct.POINTER(ct.c_char_p)]
            self.lib.ac_cancel.restype = None
            for name, write in [("pipe:0", False), ("pipe:1", True)]:
                if name not in self.args:
                    continue
                # Both CPython 3.12 and the pinned FFmpeg libraries use the Windows
                # Universal CRT. libavformat duplicates the passed descriptor.
                r, w = os.pipe()
                fd = w if write else r
                self.fds.append(fd)
                if write:
                    self.reader = os.fdopen(r, "rb")
                else:
                    self.writer = os.fdopen(w, "wb")
                self.args[self.args.index(name)] = f"pipe:{fd}"
            return self
        except BaseException:
            self.close()
            raise

    def _close_fds(self):
        while self.fds:
            os.close(self.fds.pop())

    def execute(self):
        try:
            argv = (ct.c_char_p * (len(self.args)+1))(*(a.encode() for a in self.args))
            if self.primary:
                self.engine.ac_log(None, 0)
            self.result = self.lib.ac_run(len(self.args), argv)
            if self.primary:
                buf = ct.create_string_buffer(32768)
                n = self.engine.ac_log(buf, len(buf))
                self.message = buf.raw[:n].decode("utf8", "replace")
        except Exception as exc:
            self.message = str(exc)
            self.result = -1
        finally:
            self._close_fds()

    def start(self):
        self.thread = Thread(target=self.execute, name="CutBrio media")
        self.thread.start()
        return self

    def finish(self, cancelled=None):
        if self.writer:
            self.writer.close()
        if self.thread:
            while self.thread.is_alive():
                self.thread.join(.2 if cancelled else None)
                if cancelled and cancelled():
                    self.lib.ac_cancel()
                    raise InterruptedError("任务取消")
        if self.result != 0:
            raise ValueError(f"媒体处理失败 ({self.result}) {self.message[-3000:]}")

    def close(self):
        if self.thread and self.thread.is_alive():
            self.lib.ac_cancel()
        for f in (self.reader, self.writer):
            if f and not f.closed:
                try:
                    f.close()
                except BrokenPipeError:
                    pass
        if self.thread and self.thread.ident is not None:
            self.thread.join()
        self._close_fds()
        if self.lib:
            _ctypes.FreeLibrary(self.lib._handle)
            self.lib = None
        if self.primary:
            self.primary = False
            _first.release()
        if self.folder:
            self.folder.cleanup()

    def __exit__(self, *exc):
        self.close()


def render(args, cwd=None, cancelled=None, data=None):
    with Session(args, cwd) as job:
        if job.reader or job.writer or cancelled:
            job.start()
        else:
            job.execute()
        if job.writer:
            job.writer.write(data or b"")
            job.writer.close()
        result = job.reader.read() if job.reader else b""
        job.finish(cancelled)
        return result, job.message
