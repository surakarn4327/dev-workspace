#pragma once

#include <array>
#include <atomic>
#include <mutex>
#include <string>
#include <vector>

namespace t3k {

// Cabinet impulse response slot (AudioDSPTools convolution). Same hand-off scheme as NamSlot.
class CabIr {
public:
  CabIr();
  ~CabIr();
  CabIr(const CabIr&) = delete;
  CabIr& operator=(const CabIr&) = delete;

  void prepare(double sampleRate, int maxBlock);
  bool load(const std::string& path, std::string& error);
  void clear();
  void process(double* buf, int n);  // audio thread, in place

  void setEnabled(bool e) { enabled_.store(e); }
  void setInputGainDb(float db) { inDb_.store(db); }
  void setOutputGainDb(float db) { outDb_.store(db); }  // VOL
  void setMix(float m) { mix_.store(m); }                // 0..1 dry/wet (reverbs and rooms)
  void setLowCutHz(float hz) { lowCut_.store(hz); }      // high-pass on the IR output; <= 25 Hz = off
  void setHighCutHz(float hz) { highCut_.store(hz); }    // low-pass on the IR output; >= 19 kHz = off
  // Room mode (call before load): the wet level is matched to the dry level so MIX behaves like a
  // normal reverb mix. Cab mode keeps the fixed cab level.
  void setRoomMode(bool on) { room_.store(on); }
  std::string path() const;
  bool hasIr() const { return loaded_.load(); }

private:
  struct Ir;
  void publish(Ir* ir);
  void freeRetired();

  double sampleRate_ = 48000.0;
  int maxBlock_ = 512;
  std::atomic<Ir*> pending_{nullptr};
  std::array<std::atomic<Ir*>, 4> retired_;
  Ir* current_ = nullptr;  // audio thread only
  std::atomic<bool> enabled_{true};
  std::atomic<bool> loaded_{false};
  std::atomic<float> inDb_{0.0f}, outDb_{0.0f}, mix_{1.0f}, lowCut_{20.0f}, highCut_{20000.0f};
  std::atomic<bool> room_{false};
  double inPrev_ = 1.0, outPrev_ = 1.0;
  std::vector<double> dry_;
  struct Biquad {
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
    float appliedHz = -1.0f;
  } hp_, lp_;
  mutable std::mutex pathMutex_;
  std::string path_;
};

}  // namespace t3k
