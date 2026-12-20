#pragma once
#include "formant.h"

/* A rounded, throaty cartoon voice. The dry input drives one shared
 * syllable contour. Each channel keeps its own resonator memories. */
struct homer_state {
    struct formant throat[2], nose[2], scoop[2];
    float fast, slow, bend;
};

static inline float homer_speed(float amount)
{
    return exp2f(-(1.f + 2.6f * amount) / 12.f);
}

/* An emphatic attack pitches up, then settles into a low drawl as the
 * vowel rounds off. Two envelope followers make the contour follow the
 * speaker's timing rather than repeating a vibrato on every held note. */
static inline float homer_inflect(struct homer_state *s, const float *in,
                                 unsigned channels, float ms, float amount)
{
    float peak = fabsf(in[0]);
    if (channels == 2) peak = fmaxf(peak, fabsf(in[1]));
    s->fast += (peak - s->fast) / (ms * 7.f);
    s->slow += (peak - s->slow) / (ms * 63.f);
    float stress = (s->fast - s->slow) / (s->fast + s->slow + .006f);
    s->bend += (stress - s->bend) / (ms * 9.f);
    if (s->slow < 1e-19f)
        s->fast = s->slow = s->bend = 0.f;
    float contour = s->bend * (s->bend > 0.f ? .56f : .24f);
    return 1.f + amount * contour;
}

static inline void homer_color(struct homer_state *s, float *out,
                               unsigned channels, float ms, float amount)
{
    float color = .25f + .75f * amount;
    float g = .00314159265f / ms;
    float jaw = .22f + .43f * s->fast / (.055f + s->fast) + .80f * s->bend;
    jaw = fminf(1.f, fmaxf(0.f, jaw));
    float throat = g * (350.f + 380.f * jaw);
    float nose = g * (785.f + 465.f * jaw);
    float drive = .004f + .72f * s->fast;
    for (unsigned c = 0; c < channels; ++c) {
        float x = out[c];
        /* Shape only the vowel excitation. The resonators reject the DC
         * from asymmetric drive and the direct path keeps consonants. */
        float pulse = x / sqrtf(drive * drive + x * x);
        float exc = .72f * x + drive * pulse * (1.05f + .86f * pulse);
        float body = resonate(&s->throat[c], exc, throat, .42f);
        float buzz = resonate(&s->nose[c], exc, nose, .34f);
        float scoop = resonate(&s->scoop[c], x, g * 1860.f, .74f);
        float y = x + color * (1.50f * body + .99f * buzz - .54f * scoop - .20f * x);
        out[c] = y / sqrtf(1.f + (1.f + 2.f * color) * y * y);
    }
}
