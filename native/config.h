/* Windows x64 host settings for the FFmpeg 9.1 scheduler only.
 * FFmpeg's prebuilt codec/filter libraries carry their own configuration. */
#pragma once
#define CONFIG_AVDEVICE 1
#define CONFIG_AVFILTER 1
#define CONFIG_SWSCALE 1
#define CONFIG_SWRESAMPLE 1
#define CONFIG_THIS_YEAR 2026
#define CONFIG_GPL 1
#define CONFIG_GPLV3 1
#define CONFIG_SMALL 0
#define CONFIG_NONFREE 0
#define CONFIG_RESOURCE_COMPRESSION 0
#define CONFIG_MEDIACODEC 0
#define HAVE_W32THREADS 1
#define HAVE_THREADS 1
#define HAVE_DOS_PATHS 1
#define HAVE_IO_H 1
#define HAVE_UNISTD_H 1
#define HAVE_FAST_UNALIGNED 1
#define HAVE_BIGENDIAN 0
#define HAVE_INLINE_ASM 1
#define HAVE_COMMANDLINETOARGVW 0
#define HAVE_PTHREADS 0
#define HAVE_ISATTY 1
#define HAVE_PRAGMA_DEPRECATED 1
#define HAVE_FAST_64BIT 1
#define ARCH_X86 1
#define ARCH_X86_64 1
#define ARCH_X86_32 0
#define ARCH_AARCH64 0
#define CC_IDENT "CutBrio Windows x64"
#define FFMPEG_CONFIGURATION "CutBrio 0.5 in-process"
#define FFMPEG_DATADIR "."
#define EXTERN_PREFIX ""
#define EXTERN_ASM
#define av_restrict restrict
#define SWS_MAX_FILTER_SIZE 256
#define CONFIG_AVUTIL 1
#define CONFIG_AVFORMAT 1
#define CONFIG_AVCODEC 1
#define AVCONV_DATADIR "."
