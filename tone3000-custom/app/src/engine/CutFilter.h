#pragma once

#include <atomic>
#include <cmath>

namespace t3k {

// LOW CUT (high-pass) and HIGH CUT (low-pass) in series, 2nd-order Butterworth. Either one is skipped
// when it is at its "off" end: low cut <= 25 Hz, high cut >= 19 kHz.
class CutFilter {
public:
  void prepare(double sampleRate)
  {
    sr_ = sampleRate;
    hp_ = {};
    lp_ = {};
  }
  void setLowCutHz(float hz) { low_.store(hz); }
  void setHighCutHz(float hz) { high_.store(hz); }

  void process(double* x, int n)
  {
    const float lo = low_.load(std::memory_order_relaxed), hi = high_.load(std::memory_order_relaxed);
    if (lo > 25.0f) {
      if (lo != hp_.hz) design(hp_, lo, true);
      run(hp_, x, n);
    } else {
      hp_.z1 = hp_.z2 = 0.0;
      hp_.hz = -1.0;
    }
    if (hi < 19000.0f) {
      if (hi != lp_.hz) design(lp_, hi, false);
      run(lp_, x, n);
    } else {
      lp_.z1 = lp_.z2 = 0.0;
      lp_.hz = -1.0;
    }
  }

private:
  struct Bq {
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0, hz = -1;
  };
  void design(Bq& f, double hz, bool highPass) const
  {
    const double w0 = 2.0 * 3.14159265358979323846 * hz / sr_, c = std::cos(w0), al = std::sin(w0) / (2.0 * 0.70710678);
    const double a0 = 1.0 + al;
    f.b0 = (highPass ? (1.0 + c) / 2.0 : (1.0 - c) / 2.0) / a0;
    f.b1 = (highPass ? -(1.0 + c) : (1.0 - c)) / a0;
    f.b2 = f.b0;
    f.a1 = -2.0 * c / a0;
    f.a2 = (1.0 - al) / a0;
    f.hz = hz;
  }
  static void run(Bq& f, double* x, int n)
  {
    for (int i = 0; i < n; ++i) {
      const double in = x[i], out = f.b0 * in + f.z1;
      f.z1 = f.b1 * in - f.a1 * out + f.z2;
      f.z2 = f.b2 * in - f.a2 * out;
      x[i] = out;
    }
  }

  double sr_ = 48000.0;
  std::atomic<float> low_{20.0f}, high_{20000.0f};
  Bq hp_, lp_;
};

}  // namespace t3k
