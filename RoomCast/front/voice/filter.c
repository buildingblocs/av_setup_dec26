#include <obs-module.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include "effects.h"

OBS_DECLARE_MODULE()

/* A per-user runtime file shared with the local controller. Only the filter
 * owns the lifetime lock. One aligned word updates both preset and depth. */
struct control {
    _Atomic uint32_t magic, request, applied, audio_ms;
    /* The first 16 bytes stay compatible with six-preset controllers. */
    _Atomic uint32_t effect_count;
};
_Static_assert(sizeof(struct control)==20 && ATOMIC_INT_LOCK_FREE==2,"32-bit control words required");
struct filter {
    struct voice *voice;
    unsigned channels;
    int fd;
    struct control *control;
};

static const char *label(void *unused)
{
    (void)unused;
    return "RoomCast voice modulator";
}

static void connect_control(struct filter *f)
{
    const char *run=getenv("XDG_RUNTIME_DIR");
    if (!run) return;
    char path[1024];
    if (snprintf(path,sizeof(path),"%s/app/com.obsproject.Studio/roomcast-voice",run)>=(int)sizeof(path)) return;
    int fd=open(path,O_RDWR|O_CREAT|O_CLOEXEC|O_NOFOLLOW,0600);
    if (fd<0) return;
    if (flock(fd,LOCK_EX|LOCK_NB) || ftruncate(fd,sizeof(struct control))) {
        close(fd);
        return;
    }
    struct control *c=mmap(NULL,sizeof(*c),PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
    if (c==MAP_FAILED) { close(fd); return; }
    c->request=c->applied=65; /* Normal, 65% ready for the next selection */
    c->audio_ms=0;
    c->effect_count=EFFECT_COUNT;
    c->magic=0x52435631;
    f->control=c;
    f->fd=fd;
}

static void *create_filter(obs_data_t *settings,obs_source_t *source)
{
    (void)settings; (void)source;
    struct filter *f=calloc(1,sizeof(*f));
    if (!f) return NULL;
    audio_t *audio=obs_get_audio();
    if (audio) {
        f->channels=(unsigned)audio_output_get_channels(audio);
        f->voice=voice_create(audio_output_get_sample_rate(audio),f->channels);
    }
    if (f->voice) connect_control(f);
    if (!f->control) blog(LOG_WARNING,"[RoomCast] Voice controller unavailable. Using natural voice.");
    return f;
}

static void destroy_filter(void *data)
{
    struct filter *f=data;
    if (f->control) {
        f->control->magic=0;
        munmap(f->control,sizeof(*f->control));
        close(f->fd);
    }
    voice_free(f->voice);
    free(f);
}

static struct obs_audio_data *process(void *data,struct obs_audio_data *audio)
{
    struct filter *f=data;
    struct control *c=f->control;
    if (!c || !audio || !audio->frames) return audio;
    float *planes[2]={0};
    for (unsigned i=0;i<f->channels;i++) {
        if (!audio->data[i]) return audio;
        planes[i]=(float *)audio->data[i];
    }
    uint32_t command=atomic_load_explicit(&c->request,memory_order_acquire);
    voice_process(f->voice,planes,audio->frames,command>>8,command&255);
    atomic_store_explicit(&c->applied,command,memory_order_release);
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC,&t)==0)
        atomic_store_explicit(&c->audio_ms,(uint32_t)(t.tv_sec*1000ULL+t.tv_nsec/1000000),memory_order_relaxed);
    return audio;
}

static struct obs_source_info info={
    .id="roomcast_voice", .type=OBS_SOURCE_TYPE_FILTER,
    .output_flags=OBS_SOURCE_AUDIO, .get_name=label,
    .create=create_filter, .destroy=destroy_filter, .filter_audio=process
};
bool obs_module_load(void) { obs_register_source(&info); return true; }
