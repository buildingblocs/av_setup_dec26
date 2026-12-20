/* OBS async filter. Only examine a sparse grid of luma samples, never modify
 * or retain a frame. Notify the local overlay of the last usable picture. */
#include <obs-module.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
#include <sys/stat.h>
#include <fcntl.h>
OBS_DECLARE_MODULE()
struct detector { int fd; uint64_t next; };
static const char *label(void *unused) { (void)unused; return "RoomCast picture detector"; }
static void *make_detector(obs_data_t *settings, obs_source_t *src)
{
    (void)settings;(void)src;
    const char *runtime=getenv("XDG_RUNTIME_DIR");
    if (!runtime) return NULL;
    char path[1024];
    if (snprintf(path,sizeof(path),"%s/app/com.obsproject.Studio/roomcast-picture",runtime)>=(int)sizeof(path))return NULL;
    int fd=open(path,O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC|O_NOFOLLOW,0600);
    if(fd<0){blog(LOG_WARNING,"[RoomCast] Could not open picture marker");return NULL;}
    struct detector *d=calloc(1,sizeof(*d));
    if(!d){close(fd);return NULL;}
    d->fd=fd;
    blog(LOG_INFO,"[RoomCast] Picture detector ready");
    return d;
}
static void release_detector(void *data)
{
    struct detector *d=data;
    if(d){close(d->fd);free(d);}
}
static bool picture(const struct obs_source_frame *f)
{
    if(!f || !f->data[0] || !f->width || !f->height)return false;
    unsigned stride=1, offset=0;
    switch(f->format){
    case VIDEO_FORMAT_YUY2:case VIDEO_FORMAT_YVYU:stride=2;break;
    case VIDEO_FORMAT_UYVY:stride=2;offset=1;break;
    case VIDEO_FORMAT_I420:case VIDEO_FORMAT_NV12:case VIDEO_FORMAT_I422:
    case VIDEO_FORMAT_I444:case VIDEO_FORMAT_Y800:break;
    default:return true;
    }
    if((uint64_t)f->linesize[0]<(uint64_t)stride*f->width)return true;
    unsigned bright=0;
    const unsigned threshold=f->full_range?9:23;
    for(unsigned j=0;j<54;j++){
        unsigned y=((2*j+1)*f->height)/108;
        const uint8_t *row=f->data[0]+(size_t)y*f->linesize[0];
        for(unsigned i=0;i<96;i++){
            unsigned x=((2*i+1)*f->width)/192;
            if(row[x*stride+offset]>threshold && ++bright>=5)return true;
        }
    }
    return false;
}
static struct obs_source_frame *inspect(void *data,struct obs_source_frame *f)
{
    struct detector *d=data;
    if(!d || !f)return f;
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t))return f;
    uint64_t n=(uint64_t)t.tv_sec*1000000000ULL+t.tv_nsec;
    if(n>=d->next){
        d->next=n+75000000ULL;
        if(picture(f))futimens(d->fd,NULL);
    }
    return f;
}
static struct obs_source_info info={
    .id="roomcast_detector",.type=OBS_SOURCE_TYPE_FILTER,
    .output_flags=OBS_SOURCE_ASYNC_VIDEO,.get_name=label,
    .create=make_detector,.destroy=release_detector,.filter_video=inspect
};
bool obs_module_load(void){obs_register_source(&info);return true;}
