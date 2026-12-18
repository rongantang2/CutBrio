# Licensing and third-party software

CutBrio's original code is distributed under [GNU GPL version 3 only](LICENSE), SPDX `GPL-3.0-only`. This distribution comes without warranty. The following components retain their own copyright notices and terms. The license of the editor does not grant permission to use other people's footage, fonts, voices or music.

| Component | Use and source |
| --- | --- |
| [FFmpeg 9.1](https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz) | CutBrioRender.dll incorporates modified fftools code. GPLv3 distribution. The setup ZIP contains the complete upstream archive in `sources/ffsrc.tar.xz` and the [reproducible transformations](scripts/build_engine.py). Changes for CutBrio 0.7.0 on 2026-12-18 include callable entry points, cancellation, terminal and signal handling, reporting and thread options. Retain upstream notices and [license details](https://ffmpeg.org/legal.html). |
| [Gyan](https://www.gyan.dev/ffmpeg/builds/) and [FFmpeg-Builds](https://github.com/FFmpeg-Builds/FFmpeg-Builds) | GPLv3 shared libraries. [Setup](docs/Install.md) retrieves five Gyan libraries and two FFmpeg-Builds libraries (avfilter, avdevice) from the upstream releases. These seven DLLs are excluded from the public ZIP. See runtime/engine/LICENSE, FILTER-LICENSE.txt and README.txt in the setup ZIP. The Gyan configuration only describes its own build. |
| [CPython](https://www.python.org/downloads/) 3.12 for Windows | Python Software Foundation License and included notices in runtime/python/LICENSE.txt. The subset omits test modules, Tk and TLS. CPython includes separate third-party components and Microsoft runtime files subject to their respective terms. |
| [Pillow 13.0.0](https://pypi.org/project/pillow/13.0.0/) | Python modules, imaging and FreeType extensions. See runtime/python/Lib/site-packages/pillow-13.0.0.dist-info/licenses/LICENSE for copyright and bundled library terms. |
| [Zig 0.13](https://ziglang.org/) and Windows .NET Framework compiler | Build tools only. Neither compiler is bundled. System fonts are resolved locally. |

[Build instructions](docs/Build.md) · [Pinned archives](docs/开发.md#重建媒体内核)

The Windows package carries the application source and build scripts alongside its executables. A separate source snapshot accompanies the same version. Any redistribution of an installed runtime must account for the additional libraries and their corresponding source requirements. The Windows setup ZIP includes 12 selected MP3 sound effects under `resources/sounds/factory`. The GPL statement above covers original code. It does not grant a separate license to redistribute these recordings. Check permissions before reusing or redistributing the audio. Local sound preferences and user libraries are excluded.
