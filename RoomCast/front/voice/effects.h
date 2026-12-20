#pragma once
#include <stdint.h>

enum effect { NORMAL, GIANT, CHIPMUNK, ROBOT, ALIEN, RADIO, CARTMAN, HOMER, PETER, KERMIT, VADER, STADIUM, NARRATOR, EFFECT_COUNT };
struct voice;
struct voice *voice_create(unsigned rate, unsigned channels);
void voice_process(struct voice *, float **audio, uint32_t frames, unsigned effect, unsigned strength);
void voice_free(struct voice *);
