# CutBrio v0.8.3

## CutBrio 0.8.3

**[下载整合包 / Download Windows x64 + Linux x86_64 ZIP](https://github.com/rongantang2/CutBrio/releases/download/v0.8.3/CutBrio-0.8.3-Unified-AI-Windows-Linux-x64.zip)** · 65.67 MB · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.8.3/SHA256SUMS.txt) · [Windows FFmpeg 9.1 对应源码与构建脚本](https://github.com/rongantang2/CutBrio/releases/download/v0.8.3/FFmpeg-9.1-Source.zip)

- Windows 和 Linux 共用一个 ZIP。完整解压后先读根目录 START_HERE.md，保留内层媒体 ZIP。
- 新增单人磨皮、瘦脸。默认不启用，首次启用的标准值为磨皮 42、瘦脸 21，均可单独调至 0–100。支持暂停、复位、撤销和重做。在本地处理人脸，使用前检查 doctor 的 beauty.available。
- 临时使用选 start。固定安装并接入当前客户端时，将 start 换成 configure --client auto。已有服务会受保护，确认切换后才追加 --replace。重新加载客户端后用 cutbrio_doctor 确认。
- Windows 可离线剪辑，支持小窗和可选完整媒体扩展，程序未签名。Linux 使用 CPU，首次准备需 Python 3.8+，从 Alpine 官方源下载并校验约 73 MB 依赖。可提前准备离线缓存，详见 Linux/THIRD_PARTY.md。Linux 美颜还需要系统 glibc 2.28+、libstdc++、EGL 和 GLESv2。

**Windows PowerShell**
~~~powershell
.\Windows\CutBrio.exe start
~~~

**Linux**
~~~sh
sh ./Linux/cutbrio.sh start
~~~

Extract the full archive and read START_HERE.md. Use start for a temporary session or configure --client auto to install and connect a supported client. The new single-face smoothing and slimming controls run locally. Windows works offline. Linux initially needs Python 3.8+ and ~73 MB from Alpine, or a prepared cache. Face effects on Linux also require glibc 2.28+, libstdc++, EGL and GLESv2.

CutBrio 0.8.3 编辑器免费使用、闭源。许可和第三方声明见包内 TERMS.txt、Windows/THIRD_PARTY.md 和 Linux/THIRD_PARTY.md。GitHub 自动生成的 Source code 仅含发布说明与校验值。此前开源版本的许可不变。
