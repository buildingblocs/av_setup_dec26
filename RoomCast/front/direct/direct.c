// RoomCast: no network I/O, only explicitly linked JACK ports. Start quiet.
// Use the JACK ABI provided by the same PipeWire library as the SonoBus sender.
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdatomic.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include <unistd.h>
#include <signal.h>
#include "effects.h"
typedef struct _jack_client jack_client_t;
typedef struct _jack_port jack_port_t;
extern jack_client_t *jack_client_open(const char*,unsigned,unsigned*,...);
extern unsigned jack_get_sample_rate(jack_client_t *);
extern unsigned jack_get_buffer_size(jack_client_t *);
extern jack_port_t *jack_port_register(jack_client_t*,const char*,const char*,unsigned long,unsigned long);
extern void *jack_port_get_buffer(jack_port_t *,uint32_t);
extern int jack_set_process_callback(jack_client_t *,int(*)(uint32_t,void*),void*);
extern int jack_activate(jack_client_t *);
extern int jack_client_close(jack_client_t *);
extern void jack_on_shutdown(jack_client_t*,void(*)(void*),void*);
static jack_port_t *in,*a,*b;
static struct voice *v;
static _Atomic unsigned ctrl,stamp;
static _Atomic float gain;
static float env,lim=1.0f,fade,atk,rel,dec;
static unsigned now_ms(void) {
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC,&ts);
    return (unsigned)(ts.tv_sec*1000ULL+ts.tv_nsec/1000000);
}
static void run_audio(float *x,float *l,float *r,unsigned n) {
    float trim=atomic_load(&gain);
    unsigned c=atomic_load(&ctrl);
    if (now_ms()-atomic_load(&stamp)>650) trim=0;
    // 2.5:1 peak compressor at -18 dB, 6 ms attack, 160 ms release. No makeup.
    for(unsigned i=0;i<n;i++) {
        float sample=isfinite(x[i])?x[i]*trim:0.f;
        float p=fabsf(sample);
        env+=(p-env)*(p>env?atk:rel);
        l[i]=sample*(env>.12589254f ? powf(.12589254f/env,.6f):1.f);
    }
    float *channels[1]={l};
    voice_process(v,channels,n,c>>8,c&255);
    for(unsigned i=0;i<n;i++) {
        float p=fabsf(l[i]);
        float need=(p>.7079458f?.7079458f/p:1.f);
        if (need<lim) lim=need; else lim+=dec*(need-lim);
        if (trim>0) fade=fminf(1.f,fade+1.f/240.f); else fade=0.f;
        float y=l[i]*lim*fade;
        r[i]=l[i]=(isfinite(y)&&trim>0)?y:0;
    }
}
static int callback(uint32_t n,void *user) {
    (void)user;
    run_audio(jack_port_get_buffer(in,n),jack_port_get_buffer(a,n),jack_port_get_buffer(b,n),n);
    return 0;
}
static void shutdown_client(void *u) { (void)u; _exit(2); }
int main(int argc,char **argv) {
    (void)argv;
    atk=-expm1f(-1.f/288); rel=-expm1f(-1.f/7680); dec=-expm1f(-1.f/2880);
    v=voice_create(48000,1); if (!v) return 1;
    if(argc>1) {
        float x[256],l[256],r[256];
        for (int i=0;i<1800;i++) {
            for(int k=0;k<256;k++)x[k]=(i%5==0?1.0f:0.038f)*sinf((i*256+k)*.03f);
            atomic_store(&ctrl,(i/100%EFFECT_COUNT)*256+65);
            atomic_store(&gain,(i%42==1?0:1.8158f));
            atomic_store(&stamp,now_ms()-(i%42==2?800:0));
            run_audio(x,l,r,256);
            for(int k=0;k<256;k++) if(!isfinite(l[k])||r[k]!=l[k]||fabsf(l[k])>.70795f||((i%42==1||i%42==2)&&l[k]!=0)) return 4;
        }
        puts("PASS: all modes, stereo match, limiter, mute, heartbeat timeout");
        voice_free(v);return 0;
    }
    unsigned status=0;
    jack_client_t *client=jack_client_open("RoomCastDirect",3,&status);
    if(!client||jack_get_sample_rate(client)!=48000) {fprintf(stderr,"JACK unavailable status %u\n",status);return 1;}
    in=jack_port_register(client,"mic","32 bit float mono audio",1,0);
    a=jack_port_register(client,"left","32 bit float mono audio",2,0);
    b=jack_port_register(client,"right","32 bit float mono audio",2,0);
    jack_on_shutdown(client,shutdown_client,NULL);
    if (!in||!a||!b||jack_set_process_callback(client,callback,NULL)||jack_activate(client)) return 2;
    fprintf(stderr,"Active @48000, %u frames. Waiting for routing.\n",jack_get_buffer_size(client));
    char line[100]; unsigned mode; float level;
    while (fgets(line,sizeof(line),stdin)) {
        if(sscanf(line,"%u%f",&mode,&level)!=2 || (mode>>8)>=EFFECT_COUNT || (mode&255)>100 || !(level>=0 && level<=1.816f)) break;
        atomic_store(&ctrl,mode);atomic_store(&gain,level);atomic_store(&stamp,now_ms());
    }
    atomic_store(&gain,0);usleep(20000);
    jack_client_close(client);voice_free(v);return 0;
}
