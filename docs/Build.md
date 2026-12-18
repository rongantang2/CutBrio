# Build CutBrio 0.7.1 from source

Use Windows x64, CPython 3.12 x64, .NET Framework 4.x with the 64-bit C# compiler and Windows tar.exe. Build in a short writable path. See [the dependency table](开发.md#重建媒体内核) for the four upstream URLs, filenames and SHA-256 hashes. Verify **all four** before extraction. Put the archives in `build/native050`. The setup ZIP also includes `sources/ffsrc.tar.xz` for the compiled scheduler.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m zipfile -e build/native050/compiler.zip build/native050/compiler
.\.venv\Scripts\python.exe -I -B -X utf8 scripts/build_engine.py --unpack
.\.venv\Scripts\python.exe -I -B -X utf8 app.py doctor
.\.venv\Scripts\python.exe -I -B -X utf8 scripts/build.py --no-zip
```

The engine build generates the FFmpeg scheduler changes from source and compiles the local C modules. The package build compiles the launchers and runs integration tests with synthetic fixtures. Its complete runtime is for local use. For GitHub distribution run `scripts/public_release.py` from a clean Git checkout after building the engine, using a fresh output directory outside the checkout. It creates a setup ZIP without the seven upstream DLLs, a source ZIP and SHA-256 sums. The public setup ZIP includes a per-file inventory used by the offline package builder. Build the offline copy only for your own devices. [Offline instructions](Install.md).

```powershell
.\.venv\Scripts\python.exe -I -B -X utf8 scripts/public_release.py ..\Release
```

To include the 12 factory sounds, pass their directory as a second argument. Only the file names and SHA-256 values in [the manifest](../scripts/factory.json) are accepted. The script strips the original 50-byte ID3 header, verifies each audio payload and tests all 12 previews. Omit that argument to build without recordings.

Keep the FFmpeg source archive, patches, build scripts and notices together. Recheck third-party licensing and signatures when updating dependencies. [More details in Chinese](开发.md).
