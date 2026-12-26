#pragma once

#include <array>
#include <atomic>
#include <mutex>
#include <string>
#include <vector>

namespace t3k {

// One slot that runs a NAM model (pedal, amp). Models are loaded on any non-audio thread
// and handed to the audio thread through a lock-free pointer swap. The audio thread never
// allocates or frees: retired models are parked until the next load/clear call frees them.
class NamSlot {
public:
  NamSlot();
  ~NamSlot();
  NamSlot(const NamSlot&) = delete;
  NamSlot& operator=(const NamSlot&) = delete;

  void prepare(double sampleRate, int maxBlock);

  // Non-audio thread. Returns false and fills `error` on failure (old model stays).
  bool load(const std::string& path, std::string& error);
  void clear();

  // Audio thread. `buf` is processed in place.
  void process(double* buf, int n);

  void setEnabled(bool e) { enabled_.store(e); }
  void setInputGainDb(float db) { inDb_.store(db); }
  void setOutputGainDb(float db) { outDb_.store(db); }
  void setNormalize(bool on) { normalize_.store(on); }
  void setTone(float t) { tone_.store(t); }  // -1..+1: tilt around 1 kHz after the model (+/-6 dB)
  void setMix(float m) { mix_.store(m); }    // 0..1: dry/wet blend (1 = model only)
  void setLowCutHz(float hz) { lowCut_.store(hz); }    // high-pass after the model; <= 25 Hz = off
  void setHighCutHz(float hz) { highCut_.store(hz); }  // low-pass after the model; >= 19 kHz = off

  std::string path() const;
  bool hasModel() const { return loaded_.load(); }
  // True when the model needs a sample rate the device is not running at.
  bool rateMismatch() const { return mismatch_.load(); }
  double sampleRate() const { return sampleRate_; }

private:
  struct Model;
  void publish(Model* m);
  void freeRetired();

  double sampleRate_ = 48000.0;
  int maxBlock_ = 512;

  std::atomic<Model*> pending_{nullptr};
  std::array<std::atomic<Model*>, 4> retired_;
  Model* current_ = nullptr;  // audio thread only

  std::atomic<bool> enabled_{true};
  std::atomic<bool> normalize_{true};
  std::atomic<float> inDb_{0.0f};
  std::atomic<float> outDb_{0.0f};
  std::atomic<float> tone_{0.0f};
  std::atomic<float> mix_{1.0f};
  std::atomic<float> lowCut_{20.0f}, highCut_{20000.0f};
  struct Biquad {
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0, appliedHz = -1;
  };
  Biquad hp_, lpf_;
  std::atomic<bool> loaded_{false};
  std::atomic<bool> mismatch_{false};
  double inPrev_ = 1.0, outPrev_ = 1.0;
  double lp_ = 0.0, lpA_ = 0.12;  // one-pole split for the tone tilt

  std::vector<double> scratch_, dry_;
  mutable std::mutex pathMutex_;
  std::string path_;
};

}  // namespace t3k
