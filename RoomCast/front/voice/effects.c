/* Processes mono or stereo audio in place. The dry path keeps the original
 * samples and timestamp, and nothing on the audio thread allocates, locks or does I/O. */
#include "effects.h"
#include <math.h>
#include <stdlib.h>

#define HISTORY 8192
#define MASK (HISTORY - 1)
#define TAU 6.283185307179586f

#include "cartman.h"
#include "homer.h"
#include "peter.h"
#include "stage_voices.h"

struct sound {
    unsigned mode;
    float amount, speed, phase, delay, jump;
    unsigned remaining;
    union {
        struct { float hp[2], lp[2], lp2[2]; };
        struct cartman_state cartman;
        struct homer_state homer;
        struct peter_state peter;
        struct stage_state stage;
    };
};
struct voice {
    unsigned channels, cursor, fade, transition, overlap;
    float ms, smooth;
    struct sound current, previous;
    float ring[2][HISTORY];
};

struct voice *voice_create(unsigned rate, unsigned channels)
{
    if (rate < 16000 || rate > 192000 || !channels || channels > 2) return NULL;
    struct voice *v = calloc(1,sizeof(*v));
    if (!v) return NULL;
    v->channels = channels;
    v->ms = rate * .001f;
    v->fade = (unsigned)(8*v->ms);
    v->overlap = (unsigned)(5*v->ms);
    v->smooth = 1.f / (8*v->ms);
    return v;
}

void voice_free(struct voice *v) { free(v); }

static inline float tap(const float *ring, unsigned cursor, float delay)
{
    unsigned n = (unsigned)delay;
    float t = delay - n;
    unsigned p = cursor - n;
    float a = ring[p & MASK];
    return a + (ring[(p-1) & MASK] - a)*t;
}

/* Pick the splice with the best waveform match in the last 6 ms. Use the
 * same splice in both channels to keep a centered mic centered. */
static int find_jump(const struct voice *v, float delay, int sign)
{
    int base = (int)delay;
    int step = (int)(v->ms / 12);
    int best = (int)(12*v->ms);
    int window = (int)(6*v->ms);
    const float *ring = v->ring[0];
    float best_score = -2.f;
    for (int pass=0; pass<2; pass++) {
        int start = pass ? best-step : (int)(8*v->ms);
        int stop  = pass ? best+step : (int)(18*v->ms);
        for (int n=start; n<=stop; n+=pass ? 1 : step) {
            float power=1e-10f, dot=0;
            for (int i=0; i<window; i+=step) {
                unsigned k = v->cursor-base-i;
                float a = ring[k & MASK], b = ring[(k-sign*n) & MASK];
                dot += a*b;
                power += a*a+b*b;
            }
            float score = 2*dot/power;
            if (score > best_score) { best_score=score; best=n; }
        }
    }
    return best*sign;
}

static inline void process_sample(struct voice *v, struct sound *s, float *out)
{
    float a = s->amount;
    unsigned k = v->cursor;
    switch (s->mode) {
    case GIANT:
    case CHIPMUNK:
    case CARTMAN:
    case HOMER:
    case PETER:
    case KERMIT:
    case VADER:
    case NARRATOR: {
        /* A faster read head raises pitch. Before it catches the writer
         * (or falls behind), crossfade onto an adjacent matched syllable. */
        /* Pitch contours can pass through unity in either direction. */
        float speed = s->speed;
        if (s->mode==HOMER)
            speed *= homer_inflect(&s->homer,out,v->channels,v->ms,a);
        if (s->mode==PETER) speed += s->peter.bend;
        int dir = speed > 1.f ? 1 : -1;
        if (!s->remaining && (dir > 0 ? s->delay <= 7*v->ms : s->delay >= 21*v->ms)) {
            s->jump = find_jump(v,s->delay,dir);
            s->remaining = v->overlap;
        }
        float t = (float)s->remaining / v->overlap;
        t = t*t*(3.f-2.f*t);
        for (unsigned c=0;c<v->channels;c++) {
            const float *ring = v->ring[c];
            float x = tap(ring,k,s->delay);
            if (s->remaining) {
                float y = tap(ring,k,s->delay+s->jump);
                x = y + t*(x-y);
            }
            out[c]=x;
        }
        if (s->mode==CARTMAN) cartman_color(&s->cartman,out,v->channels,a);
        if (s->mode==HOMER) homer_color(&s->homer,out,v->channels,v->ms,a);
        if (s->mode==PETER) peter_color(&s->peter,out,v->channels,v->ms,a);
        if (s->mode==KERMIT || s->mode==VADER || s->mode==NARRATOR)
            speed += stage_color(&s->stage,s->mode,out,v->channels,v->ms,a,&s->phase);
        s->delay += 1.f-speed;
        if (s->remaining && --s->remaining==0) s->delay+=s->jump;
        break;
    }
    case STADIUM:
        stage_color(&s->stage,s->mode,out,v->channels,v->ms,a,&s->phase);
        break;
    case ROBOT: {
        float wave = sinf(s->phase*TAU);
        float carrier = wave*(1.5f-.5f*wave*wave);
        float wet=.55f+.45f*a;
        float gain=1.15f*(1.f-wet+wet*carrier);
        for (unsigned c=0;c<v->channels;c++) out[c]*=gain;
        s->phase += (.035f + .068f*a)/v->ms;
        break;
    }
    case ALIEN: {
        float depth=.8f+6.5f*a;
        float delay=(1.f+depth*(1.f+sinf(TAU*s->phase)))*v->ms;
        for (unsigned c=0;c<v->channels;c++) out[c]=tap(v->ring[c],k,delay);
        s->phase += (.004f+.0055f*a)/v->ms;
        break;
    }
    case RADIO: {
        /* Band-limited, slightly overdriven walkie-talkie. No noise floor. */
        float high = (1.0f+1.6f*a)/v->ms, low=(23.f-10.f*a)/v->ms;
        for (unsigned c=0;c<v->channels;c++) {
            float x=out[c];
            s->hp[c] += high*(x-s->hp[c]);
            float drive=1.5f+6.0f*a;
            float y=(x-s->hp[c])*drive;
            y=1.65f*(y/(1.f+fabsf(y)))/drive;
            s->lp[c] += fminf(.9f,low)*(y-s->lp[c]);
            s->lp2[c] += fminf(.9f,low)*(s->lp[c]-s->lp2[c]);
            out[c]=s->lp2[c];
        }
        break;
    }
    default: break;
    }
    if (s->phase>=1.f) s->phase-=1.f;
}

void voice_process(struct voice *v, float **audio, uint32_t frames, unsigned effect, unsigned strength)
{
    if (!v || !frames) return;
    if (effect>=EFFECT_COUNT || !strength || strength>100) effect=NORMAL;
    float target = effect==NORMAL ? 0 : .01f*strength;
    float speed=1.f;
    if (effect==GIANT || effect==CHIPMUNK)
        speed=exp2f((effect==GIANT ? -1.f : 1.f)*(3.f+8.f*target)/12.f);
    else if (effect==CARTMAN) speed=cartman_speed(target);
    else if (effect==HOMER) speed=homer_speed(target);
    else if (effect==PETER) speed=peter_speed(target);
    else if (effect==KERMIT || effect==VADER || effect==NARRATOR)
        speed=stage_speed(effect,target);
    for (unsigned i=0;i<frames;i++,v->cursor++) {
        if (!v->transition && v->current.mode!=effect) {
            v->previous=v->current;
            v->current=(struct sound){.mode=effect,.amount=target,.speed=speed,
                .delay=(speed<1.f ? 4.f : 18.f)*v->ms};
            if (effect>=KERMIT) v->current.stage=(struct stage_state){0};
            if (effect==CARTMAN) v->current.cartman=cartman_init(v->ms);
            if (effect==HOMER) v->current.homer=(struct homer_state){0};
            if (effect==PETER) v->current.peter=(struct peter_state){0};
            v->transition=v->fade;
        }
        float dry[2]={0};
        for (unsigned c=0;c<v->channels;c++)
            v->ring[c][v->cursor & MASK]=dry[c]=audio[c][i];
        if (!v->transition && !effect) continue;
        if (effect==v->current.mode) {
            v->current.amount+=v->smooth*(target-v->current.amount);
            v->current.speed+=v->smooth*(speed-v->current.speed);
        }
        float out[2]={dry[0],dry[1]};
        process_sample(v,&v->current,out);
        if (v->transition) {
            process_sample(v,&v->previous,dry);
            float t=(float)v->transition--/v->fade;
            t=t*t*(3.f-2.f*t);
            for (unsigned c=0;c<v->channels;c++) out[c]+=t*(dry[c]-out[c]);
        }
        for (unsigned c=0;c<v->channels;c++) audio[c][i]=out[c];
    }
}
