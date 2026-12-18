/* CutBrio's in-process media inspector. No decoder subprocess, JSON file or shell.
 * Strings passed to the visitor are borrowed only for the duration of the call. */
#include <stdint.h>
#include <stdio.h>
#include <math.h>
#include <windows.h>
#include <libavformat/avformat.h>
#include <libavcodec/avcodec.h>
#include <libavdevice/avdevice.h>
#include <libavfilter/avfilter.h>
#include <libavutil/display.h>
#include <libavutil/dovi_meta.h>
#include <libavutil/pixdesc.h>

#define API __declspec(dllexport)
typedef void (*Visitor)(int stream, int side, const char *name, const char *value);
#define FIELD(k,v) do { const char *val_ = (v); if (val_) emit(i, side, k, val_); } while (0)
#define NUM(k,v) do { snprintf(tmp,sizeof(tmp),"%lld",(long long)(v)); FIELD(k,tmp); } while (0)

API const char *ac_version(void) { return av_version_info(); }
API int ac_filter(const char *name) { return avfilter_get_by_name(name) != NULL; }

API int ac_inspect(const char *path, Visitor emit, char *error, int capacity) {
    AVFormatContext *ctx = NULL;
    AVDictionary *options = NULL;
    char tmp[96];
    int i = -1, side = -1;
    av_dict_set(&options, "protocol_whitelist", "file", 0);
    int ret = avformat_open_input(&ctx, path, NULL, &options);
    av_dict_free(&options);
    if (ret < 0) goto done;
    ret = avformat_find_stream_info(ctx, NULL);
    if (ret < 0) goto done;
    if (ctx->duration != AV_NOPTS_VALUE) NUM("duration_us",ctx->duration);
    AVDictionaryEntry *comment = av_dict_get(ctx->metadata,"comment",NULL,0);
    if (comment) FIELD("comment",comment->value);
    for (i=0; i<ctx->nb_streams; ++i) {
        const AVStream *s = ctx->streams[i];
        const AVCodecParameters *p = s->codecpar;
        side = -1;
        NUM("index",s->index);
        FIELD("codec_type",av_get_media_type_string(p->codec_type));
        FIELD("codec_name",avcodec_get_name(p->codec_id));
        if (s->duration != AV_NOPTS_VALUE)
            NUM("duration_us",av_rescale_q(s->duration,s->time_base,AV_TIME_BASE_Q));
        if (s->nb_frames) NUM("nb_frames",s->nb_frames);
        if (p->codec_type == AVMEDIA_TYPE_AUDIO) {
            NUM("sample_rate",p->sample_rate);
            NUM("channels",p->ch_layout.nb_channels);
        }
        if (p->codec_type != AVMEDIA_TYPE_VIDEO) continue;
        NUM("attached_pic",!!(s->disposition & AV_DISPOSITION_ATTACHED_PIC));
        NUM("width",p->width);
        NUM("height",p->height);
        snprintf(tmp,sizeof(tmp),"%d/%d",s->avg_frame_rate.num,s->avg_frame_rate.den);
        FIELD("avg_frame_rate",tmp);
        FIELD("pix_fmt",av_get_pix_fmt_name(p->format));
        if (p->bits_per_raw_sample) NUM("bits_per_raw_sample",p->bits_per_raw_sample);
        if (p->color_space != AVCOL_SPC_UNSPECIFIED) FIELD("color_space",av_color_space_name(p->color_space));
        if (p->color_range != AVCOL_RANGE_UNSPECIFIED) FIELD("color_range",av_color_range_name(p->color_range));
        if (p->color_primaries != AVCOL_PRI_UNSPECIFIED)
            FIELD("color_primaries",av_color_primaries_name(p->color_primaries));
        if (p->color_trc != AVCOL_TRC_UNSPECIFIED)
            FIELD("color_transfer",av_color_transfer_name(p->color_trc));
        for (side=0; side<p->nb_coded_side_data; ++side) {
            const AVPacketSideData *d = &p->coded_side_data[side];
            FIELD("side_data_type",av_packet_side_data_name(d->type));
            if (d->type == AV_PKT_DATA_DISPLAYMATRIX && d->size >= 9*sizeof(int32_t)) {
                double angle = av_display_rotation_get((const int32_t*)d->data);
                if (isfinite(angle)) NUM("rotation",lround(angle));
            }
            if (d->type == AV_PKT_DATA_DOVI_CONF && d->size >= sizeof(AVDOVIDecoderConfigurationRecord)) {
                const AVDOVIDecoderConfigurationRecord *dv = (const void*)d->data;
                NUM("dv_version_major",dv->dv_version_major);
                NUM("dv_version_minor",dv->dv_version_minor);
                NUM("dv_profile",dv->dv_profile);
                NUM("dv_level",dv->dv_level);
                NUM("rpu_present_flag",dv->rpu_present_flag);
                NUM("el_present_flag",dv->el_present_flag);
                NUM("bl_present_flag",dv->bl_present_flag);
                NUM("dv_bl_signal_compatibility_id",dv->dv_bl_signal_compatibility_id);
            }
        }
    }
done:
    if (ret < 0) av_strerror(ret,error,capacity);
    avformat_close_input(&ctx);
    return ret;
}

/* libavutil owns one process-wide callback. Keep it in the resident core,
 * never in a transient rendering context. Do not write to MCP stdout. */
static SRWLOCK gate = SRWLOCK_INIT;
static char buffer[32768];
static int used;
static void collect(void *ctx, int level, const char *fmt, va_list args) {
    if (level > av_log_get_level()) return;
    char line[4096];
    int n = vsnprintf(line,sizeof(line),fmt,args);
    if (n <= 0) return;
    if (n >= sizeof(line)) n = sizeof(line)-1;
    AcquireSRWLockExclusive(&gate);
    if (used+n >= sizeof(buffer)) {
        memmove(buffer,buffer+used/2,used-used/2);
        used -= used/2;
    }
    memcpy(buffer+used,line,n);
    used += n;
    ReleaseSRWLockExclusive(&gate);
}

API void ac_init(void) {
    avdevice_register_all();
    av_log_set_level(AV_LOG_ERROR);
    av_log_set_callback(collect);
}
API int ac_log(char *out, int size) {
    AcquireSRWLockExclusive(&gate);
    int n = used < size ? used : size;
    if (out && n) memcpy(out,buffer+used-n,n);
    used = 0;
    ReleaseSRWLockExclusive(&gate);
    return n;
}

API void ac_enumerate(int encoders, Visitor emit) {
    void *it = NULL;
    if (encoders) {
        const AVCodec *codec;
        while ((codec=av_codec_iterate(&it)))
            if (av_codec_is_encoder(codec))
                emit(0,0,codec->name,codec->long_name ? codec->long_name : "");
    } else {
        const AVFilter *filter;
        while ((filter=av_filter_iterate(&it)))
            emit(0,0,filter->name,filter->description ? filter->description : "");
    }
}
