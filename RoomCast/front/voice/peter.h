#pragma once
#include "formant.h"

/* A forward nasal vowel, animated jaw and reedy voice breaks. Both ears
 * share one gesture so a centred mic always keeps the same pitch and image. */
struct peter_state {
    struct formant body[2], scoop[2], nasal[2], edge[2];
    float dc[2];
    float quick, phrase, voiced, jaw, bend;
};

static inline float peter_speed(float amount)
{
    return exp2f(-(.35f + 1.1f * amount)/12.f);
}

/* Causal level tracking. Clear the tiny tail after a pause. */
static inline float peter_follow(float level, float x, float ms, float up, float down)
{
    level += (x-level)/(ms*(x>level ? up : down));
    return level < 1e-18f ? 0.f : level;
}

static inline void peter_color(struct peter_state *s, float *out,
                               unsigned channels, float ms, float amount)
{
    float g=.00314159265f/ms;
    float peak=0.f, low=0.f, body[2];
    for (unsigned c=0;c<channels;c++) {
        body[c]=resonate(&s->body[c],out[c],g*245.f,1.28f);
        peak=fmaxf(peak,fabsf(out[c]));
        low=fmaxf(low,fabsf(body[c]));
    }

    /* A stressed onset rises, a trailing syllable droops. Relative envelopes
     * keep the gesture useful over a range of different microphone gains. */
    s->quick=peter_follow(s->quick,peak,ms,3.5f,20.f);
    s->phrase=peter_follow(s->phrase,s->quick,ms,63.f,115.f);
    s->voiced=peter_follow(s->voiced,low,ms,5.f,19.f);
    float voice=fminf(1.f,1.55f*s->voiced/(s->quick+.005f));
    float denom=.008f+s->quick+s->phrase;
    float attack=fmaxf(0.f,(s->quick-1.13f*s->phrase)/denom);
    float tail=fmaxf(0.f,(.8f*s->phrase-s->quick)/denom);
    float gesture=voice*(.33f*attack-.165f*tail)*amount;
    s->bend+=(gesture-s->bend)/(ms*10.f);
    if (fabsf(s->bend)<1e-18f) s->bend=0.f;

    /* The nasal vowel opens and closes more slowly than the pitch attack.
     * Excite its resonances with an asymmetrically compressed low register
     * so even a smooth voice gets a buzzy edge. Leave sibilants legible. */
    s->jaw=peter_follow(s->jaw,voice*(.40f+.60f*attack),ms,24.f,47.f);
    float open=fminf(1.f,1.38f*s->jaw);
    float color=.21f+.79f*amount;
    float scale=.005f+.56f*s->voiced;
    for (unsigned c=0;c<channels;c++) {
        float x=out[c], b=body[c];
        float grit=(b*fabsf(b)+.65f*b*b)/(scale+fabsf(b));
        float excitation=x+color*(1.35f*grit-.63f*b);
        float scoop=resonate(&s->scoop[c],x,g*470.f,.64f);
        float nasal=resonate(&s->nasal[c],excitation,g*(700.f+370.f*open),.32f);
        float edge=resonate(&s->edge[c],excitation,g*(2230.f-640.f*open),.43f);
        float y=x + color*(.32f*b-.88f*scoop+1.40f*nasal+.95f*edge
                          +.63f*grit-.33f*x);
        s->dc[c]+=(.15f/ms)*(y-s->dc[c]);
        if (fabsf(s->dc[c])<1e-19f) s->dc[c]=0.f;
        y-=s->dc[c];
        out[c]=y/sqrtf(1.f+(1.12f+1.65f*color)*y*y);
    }
}
