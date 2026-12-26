#include "engine/NamSlot.h"

#include <algorithm>
#include <cmath>
#include <exception>
#include <filesystem>
#include <memory>

#include "NAM/dsp.h"
#include "NAM/get_dsp.h"

namespace t3k {

namespace {
// Same target the NAM plugin and the TONE3000 preview engine normalise to.
constexpr double kTargetLoudnessDb = -18.0;
double dbToGain(double db) { return std::pow(10.0, db / 20.0); }
}  // namespace

struct NamSlot::Model {
  std::unique_ptr<nam::DSP> dsp;  // null = "no model"
  double normGain = 1.0;
  bool mismatch = false;
};

NamSlot::NamSlot()
{
  for (auto& r : retired_) r.store(nullptr);
}

NamSlot::~NamSlot()
{
  delete pending_.exchange(nullptr);
  delete current_;
  freeRetired();
}

void NamSlot::freeRetired()
{
  for (auto& r : retired_) delete r.exchange(nullptr);
}

void NamSlot::prepare(double sampleRate, int maxBlock)
{
  sampleRate_ = sampleRate;
  maxBlock_ = maxBlock;
  scratch_.assign(static_cast<size_t>(maxBlock), 0.0);
  dry_.assign(static_cast<size_t>(maxBlock), 0.0);
  lpA_ = 1.0 - std::exp(-2.0 * 3.14159265358979 * 1000.0 / sampleRate);
  lp_ = 0.0;
  hp_ = Biquad();
  lpf_ = Biquad();
}

void NamSlot::publish(Model* m)
{
  freeRetired();
  delete pending_.exchange(m);
  loaded_.store(m->dsp != nullptr);
  mismatch_.store(m->mismatch);
}

bool NamSlot::load(const std::string& path, std::string& error)
{
  auto* m = new Model();
  try {
    m->dsp = nam::get_dsp(std::filesystem::path(path));
    m->dsp->Reset(sampleRate_, maxBlock_);
    if (m->dsp->HasLoudness()) m->normGain = dbToGain(kTargetLoudnessDb - m->dsp->GetLoudness());
    const double expected = m->dsp->GetExpectedSampleRate();
    m->mismatch = expected > 0.0 && std::fabs(expected - sampleRate_) > 1.0 && !m->dsp->SupportsArbitrarySampleRate();
  } catch (const std::exception& ex) {
    delete m;
    error = std::string("Failed to load NAM model: ") + ex.what();
    return false;
  }
  {
    std::lock_guard<std::mutex> lock(pathMutex_);
    path_ = path;
  }
  publish(m);
  return true;
}

void NamSlot::clear()
{
  {
    std::lock_guard<std::mutex> lock(pathMutex_);
    path_.clear();
  }
  publish(new Model());
}

std::string NamSlot::path() const
{
  std::lock_guard<std::mutex> lock(pathMutex_);
  return path_;
}

void NamSlot::process(double* buf, int n)
{
  if (Model* p = pending_.exchange(nullptr)) {
    Model* old = current_;
    current_ = p;
    if (old != nullptr) {
      bool parked = false;
      for (auto& r : retired_) {
        Model* expected = nullptr;
        if (r.compare_exchange_strong(expected, old)) { parked = true; break; }
      }
      (void)parked;  // if every slot is taken the model leaks; never free on the audio thread
    }
  }
  if (n <= 0 || current_ == nullptr || current_->dsp == nullptr || current_->mismatch) return;
  if (!enabled_.load(std::memory_order_relaxed) || n > static_cast<int>(scratch_.size())) return;

  const double inG = dbToGain(inDb_.load(std::memory_order_relaxed));
  const double norm = normalize_.load(std::memory_order_relaxed) ? current_->normGain : 1.0;
  const double volG = dbToGain(outDb_.load(std::memory_order_relaxed));
  const float mix = mix_.load(std::memory_order_relaxed);
  const bool blend = mix < 0.999f;
  const float tone = tone_.load(std::memory_order_relaxed);
  const bool tilt = std::fabs(tone) > 0.002f;
  const double gHi = dbToGain(6.0 * tone), gLo = dbToGain(-6.0 * tone);

  if (blend) std::copy(buf, buf + n, dry_.begin());  // dry = the signal before DRIVE and the model

  // DRIVE: gain into the model (ramped to avoid clicks)
  const double inStep = (inG - inPrev_) / n;
  double g = inPrev_;
  for (int i = 0; i < n; ++i) { g += inStep; buf[i] *= g; }
  inPrev_ = inG;

  double* in[1] = {buf};
  double* out[1] = {scratch_.data()};
  current_->dsp->process(in, out, n);

  // wet = model output, optional TONE tilt, optional MIX with the dry signal
  for (int i = 0; i < n; ++i) {
    double w = scratch_[static_cast<size_t>(i)] * norm;
    lp_ += lpA_ * (w - lp_);
    if (tilt) w = lp_ * gLo + (w - lp_) * gHi;
    buf[i] = blend ? dry_[static_cast<size_t>(i)] * (1.0 - mix) + w * mix : w;
  }

  // LOW CUT / HIGH CUT (2nd-order Butterworth), only when set
  const float lowHz = lowCut_.load(std::memory_order_relaxed), highHz = highCut_.load(std::memory_order_relaxed);
  auto design = [this](Biquad& f, double hz, bool highPass) {
    const double w0 = 2.0 * 3.14159265358979 * hz / sampleRate_, c = std::cos(w0), al = std::sin(w0) / (2.0 * 0.70710678);
    const double a0 = 1.0 + al;
    f.b0 = (highPass ? (1.0 + c) / 2.0 : (1.0 - c) / 2.0) / a0;
    f.b1 = (highPass ? -(1.0 + c) : (1.0 - c)) / a0;
    f.b2 = f.b0;
    f.a1 = -2.0 * c / a0;
    f.a2 = (1.0 - al) / a0;
    f.appliedHz = hz;
  };
  auto run = [n, buf](Biquad& f) {
    for (int i = 0; i < n; ++i) {
      const double x = buf[i], y = f.b0 * x + f.z1;
      f.z1 = f.b1 * x - f.a1 * y + f.z2;
      f.z2 = f.b2 * x - f.a2 * y;
      buf[i] = y;
    }
  };
  if (lowHz > 25.0f) {
    if (lowHz != hp_.appliedHz) design(hp_, lowHz, true);
    run(hp_);
  } else { hp_.z1 = hp_.z2 = 0.0; hp_.appliedHz = -1; }
  if (highHz < 19000.0f) {
    if (highHz != lpf_.appliedHz) design(lpf_, highHz, false);
    run(lpf_);
  } else { lpf_.z1 = lpf_.z2 = 0.0; lpf_.appliedHz = -1; }

  // VOL after the blend
  const double volStep = (volG - outPrev_) / n;
  g = outPrev_;
  for (int i = 0; i < n; ++i) { g += volStep; buf[i] *= g; }
  outPrev_ = volG;
}

}  // namespace t3k
