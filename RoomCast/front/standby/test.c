#include "detector.c"
#include <assert.h>
#include <string.h>
static void *make_test(obs_data_t *s,obs_source_t *o){(void)s;return o;}
static void release_test(void *p){(void)p;}
static struct obs_source_info fake={.id="sample",.type=OBS_SOURCE_TYPE_INPUT,.output_flags=OBS_SOURCE_ASYNC_VIDEO,.get_name=label,.create=make_test,.destroy=release_test};
static long long last_seen(void){
    char p[1024];struct stat s;
    snprintf(p,sizeof(p),"%s/app/com.obsproject.Studio/roomcast-picture",getenv("XDG_RUNTIME_DIR"));
    assert(stat(p,&s)==0);return (long long)s.st_mtim.tv_sec*1000000000+s.st_mtim.tv_nsec;
}
int main(){
    assert(obs_startup("en-US",NULL,NULL));
    struct obs_video_info v={.graphics_module="libobs-opengl",.fps_num=30,.fps_den=1,.base_width=320,.base_height=180,.output_width=320,.output_height=180,.output_format=VIDEO_FORMAT_NV12,.colorspace=VIDEO_CS_709,.range=VIDEO_RANGE_PARTIAL,.scale_type=OBS_SCALE_BILINEAR};
    assert(obs_reset_video(&v)==OBS_VIDEO_SUCCESS);
    assert(obs_module_load());
    obs_register_source(&fake);
    obs_source_t *s=obs_source_create("sample","Test capture",NULL,NULL);
    obs_source_t *f=obs_source_create("roomcast_detector","Test detector",NULL,NULL);
    assert(s && f);
    obs_source_filter_add(s,f);
    obs_set_output_source(0,s);
    struct obs_source_frame *frame=obs_source_frame_create(VIDEO_FORMAT_YUY2,1920,1080);
    memset(frame->data[0],128,frame->linesize[0]*1080);
    for(int y=0;y<1080;y++)for(int x=0;x<1920;x++)frame->data[0][frame->linesize[0]*y+x*2]=16;
    long long t=last_seen();
    assert(!picture(frame));
    for(int i=0;i<10;i++){frame->timestamp+=33333333;obs_source_output_video(s,frame);usleep(34000);}
    printf("black frame test %lld -> %lld\n",t,last_seen());assert(t==last_seen());
    memset(frame->data[0]+frame->linesize[0]*300,100,frame->linesize[0]*20);
    assert(picture(frame));
    for(int i=0;i<10;i++){frame->timestamp+=33333333;obs_source_output_video(s,frame);usleep(34000);}
    printf("return test %lld -> %lld\n",t,last_seen());assert(last_seen()>t);
    obs_set_output_source(0,NULL);
    obs_source_frame_destroy(frame);
    obs_source_filter_remove(s,f);obs_source_release(f);obs_source_release(s);obs_shutdown();
    puts("black, resumption and pass-through test OK");
}
