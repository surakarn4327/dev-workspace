#include "engine/CabIr.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <memory>
#include <vector>

#include "dsp/ImpulseResponse.h"

namespace t3k {

namespace {
// AudioDSPTools already applies a fixed -18 dB cut; this extra trim keeps amp-only and
// amp+cab levels comparable (same value the TONE3000 preview engine uses).
constexpr double kIrTrimDb = -3.0;

// AudioDSPTools' own loader only reads mono files, but many TONE3000 impulse responses (reverbs,
// rooms) are stereo. This reader (adapted from the TONE3000 preview engine, MIT) downmixes any
// channel count to mono; the chain is mono anyway.
bool readLE(std::ifstream& f, void* dst, size_t n)
{
  f.read(reinterpret_cast<char*>(dst), static_cast<std::streamsize>(n));
  return static_cast<size_t>(f.gcount()) == n;
}

bool readWavMono(const std::string& path, std::vector<float>& mono, double& sampleRate, std::string& error)
{
  std::ifstream f(path, std::ios::binary);
  if (!f) { error = "Could not open " + path; return false; }
  char riff[4], wave[4];
  uint32_t riffSize = 0;
  if (!readLE(f, riff, 4) || !readLE(f, &riffSize, 4) || !readLE(f, wave, 4) || std::memcmp(riff, "RIFF", 4) != 0 || std::memcmp(wave, "WAVE", 4) != 0) {
    error = "Not a RIFF/WAVE file";
    return false;
  }
  uint16_t format = 0, channels = 0, bits = 0;
  uint32_t rate = 0;
  std::vector<char> data;
  while (f) {
    char id[4];
    uint32_t size = 0;
    if (!readLE(f, id, 4) || !readLE(f, &size, 4)) break;
    if (std::memcmp(id, "fmt ", 4) == 0) {
      std::vector<char> fmt(size);
      if (size < 16 || !readLE(f, fmt.data(), size)) break;
      std::memcpy(&format, fmt.data(), 2);
      std::memcpy(&channels, fmt.data() + 2, 2);
      std::memcpy(&rate, fmt.data() + 4, 4);
      std::memcpy(&bits, fmt.data() + 14, 2);
      if (format == 0xFFFE && size >= 26) std::memcpy(&format, fmt.data() + 24, 2);  // WAVE_FORMAT_EXTENSIBLE
    } else if (std::memcmp(id, "data", 4) == 0) {
      data.resize(size);
      if (!readLE(f, data.data(), size)) break;
    } else {
      f.seekg(size + (size & 1), std::ios::cur);
    }
    if (!data.empty() && channels != 0) break;
  }
  if (channels == 0 || rate == 0 || data.empty()) { error = "Missing fmt/data chunk"; return false; }
  const bool supported = (format == 3 && bits == 32) || (format == 1 && (bits == 16 || bits == 24 || bits == 32));
  if (!supported) { error = "Unsupported WAV format (" + std::to_string(format) + "/" + std::to_string(bits) + " bit)"; return false; }

  const size_t bytes = bits / 8, frames = data.size() / (bytes * channels);
  mono.assign(frames, 0.0f);
  auto sampleAt = [&](size_t frame, size_t ch) -> float {
    const char* p = data.data() + (frame * channels + ch) * bytes;
    if (format == 3) { float v; std::memcpy(&v, p, 4); return v; }
    if (bits == 16) { int16_t v; std::memcpy(&v, p, 2); return static_cast<float>(v) / 32768.0f; }
    if (bits == 24) {
      const int32_t v = (static_cast<uint8_t>(p[0])) | (static_cast<uint8_t>(p[1]) << 8) | (static_cast<int8_t>(p[2]) << 16);
      return static_cast<float>(v) / 8388608.0f;
    }
    int32_t v; std::memcpy(&v, p, 4); return static_cast<float>(v) / 2147483648.0f;
  };
  for (size_t i = 0; i < frames; ++i) {
    float acc = 0.0f;
    for (size_t c = 0; c < channels; ++c) acc += sampleAt(i, c);
    mono[i] = acc / static_cast<float>(channels);
  }
  sampleRate = static_cast<double>(rate);
  return !mono.empty();
}
}  // namespace

struct CabIr::Ir {
  std::unique_ptr<::dsp::ImpulseResponse> ir;  // null = "no IR"
  double makeup = 1.0;                          // room mode: gain that brings the wet level to the dry level
};

namespace {
// RBJ second-order high-pass / low-pass
void designFilter(double& b0, double& b1, double& b2, double& a1, double& a2, double hz, double sr, bool highPass)
{
  const double w0 = 2.0 * 3.14159265358979 * std::min(hz, sr * 0.45) / sr;
  const double cw = std::cos(w0), alpha = std::sin(w0) / (2.0 * 0.7071);
  const double a0 = 1.0 + alpha;
  if (highPass) {
    b0 = (1.0 + cw) / 2.0 / a0;
    b1 = -(1.0 + cw) / a0;
    b2 = (1.0 + cw) / 2.0 / a0;
  } else {
    b0 = (1.0 - cw) / 2.0 / a0;
    b1 = (1.0 - cw) / a0;
    b2 = (1.0 - cw) / 2.0 / a0;
  }
  a1 = -2.0 * cw / a0;
  a2 = (1.0 - alpha) / a0;
}
}  // namespace

CabIr::CabIr()
{
  for (auto& r : retired_) r.store(nullptr);
}

CabIr::~CabIr()
{
  delete pending_.exchange(nullptr);
  delete current_;
  freeRetired();
}

void CabIr::freeRetired()
{
  for (auto& r : retired_) delete r.exchange(nullptr);
}

void CabIr::prepare(double sampleRate, int maxBlock)
{
  sampleRate_ = sampleRate;
  maxBlock_ = maxBlock;
  dry_.assign(static_cast<size_t>(maxBlock), 0.0);
  hp_ = Biquad();
  lp_ = Biquad();
}

void CabIr::publish(Ir* ir)
{
  freeRetired();
  delete pending_.exchange(ir);
  loaded_.store(ir->ir != nullptr);
}

bool CabIr::load(const std::string& path, std::string& error)
{
  auto* m = new Ir();
  ::dsp::ImpulseResponse::IRData data;
  bool haveData = false;
  m->ir = std::make_unique<::dsp::ImpulseResponse>(path.c_str(), sampleRate_);
  if (m->ir->GetWavState() == ::dsp::wav::LoadReturnCode::ERROR_NOT_MONO) {
    // stereo (or multichannel) impulse response: downmix it ourselves
    std::string why;
    if (readWavMono(path, data.mRawAudio, data.mRawAudioSampleRate, why)) {
      haveData = true;
      m->ir = std::make_unique<::dsp::ImpulseResponse>(data, sampleRate_);
    } else {
      error = "Failed to load IR: " + why;
      delete m;
      return false;
    }
  } else if (m->ir->GetWavState() != ::dsp::wav::LoadReturnCode::SUCCESS) {
    error = "Failed to load IR: " + ::dsp::wav::GetMsgForLoadReturnCode(m->ir->GetWavState());
    delete m;
    return false;
  }

  if (room_.load()) {
    // Room mode: measure how loud the IR is for noise (on a second instance, so the live one stays
    // clean) and remember the gain that brings it back to the dry level. A reverb IR at its natural
    // level is far quieter than a cab IR, which AudioDSPTools scales for guitar cabinets.
    std::unique_ptr<::dsp::ImpulseResponse> cal = haveData ? std::make_unique<::dsp::ImpulseResponse>(data, sampleRate_)
                                                           : std::make_unique<::dsp::ImpulseResponse>(path.c_str(), sampleRate_);
    const int total = static_cast<int>(sampleRate_);
    std::vector<double> block(512);
    uint32_t seed = 12345u;
    double inSum = 0, outSum = 0;
    int counted = 0;
    for (int pos = 0; pos + 512 <= total; pos += 512) {
      for (auto& v : block) {
        seed = seed * 1664525u + 1013904223u;
        v = 0.1 * (static_cast<double>(seed >> 8) / 8388608.0 - 1.0);
      }
      std::vector<double> inCopy = block;
      double* in[1] = {block.data()};
      double** out = cal->Process(in, 1, 512);
      if (pos >= total / 2) {
        for (int i = 0; i < 512; ++i) { inSum += inCopy[static_cast<size_t>(i)] * inCopy[static_cast<size_t>(i)]; outSum += out[0][i] * out[0][i]; }
        counted += 512;
      }
    }
    if (counted > 0 && outSum > 1.0e-18) m->makeup = std::clamp(std::sqrt(inSum / outSum), 0.05, 40.0);
  }
  {
    std::lock_guard<std::mutex> lock(pathMutex_);
    path_ = path;
  }
  publish(m);
  return true;
}

void CabIr::clear()
{
  {
    std::lock_guard<std::mutex> lock(pathMutex_);
    path_.clear();
  }
  publish(new Ir());
}

std::string CabIr::path() const
{
  std::lock_guard<std::mutex> lock(pathMutex_);
  return path_;
}

void CabIr::process(double* buf, int n)
{
  if (Ir* p = pending_.exchange(nullptr)) {
    Ir* old = current_;
    current_ = p;
    if (old != nullptr) {
      for (auto& r : retired_) {
        Ir* expected = nullptr;
        if (r.compare_exchange_strong(expected, old)) break;
      }
    }
  }
  if (n <= 0 || current_ == nullptr || current_->ir == nullptr || !enabled_.load(std::memory_order_relaxed)) return;

  if (n > static_cast<int>(dry_.size())) return;
  const double inG = std::pow(10.0, inDb_.load(std::memory_order_relaxed) / 20.0);
  const double volG = std::pow(10.0, outDb_.load(std::memory_order_relaxed) / 20.0);
  const float mix = mix_.load(std::memory_order_relaxed);
  const bool blend = mix < 0.999f;
  const double wetG = room_.load(std::memory_order_relaxed) ? current_->makeup : std::pow(10.0, kIrTrimDb / 20.0);

  // gain in (ramped), dry copy for MIX
  const double inStep = (inG - inPrev_) / n;
  double g = inPrev_;
  for (int i = 0; i < n; ++i) { g += inStep; buf[i] *= g; }
  inPrev_ = inG;
  if (blend) std::copy(buf, buf + n, dry_.begin());

  double* in[1] = {buf};
  double** out = current_->ir->Process(in, 1, static_cast<size_t>(n));

  // LOW CUT / HIGH CUT on the IR output (designed only when the setting changed)
  const float lowHz = lowCut_.load(std::memory_order_relaxed), highHz = highCut_.load(std::memory_order_relaxed);
  const bool useHp = lowHz > 25.0f, useLp = highHz < 19000.0f;
  if (useHp && lowHz != hp_.appliedHz) { designFilter(hp_.b0, hp_.b1, hp_.b2, hp_.a1, hp_.a2, lowHz, sampleRate_, true); hp_.appliedHz = lowHz; }
  if (useLp && highHz != lp_.appliedHz) { designFilter(lp_.b0, lp_.b1, lp_.b2, lp_.a1, lp_.a2, highHz, sampleRate_, false); lp_.appliedHz = highHz; }

  for (int i = 0; i < n; ++i) {
    double w = out[0][i] * wetG;
    if (useHp) {
      const double y = hp_.b0 * w + hp_.z1;
      hp_.z1 = hp_.b1 * w - hp_.a1 * y + hp_.z2;
      hp_.z2 = hp_.b2 * w - hp_.a2 * y;
      w = y;
    }
    if (useLp) {
      const double y = lp_.b0 * w + lp_.z1;
      lp_.z1 = lp_.b1 * w - lp_.a1 * y + lp_.z2;
      lp_.z2 = lp_.b2 * w - lp_.a2 * y;
      w = y;
    }
    buf[i] = blend ? dry_[static_cast<size_t>(i)] * (1.0 - mix) + w * mix : w;
  }

  // VOL after the blend
  const double volStep = (volG - outPrev_) / n;
  g = outPrev_;
  for (int i = 0; i < n; ++i) { g += volStep; buf[i] *= g; }
  outPrev_ = volG;
}

}  // namespace t3k
