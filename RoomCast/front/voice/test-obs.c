/* Isolated libobs integration with a fake mic. No device or network sources. */
#include <obs-module.h>
#include <util/platform.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
#include <string.h>
#include <unistd.h>

static const char *label(void *ctx) { (void)ctx; return "Generated tone"; }
static void *make(obs_data_t *settings, obs_source_t *source) { (void)settings; return source; }
static void finish(void *ctx) { (void)ctx; }
static struct obs_source_info generator={
    .id="test_mic",.type=OBS_SOURCE_TYPE_INPUT,.output_flags=OBS_SOURCE_AUDIO,
    .get_name=label,.create=make,.destroy=finish
};

static unsigned long nsamples;
static double error;
static float expected[480],gained;
static void capture(void *data,obs_source_t *s,const struct audio_data *out,bool muted)
{
    (void)data;(void)s;
    assert(!muted && out->frames==480);
    for (size_t i=0;i<out->frames;i++){
        float x=((float*)out->data[0])[i];
        assert(isfinite(x) && x==((float*)out->data[1])[i]);
        error+=fabsf(x-expected[i]);
        if (fabsf(x)>gained) gained=fabsf(x);
        nsamples++;
    }
}
static void load(const char *name,const char *dir){
    obs_module_t *m=NULL;
    assert(obs_open_module(&m,name,dir)==MODULE_SUCCESS);
    assert(obs_init_module(m));
}
int main(int argc,char **argv)
{
    assert(argc==3);
    assert(obs_startup("en-US",NULL,NULL));
    struct obs_audio_info a={.samples_per_sec=48000,.speakers=SPEAKERS_STEREO};
    assert(obs_reset_audio(&a));
    struct obs_video_info v={.graphics_module="libobs-opengl",.fps_num=30,.fps_den=1,.base_width=320,.base_height=180,.output_width=320,.output_height=180,.output_format=VIDEO_FORMAT_NV12,.colorspace=VIDEO_CS_709,.range=VIDEO_RANGE_PARTIAL,.scale_type=OBS_SCALE_BILINEAR};
    assert(obs_reset_video(&v)==OBS_VIDEO_SUCCESS);
    obs_register_source(&generator);
    load("/app/lib/obs-modules/core/obs-filters.so","/app/share/obs/obs-modules/core/obs-filters");
    load(argv[1],".");
    obs_data_t *config=obs_data_create_from_json_file(argv[2]);
    assert(config && !strcmp(obs_data_get_string(config,"id"),"test_mic"));
    assert(getenv("ROOMCAST_TEST_DIR"));
    assert(setenv("XDG_RUNTIME_DIR", getenv("ROOMCAST_TEST_DIR"), 1)==0);
    obs_source_t *mic=obs_load_source(config);
    assert(mic);
    obs_data_release(config);
    const char *names[]={"Even speech levels","RoomCast voice modulator","Mic peak limiter"};
    for (int i=0;i<3;i++) {
        obs_source_t *filter=obs_source_get_filter_by_name(mic,names[i]);
        assert(filter && obs_source_enabled(filter));
        printf("Filter %d = %s\n",obs_source_filter_get_index(mic,filter),names[i]);
        obs_source_release(filter);
    }
    obs_source_add_audio_capture_callback(mic,capture,NULL);
    obs_set_output_source(0,mic);
    struct obs_source_audio packet={
        .frames=480,.speakers=SPEAKERS_STEREO,.format=AUDIO_FORMAT_FLOAT_PLANAR,
        .samples_per_sec=48000,.timestamp=os_gettime_ns()
    };
    packet.data[0]=packet.data[1]=(const uint8_t*)expected;
    for (int i=0;i<480;i++) expected[i]=.03f*sinf((float)(i*2*M_PI*200/48000));
    puts("TEST_READY");fflush(stdout);
    char line[32];
    while(fgets(line,sizeof(line),stdin)){
        if (!strncmp(line,"quit",4))break;
        for(int block=0;block<36;block++){
            if(block==12){nsamples=0;error=0;gained=0;}
            obs_source_output_audio(mic,&packet);
            packet.timestamp+=10000000;
        }
        printf("RESULT %lu %.8f %.8f\n",nsamples,error/(nsamples?nsamples:1),gained);
        fflush(stdout);
    }
    obs_source_remove_audio_capture_callback(mic,capture,NULL);
    obs_set_output_source(0,NULL);
    obs_source_release(mic);
    obs_shutdown();
    puts("TEST_DONE");
    return 0;
}
