// Logical coordinates shared by the painter and the seat's hit tests.
#pragma once
#include <math.h>

enum {
	FACE_WIDTH = 440, FACE_HEIGHT = 456,
	FIELD_Y = 166, ARROW_X = 144,
	SHAKE_MS = 260
};

static double fit(double width, double height) {
	return fmin(1., fmin(width / FACE_WIDTH, height / FACE_HEIGHT));
}
