#pragma once

// AudioDSPTools' ResamplingContainer was lifted from iPlug2 and expects the host project to
// provide these two names (the NAM plugin gets them from iPlug2). Include this header before
// <dsp/ResamplingContainer/ResamplingContainer.h>.

namespace iplug {
constexpr double PI = 3.14159265358979323846264338327950288;
}

constexpr int DEFAULT_BLOCK_SIZE = 512;
