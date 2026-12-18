#!/usr/bin/env bash
# Rebuild in an empty directory on Ubuntu 24.04. See offline-windows.yml.
set -euo pipefail
root=$PWD
src="$root/product/sources"
prefix="$root/work/install"
dest="$root/product/runtime/engine"
mkdir -p "$src" "$dest" "$prefix/lib/pkgconfig" "$prefix/include" work
cp scripts/offline-build.sh "$src/"
cp .github/workflows/offline-windows.yml "$src/"
dpkg-query -W gcc-mingw-w64-x86-64-posix g++-mingw-w64-x86-64-posix mingw-w64-x86-64-dev nasm autoconf meson glslc cmake > "$src/compiler-versions.txt"
cp -L /usr/share/doc/mingw-w64-x86-64-dev/copyright "$src/mingw-copyright"
cp -L /usr/share/doc/gcc-mingw-w64-x86-64-posix/copyright "$src/gcc-copyright"
cd "$src"
if ! test -f SHA256SUMS; then
  for package in lame x264 zimg rubberband fribidi harfbuzz freetype libass zlib x265 opus libwebp libvpx dav1d lcms2; do
    apt-get source --download-only --only-source "$package"
    main=$(find . -maxdepth 1 -name "${package}_*.orig.tar.*" ! -name "*.asc" | head -1)
    if [[ $package =~ ^(freetype|harfbuzz|zlib)$ ]]; then
      dpkg-source --no-check -x "${package}"_*.dsc "$root/work/$package-patched"
      tar --exclude='.pc' -czf "$package.tar" -C "$root/work" "$package-patched"
    else
      mv "$main" "$package.tar"
    fi
  done
  curl -fsSL --retry 4 https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz -o ffmpeg.tar
  mkdir -p "$root/work/archive-metadata"
  mv ./*_* "$root/work/archive-metadata/"
  grab() { curl -fsSL --retry 4 "https://codeload.github.com/$2/tar.gz/refs/tags/$3" -o "$1.tar"; }
  grab spirv KhronosGroup/SPIRV-Headers vulkan-sdk-1.4.321.0
  grab vulkan KhronosGroup/Vulkan-Headers v1.4.321
  grab glslang KhronosGroup/glslang 15.3.0
  grab placebo haasn/libplacebo v7.360.0
  grab nvcodec FFmpeg/nv-codec-headers n12.2.72.0
  grab fast_float fastfloat/fast_float v8.0.2
  sha256sum *.tar > SHA256SUMS
fi
echo '1a4d394ae63d190a526cd052eb4415c156b5c5e2df37efab41a7de0b8fde2433  ffmpeg.tar' | sha256sum -c
sha256sum -c SHA256SUMS
for file in *.tar; do
  dir="$root/work/${file%.tar}"
  mkdir -p "$dir"
  tar -xf "$file" -C "$dir" --strip-components=1
done
cd "$root/work"
triplet=x86_64-w64-mingw32
export CC=$triplet-gcc-posix CXX=$triplet-g++-posix AR=$triplet-ar RANLIB=$triplet-ranlib
export PKG_CONFIG_LIBDIR="$prefix/lib/pkgconfig" PKG_CONFIG_PATH=
export CPPFLAGS="-I$prefix/include" LDFLAGS="-L$prefix/lib -static-libgcc -static-libstdc++"
export CFLAGS="-O2 -DNDEBUG" CXXFLAGS="-O2 -DNDEBUG"
jobs=$(nproc)
export MAKEFLAGS="-j$jobs"
common=(--prefix="$prefix" --host="$triplet" --enable-static --disable-shared)
cat > cross.ini <<EOF
[binaries]
c = '$CC'
cpp = '$CXX'
ar = '$AR'
strip = '$triplet-strip'
windres = '$triplet-windres'
pkg-config = 'pkg-config'
[host_machine]
system = 'windows'
cpu_family = 'x86_64'
cpu = 'x86_64'
endian = 'little'
EOF
meson_build() {
  meson setup out --prefix="$prefix" --libdir=lib --cross-file=../cross.ini --buildtype=release -Doptimization=2 -Ddefault_library=static -Dauto_features=disabled "$@"
  ninja -C out -j "$jobs" install
}
echo "::group::Building dependencies"
cm_cross() {
  cmake -S "$1" -B "$2" -G Ninja -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER="$CC" -DCMAKE_CXX_COMPILER="$CXX" -DCMAKE_RC_COMPILER="$triplet-windres" -DCMAKE_INSTALL_PREFIX="$prefix" -DBUILD_SHARED_LIBS=OFF "${@:3}"
  cmake --build "$2" -j "$jobs"
  cmake --install "$2"
}
make -C nvcodec install PREFIX="$prefix"
cp -r spirv/include/* vulkan/include/* "$prefix/include/"
printf 'Name: vulkan\nDescription: headers\nVersion: 1.4.321\nCflags: -I%s/include\n' "$prefix" > "$PKG_CONFIG_LIBDIR/vulkan.pc"
cm_cross glslang glslang/out -DENABLE_GLSLANG_BINARIES=OFF -DENABLE_OPT=OFF -DENABLE_HLSL=OFF -DBUILD_TESTING=OFF -DGLSLANG_TESTS=OFF -DENABLE_PCH=OFF
cp -r fast_float/include placebo/3rdparty/fast_float/
sed -i "/^if host_machine.system() == 'windows' and mingw32/,/^endif/d" placebo/src/meson.build
sed -i "s/cxx.find_library('glslang',/cxx.find_library('glslang', dirs: vulkan_lib_dirs,/;s/cxx.find_library('glslang-default-resource-limits',/cxx.find_library('glslang-default-resource-limits', dirs: get_option('vulkan-sdk') \/ 'lib',/" placebo/src/glsl/meson.build
(cd placebo && meson_build -Dvulkan-sdk="$prefix" -Dprefer_static=true -Dglslang=enabled -Dvulkan=enabled -Ddovi=enabled -Ddemos=false -Dvulkan-registry="$root/work/vulkan/registry/vk.xml" -Dc_args="-I$prefix/include" -Dcpp_args="-I$prefix/include" -Dcpp_link_args="-L$prefix/lib" -Dc_link_args="-L$prefix/lib")
sed -i '/^Libs:/cLibs: -L'"$prefix"'/lib -lplacebo -lglslang-default-resource-limits -lSPIRV -lglslang -lshlwapi -lstdc++ -lwinpthread' "$prefix/lib/pkgconfig/libplacebo.pc"
sed -i '/^Libs.private:/d' "$prefix/lib/pkgconfig/libplacebo.pc"
(cd dav1d && meson_build -Denable_tools=false -Denable_tests=false -Denable_examples=false)
(cd libvpx && CROSS="$triplet-" ./configure --target=x86_64-win64-gcc --prefix="$prefix" --disable-examples --disable-tools --disable-docs --disable-unit-tests --enable-vp9-highbitdepth --as=nasm && make -s && make -s install)
(cd lcms2 && ./configure "${common[@]}" --without-jpeg --without-tiff && make -s && make -s install)
(cd opus && ./configure "${common[@]}" --disable-doc --disable-extra-programs && make -s && make -s install)
(cd libwebp && ./configure "${common[@]}" --disable-gl --disable-sdl --disable-png --disable-jpeg --disable-tiff --disable-gif && make -s && make -s install)
cm_cross x265/source x265/out -DENABLE_SHARED=OFF -DENABLE_CLI=OFF -DENABLE_ASSEMBLY=ON -DENABLE_LIBNUMA=OFF -DENABLE_HDR10_PLUS=OFF
sed -i '/^Libs.private:/cLibs.private: -lstdc++ -lwinpthread' "$prefix/lib/pkgconfig/x265.pc"
echo "::endgroup::"
echo "::group::Base dependencies"
(cd lame && ./configure "${common[@]}" --disable-frontend --disable-decoder --disable-mp3x --disable-mp3rtp --disable-nasm && make -s && make -s install)
(cd rubberband
  "$CXX" -O3 -I. -std=c++17 -DNDEBUG -c single/RubberBandSingle.cpp -o single.o
  "$AR" rcs "$prefix/lib/librubberband.a" single.o
  cp -r rubberband "$prefix/include/"
  printf 'Name: rubberband\nDescription: Rubber Band\nVersion: 3.3.0\nLibs: -L%s/lib -lrubberband\nCflags: -I%s/include\n' "$prefix" "$prefix" > "$PKG_CONFIG_LIBDIR/rubberband.pc"
)
(cd zimg && { test -f configure || autoreconf -fi; } && ./configure "${common[@]}" && make -s && make -s install)
(cd x264 && ./configure --host="$triplet" --cross-prefix="$triplet-" --enable-static --disable-cli --disable-opencl --prefix="$prefix" && make -s && make -s install)
(cd zlib && CHOST="$triplet" ./configure --static --prefix="$prefix" && make -s install)
(cd fribidi && meson_build -Ddocs=false -Dtests=false -Dbin=false)
(cd freetype && ./configure "${common[@]}" --without-bzip2 --without-png --without-harfbuzz --without-brotli && make -s && make -s install)
(cd harfbuzz && meson_build -Dfreetype=enabled -Dtests=disabled -Dutilities=disabled)
test -s "$prefix/include/harfbuzz/hb-ft.h"
(cd libass && { test -f configure || autoreconf -fi; } && ./configure "${common[@]}" --disable-fontconfig --enable-directwrite && make -s && make -s install)
echo "::endgroup::"
cd ffmpeg
./configure --enable-cross-compile --arch=x86_64 --target-os=mingw32 --cross-prefix="$triplet-" \
  --cc="$CC" --cxx="$CXX" --pkg-config=pkg-config --pkg-config-flags=--static \
  --extra-cflags="-I$prefix/include" --extra-ldflags="-L$prefix/lib -static -static-libgcc -static-libstdc++" \
  --extra-libs="-lstdc++ -lwinpthread" --disable-autodetect --enable-libfribidi --enable-libharfbuzz --enable-libfreetype --enable-libvpx --enable-libdav1d --enable-lcms2 --enable-network --enable-schannel --enable-libx265 --enable-libopus --enable-libwebp --enable-vulkan --enable-libplacebo --enable-ffnvcodec --enable-nvenc --enable-nvdec --enable-cuvid --enable-d3d11va --enable-dxva2 --enable-mediafoundation --disable-doc --disable-programs \
  --disable-static --enable-shared --disable-debug --enable-gpl --enable-version3 --enable-zlib \
  --enable-libmp3lame --enable-libass --enable-librubberband --enable-libx264 --enable-libzimg --disable-pthreads --enable-w32threads
make -s libavfilter/vf_drawtext.o
make -s
cp lib*/*-[0-9]*.dll "$dest/"
cp ffbuild/config.sh config.h config_components.h COPYING* LICENSE.md "$src/"
for file in "$dest"/*.dll; do
  echo "$(basename "$file")"
  "$triplet-objdump" -p "$file" | grep 'DLL Name'
done | tee "$src/imports.txt"
for p in spirv nvcodec vulkan glslang placebo fast_float lame x264 zimg rubberband fribidi harfbuzz freetype libass zlib x265 opus libwebp libvpx dav1d lcms2; do
  mkdir -p "$src/licenses/$p"
  find "../$p" -maxdepth 1 -type f \( -iname 'COPYING*' -o -iname 'LICENSE*' -o -iname 'NOTICE*' \) -exec cp {} "$src/licenses/$p" \;
done
cp ../freetype/docs/{FTL.TXT,GPLv2.TXT} "$src/licenses/freetype/"
cp ../zlib/zlib.h "$src/licenses/zlib/"

