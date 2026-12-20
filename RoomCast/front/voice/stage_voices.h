#pragma once
#include "formant.h"

/* Both channels share only the control envelopes, so a centered mic stays
 * centered. The announcer works on the input directly; the other characters
 * reuse the pitch buffer. None of them add feedback, reverb or background sound. */
struct stage_state {
    struct formant body[2], voice[2], upper[2], sheen[2];
    float envelope, slow, pre[2];
};

static inline float stage_speed(unsigned mode,float a)
{
    float semi = mode==KERMIT ? 1.1f + 2.35f*a :
                 mode==VADER ? -2.7f - 3.45f*a : -.65f - 1.9f*a;
    return exp2f(semi/12.f);
}

static inline float stage_soft(float x,float grit)
{
    return x/sqrtf(1.f + grit*x*x);
}

static inline float stage_envelope(struct stage_state *s,const float *x,unsigned n,float ms)
{
    float peak=fabsf(x[0]);
    if (n==2) peak=fmaxf(peak,fabsf(x[1]));
    s->envelope+=(peak-s->envelope)/(ms*(peak>s->envelope ? 3.2f:60.f));
    s->slow+=(s->envelope-s->slow)/(ms*128.f);
    if(s->envelope<1e-19f) s->envelope=0.f;
    if(s->slow<1e-19f) s->slow=0.f;
    return s->envelope/(.057f+s->envelope);
}

/* A moving upper vowel and a slight, uneven quaver around the pitch
 * target. The instantaneous rate always stays above unity. */
static inline float stage_color(struct stage_state *s,unsigned mode,float *x,
                                unsigned n,float ms,float a,float *phase)
{
    float stress=stage_envelope(s,x,n,ms), tilt=.34f+.66f*a;
    float g=.00314159265f/ms, shift=0.f;
    float rise=fmaxf(0.f,s->envelope-s->slow)/(.06f+s->envelope);
    if(mode==KERMIT) {
        float wobble=sinf(TAU*(*phase));
        *phase+=(.0045f+.0021f*stress)/ms;
        if(*phase>=1.f)*phase-=1.f;
        shift=tilt*(.018f*wobble*stress+.068f*rise);
        for(unsigned c=0;c<n;c++) {
            float y=x[c];
            float low=resonate(&s->body[c],y,340*g,.70f);
            float hollow=resonate(&s->voice[c],y,(680.f+160*stress+28*wobble)*g,.31f);
            float nose=resonate(&s->upper[c],y,(1450.f+220.f*rise)*g,.25f);
            float cut=resonate(&s->sheen[c],y,2950*g,.91f);
            y+=tilt*(1.48f*hollow+1.21f*nose-.7f*low-.61f*cut-.17f*y);
            x[c]=stage_soft((1.12f+.16f*a)*y,2.4f);
        }
    } else if(mode==VADER) {
        /* Helmet color. The faint carrier acts on speech only. */
        float carrier=sinf(TAU*(*phase));
        *phase+=(.047f+.015f*a)/ms;
        if(*phase>=1.f)*phase-=1.f;
        for(unsigned c=0;c<n;c++) {
            float y=x[c];
            float chest=resonate(&s->body[c],y,175*g,.76f);
            float grille=resonate(&s->voice[c],y,725*g,.36f);
            float steel=resonate(&s->upper[c],y,1760*g,.28f);
            float breath=resonate(&s->sheen[c],y,3900*g,.65f);
            y+=tilt*(.32f*chest+.82f*grille+.71f*steel+
                (.95f-.58f*stress)*breath-.18f*y);
            x[c]=stage_soft(y*(1.f+.27f*tilt*carrier),4.f);
        }
    } else if(mode==STADIUM) {
        /* Emphasize projection, compress peaks and keep the room dry. */
        for(unsigned c=0;c<n;c++) {
            float y=x[c];
            s->pre[c]+=1.1f/ms*(y-s->pre[c]);
            if(fabsf(s->pre[c])<1e-19f)s->pre[c]=0.f;
            float body=resonate(&s->body[c],y,325*g,.65f);
            float edge=resonate(&s->voice[c],y,2220*g,.52f);
            float top=resonate(&s->upper[c],y,4230*g,.63f);
            y+=tilt*(.68f*body+1.52f*edge+.48f*top-.8f*s->pre[c]);
            float drive=1.f+tilt*(.48f-.56f*stress);
            x[c]=stage_soft(drive*y,3.5f+7.f*tilt);
        }
    } else {
        /* Intimate narration. Preserve breath and soften hard consonants. */
        for(unsigned c=0;c<n;c++) {
            float y=x[c];
            float body=resonate(&s->body[c],y,210*g,.78f);
            float box=resonate(&s->voice[c],y,650*g,.63f);
            float presence=resonate(&s->upper[c],y,2400*g,.96f);
            float air=resonate(&s->sheen[c],y,5050*g,.84f);
            y+=tilt*(.56f*body-.37f*box-.52f*presence+(.96f-.61f*stress)*air);
            x[c]=stage_soft(y*(1.f+tilt*(.11f-.38f*stress)),1.9f);
        }
    }
    return shift;
}
