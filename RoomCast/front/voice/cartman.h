#pragma once
#include <math.h>
/* Short, pinched vowels over a modest pitch lift. Both resonators use the
 * same coefficients in each channel but keep their filter history separate. */
struct cartman_peak {
    float b, a1, a2, z1[2], z2[2];
};
struct cartman_state {
    struct cartman_peak nose, bite;
    float chest[2], chest_rate;
};

static inline float cartman_speed(float amount)
{
    return exp2f((1.8f+4.8f*amount)/12.f);
}

/* Unity-peak bandpass, parameterized in kHz because ms is samples per ms. */
static inline struct cartman_peak cartman_band(float ms, float khz, float q)
{
    float w=TAU*khz/ms;
    float alpha=sinf(w)/(2.f*q);
    float scale=1.f/(1.f+alpha);
    return (struct cartman_peak){.b=alpha*scale,.a1=-2.f*cosf(w)*scale,.a2=(1.f-alpha)*scale};
}

static inline struct cartman_state cartman_init(float ms)
{
    return (struct cartman_state){
        .nose=cartman_band(ms,1.03f,1.5f), .bite=cartman_band(ms,2.55f,1.15f),
        .chest_rate=1.f-expf(-TAU*.41f/ms)
    };
}

static inline float cartman_resonate(struct cartman_peak *p, unsigned c, float x)
{
    float y=p->b*x+p->z1[c];
    p->z1[c]=p->z2[c]-p->a1*y;
    p->z2[c]=-p->b*x-p->a2*y;
    if (fabsf(p->z1[c])+fabsf(p->z2[c])<1e-19f) p->z1[c]=p->z2[c]=0.f;
    return y;
}

static inline void cartman_color(struct cartman_state *s, float *out,
                                 unsigned channels, float amount)
{
    float depth=.32f+.68f*amount;
    for (unsigned c=0;c<channels;c++) {
        float x=out[c];
        s->chest[c]+=s->chest_rate*(x-s->chest[c]);
        if (fabsf(s->chest[c])<1e-19f) s->chest[c]=0.f;
        float nose=cartman_resonate(&s->nose,c,x);
        float bite=cartman_resonate(&s->bite,c,x);
        float y=x+depth*(.95f*nose+.46f*bite-.62f*s->chest[c]);
        /* Round the louder syllables instead of clipping nasal peaks. */
        out[c]=(1.20f+.16f*amount)*y/(1.f+(1.f+1.15f*amount)*fabsf(y));
    }
}
