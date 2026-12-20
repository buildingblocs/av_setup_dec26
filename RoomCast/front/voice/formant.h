#pragma once
#include <math.h>

struct formant { float band, low; };

/* Trapezoidal state-variable bandpass, normalized to unity at the center.
 * g is pi * frequency / sample rate, r is the reciprocal of Q. */
static inline float resonate(struct formant *s, float x, float g, float r)
{
    float b = (s->band + g * (x - s->low)) / (1.f + g * (r + g));
    s->band = 2.f * b - s->band;
    s->low += 2.f * g * b;
    if (fabsf(s->band) + fabsf(s->low) < 1e-19f)
        s->band = s->low = 0.f;
    return r * b;
}
