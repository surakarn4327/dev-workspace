#pragma once

#include <algorithm>
#include <atomic>
#include <cmath>

namespace t3k {

// Simple downward gate: peak follower, hysteresis, hold, smoothed gain.
class NoiseGate {
public:
  void prepare(double sampleRate)
  {
    sr_ = sampleRate;
    attack_ = std::exp(-1.0 / (0.001 * sr_));
    release_ = std::exp(-1.0 / (0.060 * sr_));
    decay_ = std::exp(-1.0 / (0.020 * sr_));
    holdSamples_ = static_cast<int>(0.050 * sr_);
    env_ = 0.0;
    gain_ = 1.0;
    hold_ = 0;
    open_ = true;
  }

  void setEnabled(bool e) { enabled_.store(e); }
  void setThresholdDb(float db) { thresholdDb_.store(db); }

  void process(double* x, int n)
  {
    if (!enabled_.load(std::memory_order_relaxed)) return;
    const double openLevel = std::pow(10.0, thresholdDb_.load(std::memory_order_relaxed) / 20.0);
    const double closeLevel = openLevel * 0.7;
    const double floorGain = 0.0316;  // -30 dB, not a hard mute
    for (int i = 0; i < n; ++i) {
      const double a = std::fabs(x[i]);
      env_ = std::max(a, env_ * decay_);
      if (env_ > openLevel) {
        open_ = true;
        hold_ = holdSamples_;
      } else if (open_ && env_ < closeLevel) {
        if (hold_ > 0) --hold_;
        else open_ = false;
      }
      const double target = open_ ? 1.0 : floorGain;
      const double coeff = target > gain_ ? attack_ : release_;
      gain_ = target + (gain_ - target) * coeff;
      x[i] *= gain_;
    }
  }

private:
  double sr_ = 48000.0, attack_ = 0.0, release_ = 0.0, decay_ = 0.0;
  int holdSamples_ = 0, hold_ = 0;
  double env_ = 0.0, gain_ = 1.0;
  bool open_ = true;
  std::atomic<bool> enabled_{true};
  std::atomic<float> thresholdDb_{-60.0f};
};

}  // namespace t3k
