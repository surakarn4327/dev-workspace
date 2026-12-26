#pragma once

#include <array>
#include <atomic>
#include <cstdint>
#include <memory>
#include <vector>

#include "engine/CabIr.h"
#include "engine/CutFilter.h"
#include "engine/Eq4.h"
#include "engine/NamSlot.h"
#include "engine/NoiseGate.h"

namespace t3k {

// Signal chain (R15):
//   input -> gate -> pedal1 -> pedal2 -> amp -> cab -> pedal3 -> pedal4 -> pedal5 -> EQ -> master
//
// The chain core always runs at 48 kHz, the rate TONE3000 models are trained at. When the audio
// device runs at another rate (the user's ASIO4ALL only offers 44.1 kHz multiples), the whole core
// is wrapped in one Lanczos resampler pair (AudioDSPTools) instead of resampling every slot.
class Chain {
public:
  static constexpr int kSlots = 6;  // pedal1, pedal2, amp, pedal3, pedal4, pedal5
  static constexpr int kAmpSlot = 2;
  static constexpr double kCoreRate = 48000.0;
  static const char* slotName(int i);

  Chain();
  ~Chain();

  void prepare(double deviceSampleRate, int maxBlock);

  // Mono in, mono out, processed in place. Audio thread only.
  void processMono(float* io, int n);

  // Every position can hold a NAM model or an impulse response (TONE3000 has both kinds):
  //   pedal / amp slot i -> slot(i) (NAM) and slotIr(i) (IR);   cab position -> cabNam() and cab() (IR)
  NamSlot& slot(int i) { return slots_[static_cast<size_t>(i)]; }
  CabIr& slotIr(int i) { return irs_[static_cast<size_t>(i)]; }
  NamSlot& cabNam() { return cabNam_; }
  CabIr& cab() { return cab_; }
  NoiseGate& gate() { return gate_; }
  Eq4& eq() { return eq_; }
  CutFilter& masterCut() { return masterCut_; }  // LOW CUT / HIGH CUT after the EQ
  void setInputGainDb(float db) { inDb_.store(db); }
  void setMasterDb(float db) { masterDb_.store(db); }

  // Timing of processMono() per block, for the CPU meter.
  double avgBlockMs() const { return avgMs_.load(); }
  double maxBlockMs() const { return maxMs_.load(); }
  double budgetMs() const { return budgetMs_.load(); }
  uint64_t lateBlocks() const { return late_.load(); }
  void resetStats();

  double deviceRate() const { return deviceRate_; }
  bool resampling() const { return rs_ != nullptr; }
  double resampleLatencyMs() const { return resampleLatencyMs_; }

private:
  struct Resampler;
  void processBlock(float* io, int n);
  void core(double* x, int n);  // gate .. EQ at kCoreRate, in place

  double deviceRate_ = kCoreRate;
  int maxBlock_ = 512;
  double resampleLatencyMs_ = 0.0;
  NoiseGate gate_;
  std::array<NamSlot, kSlots> slots_;
  std::array<CabIr, kSlots> irs_;
  NamSlot cabNam_;
  CabIr cab_;
  Eq4 eq_;
  CutFilter masterCut_;
  std::unique_ptr<Resampler> rs_;
  std::vector<double> buf_, out_;
  std::atomic<float> inDb_{0.0f};
  std::atomic<float> masterDb_{0.0f};
  double inPrev_ = 1.0, masterPrev_ = 1.0;

  std::atomic<double> avgMs_{0.0}, maxMs_{0.0}, budgetMs_{0.0};
  std::atomic<uint64_t> late_{0};
};

}  // namespace t3k
