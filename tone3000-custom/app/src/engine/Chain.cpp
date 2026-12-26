#include "engine/Chain.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <functional>

#include "engine/AudioDspToolsShim.h"
#include "dsp/ResamplingContainer/ResamplingContainer.h"

namespace t3k {

struct Chain::Resampler {
  dsp::ResamplingContainer<double, 1, 12> rc{Chain::kCoreRate};
  std::function<void(double**, double**, int)> func;
};

Chain::Chain() = default;
Chain::~Chain() = default;

const char* Chain::slotName(int i)
{
  static const char* names[kSlots] = {"Pedal 1", "Pedal 2", "Amp", "Pedal 3", "Pedal 4", "Pedal 5"};
  return names[i];
}

void Chain::prepare(double deviceSampleRate, int maxBlock)
{
  deviceRate_ = deviceSampleRate;
  maxBlock_ = maxBlock;
  buf_.assign(static_cast<size_t>(maxBlock), 0.0);
  out_.assign(static_cast<size_t>(maxBlock), 0.0);

  const bool resample = std::fabs(deviceSampleRate - kCoreRate) > 1.0;
  const int coreMax = resample ? static_cast<int>(std::ceil(maxBlock * kCoreRate / deviceSampleRate)) + 8 : maxBlock;

  gate_.prepare(kCoreRate);
  for (auto& s : slots_) s.prepare(kCoreRate, coreMax);
  for (auto& r : irs_) r.prepare(kCoreRate, coreMax);
  cabNam_.prepare(kCoreRate, coreMax);
  cab_.prepare(kCoreRate, coreMax);
  eq_.prepare(kCoreRate);
  masterCut_.prepare(kCoreRate);

  if (resample) {
    auto r = std::make_unique<Resampler>();
    r->rc.Reset(deviceSampleRate, maxBlock);
    r->func = [this](double** in, double** out, int m) {
      std::memcpy(out[0], in[0], static_cast<size_t>(m) * sizeof(double));
      core(out[0], m);
    };
    resampleLatencyMs_ = r->rc.GetLatency() / deviceSampleRate * 1000.0;
    rs_ = std::move(r);
  } else {
    rs_.reset();
    resampleLatencyMs_ = 0.0;
  }
  inPrev_ = masterPrev_ = 1.0;
  resetStats();
}

void Chain::resetStats()
{
  avgMs_.store(0.0);
  maxMs_.store(0.0);
  late_.store(0);
}

void Chain::processMono(float* io, int n)
{
  int done = 0;
  while (done < n) {
    const int block = std::min(n - done, maxBlock_);
    processBlock(io + done, block);
    done += block;
  }
}

void Chain::core(double* x, int n)
{
  gate_.process(x, n);
  for (size_t i = 0; i < 3; ++i) {  // pedal 1, pedal 2, amp
    slots_[i].process(x, n);
    irs_[i].process(x, n);
  }
  cabNam_.process(x, n);
  cab_.process(x, n);
  for (size_t i = 3; i < 6; ++i) {  // pedal 3, 4, 5
    slots_[i].process(x, n);
    irs_[i].process(x, n);
  }
  eq_.process(x, n);
  masterCut_.process(x, n);
}

void Chain::processBlock(float* io, int n)
{
  if (n <= 0) return;
  const auto t0 = std::chrono::steady_clock::now();
  double* x = buf_.data();

  const double inG = std::pow(10.0, inDb_.load(std::memory_order_relaxed) / 20.0);
  const double inStep = (inG - inPrev_) / n;
  double g = inPrev_;
  for (int i = 0; i < n; ++i) { g += inStep; x[i] = static_cast<double>(io[i]) * g; }
  inPrev_ = inG;

  if (rs_ != nullptr) {
    double* in[1] = {x};
    double* out[1] = {out_.data()};
    rs_->rc.ProcessBlock(in, out, n, rs_->func);
    x = out_.data();
  } else {
    core(x, n);
  }

  const double mG = std::pow(10.0, masterDb_.load(std::memory_order_relaxed) / 20.0);
  const double mStep = (mG - masterPrev_) / n;
  g = masterPrev_;
  for (int i = 0; i < n; ++i) {
    g += mStep;
    io[i] = static_cast<float>(std::tanh(x[i] * g));  // soft limiter protects the speakers
  }
  masterPrev_ = mG;

  const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
  const double budget = n / deviceRate_ * 1000.0;
  budgetMs_.store(budget, std::memory_order_relaxed);
  avgMs_.store(avgMs_.load(std::memory_order_relaxed) * 0.95 + ms * 0.05, std::memory_order_relaxed);
  if (ms > maxMs_.load(std::memory_order_relaxed)) maxMs_.store(ms, std::memory_order_relaxed);
  if (ms > budget) late_.fetch_add(1, std::memory_order_relaxed);
}

}  // namespace t3k
