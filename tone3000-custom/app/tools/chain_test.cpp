// Offline test of the full chain. Usage: chain_test model.nam cab.wav
// Loads the same model into all six NAM slots (worst case), runs 10 s of synthetic guitar
// through gate -> 5 pedals + amp -> cab -> EQ, and reports timing and sanity checks.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <string>
#include <vector>

#include "engine/Chain.h"

namespace {

std::vector<float> syntheticGuitar(double sr, double seconds)
{
  std::vector<float> x(static_cast<size_t>(sr * seconds), 0.0f);
  std::mt19937 rng(1);
  std::uniform_real_distribution<float> noise(-1.0f, 1.0f);
  const double f0 = 82.41;  // low E
  for (size_t i = 0; i < x.size(); ++i) {
    const double t = static_cast<double>(i) / sr;
    const double since = std::fmod(t, 2.0);  // a pluck every 2 s
    const double env = std::exp(-since * 2.2);
    double s = 0.0;
    for (int h = 1; h <= 8; ++h) s += std::sin(2.0 * 3.14159265358979 * f0 * h * t) / h;
    x[i] = static_cast<float>(0.25 * env * s) + 0.0003f * noise(rng);  // hiss around -70 dB
  }
  return x;
}

struct Result {
  double avg = 0, p99 = 0, max = 0, budget = 0;
  size_t late = 0, blocks = 0;
  bool finite = true;
  float peak = 0;
};

Result run(t3k::Chain& chain, const std::vector<float>& in, int block, double sr)
{
  std::vector<float> buf(static_cast<size_t>(block));
  std::vector<double> ms;
  Result r;
  r.budget = block / sr * 1000.0;
  for (size_t pos = 0; pos + static_cast<size_t>(block) <= in.size(); pos += static_cast<size_t>(block)) {
    for (int i = 0; i < block; ++i) buf[static_cast<size_t>(i)] = in[pos + static_cast<size_t>(i)];
    const auto a = std::chrono::steady_clock::now();
    chain.processMono(buf.data(), block);
    const double d = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - a).count();
    if (pos > static_cast<size_t>(block) * 200) ms.push_back(d);  // skip warm-up
    for (float v : buf) {
      if (!std::isfinite(v)) r.finite = false;
      r.peak = std::max(r.peak, std::fabs(v));
    }
  }
  std::sort(ms.begin(), ms.end());
  double sum = 0;
  for (double v : ms) sum += v;
  r.avg = sum / static_cast<double>(ms.size());
  r.p99 = ms[static_cast<size_t>(static_cast<double>(ms.size()) * 0.99)];
  r.max = ms.back();
  r.blocks = ms.size();
  for (double v : ms) if (v > r.budget) ++r.late;
  return r;
}

void print(const char* label, int block, const Result& r)
{
  std::printf("%-28s block %3d (%.2f ms budget): avg %.3f  p99 %.3f  max %.3f ms | load %5.1f%% | late %zu/%zu | peak %.3f %s\n",
              label, block, r.budget, r.avg, r.p99, r.max, r.avg / r.budget * 100.0, r.late, r.blocks, r.peak,
              r.finite ? "" : "NON-FINITE OUTPUT");
}

}  // namespace

int main(int argc, char** argv)
{
  if (argc < 3) {
    std::printf("usage: chain_test model.nam cab.wav\n");
    return 2;
  }
  const std::string model = argv[1], ir = argv[2];
  const double sr = 48000.0;
  const auto input = syntheticGuitar(sr, 12.0);
  std::string err;

  t3k::Chain chain;
  chain.prepare(sr, 512);
  chain.gate().setThresholdDb(-55.0f);
  chain.eq().setGainDb(0, 2.0f);
  chain.eq().setGainDb(1, -2.0f);
  chain.eq().setGainDb(2, 1.5f);
  chain.eq().setGainDb(3, 3.0f);
  if (!chain.cab().load(ir, err)) { std::printf("%s\n", err.c_str()); return 1; }

  // Amp only
  if (!chain.slot(t3k::Chain::kAmpSlot).load(model, err)) { std::printf("%s\n", err.c_str()); return 1; }
  for (int b : {128, 256}) print("amp + cab + gate + eq", b, run(chain, input, b, sr));

  // Worst case: all six slots busy
  for (int i = 0; i < t3k::Chain::kSlots; ++i)
    if (!chain.slot(i).load(model, err)) { std::printf("%s\n", err.c_str()); return 1; }
  for (int b : {64, 128, 256}) print("6 NAM slots + cab + eq", b, run(chain, input, b, sr));

  // Hot swap while processing: load a model between blocks and make sure nothing breaks.
  {
    std::vector<float> buf(128);
    bool finite = true;
    for (int i = 0; i < 2000; ++i) {
      for (size_t k = 0; k < 128; ++k) buf[k] = input[(static_cast<size_t>(i) * 128 + k) % input.size()];
      if (i % 400 == 100) chain.slot(i % t3k::Chain::kSlots).load(model, err);
      if (i % 400 == 300) chain.slot((i + 1) % t3k::Chain::kSlots).clear();
      chain.processMono(buf.data(), 128);
      for (float v : buf) if (!std::isfinite(v)) finite = false;
    }
    std::printf("hot swap during processing: %s\n", finite ? "ok (finite output)" : "FAILED");
  }

  // What does each knob really change? A pure tone goes through the chain; we report output level
  // and harmonic distortion (energy at 2f..9f relative to f) for each setting.
  {
    auto goertzel = [](const std::vector<float>& x, double f, double sr) {
      double re = 0, im = 0;
      for (size_t i = 0; i < x.size(); ++i) {
        const double a = 2.0 * 3.14159265358979 * f * static_cast<double>(i) / sr;
        re += x[i] * std::cos(a);
        im += x[i] * std::sin(a);
      }
      return 2.0 * std::sqrt(re * re + im * im) / static_cast<double>(x.size());
    };
    auto measure = [&](t3k::Chain& c, double freq, double amp, double* rmsDb, double* thdPct) {
      c.prepare(sr, 512);
      std::vector<float> out;
      const int blocks = static_cast<int>(sr * 2.0) / 128;
      std::vector<float> buf(128);
      for (int b = 0; b < blocks; ++b) {
        for (int i = 0; i < 128; ++i) buf[static_cast<size_t>(i)] = static_cast<float>(amp * std::sin(2.0 * 3.14159265358979 * freq * (b * 128 + i) / sr));
        c.processMono(buf.data(), 128);
        if (b >= blocks / 2) out.insert(out.end(), buf.begin(), buf.end());
      }
      double s = 0;
      for (float v : out) s += static_cast<double>(v) * v;
      *rmsDb = 10.0 * std::log10(s / static_cast<double>(out.size()) + 1e-20);
      const double fund = goertzel(out, freq, sr);
      double harm = 0;
      for (int h = 2; h <= 9; ++h) { const double a = goertzel(out, freq * h, sr); harm += a * a; }
      *thdPct = 100.0 * std::sqrt(harm) / std::max(fund, 1e-12);
    };
    auto fresh = [&](t3k::Chain& c) {
      c.prepare(sr, 512);
      c.gate().setEnabled(false);
      c.eq().setEnabled(false);
    };
    std::printf("\n--- what the knobs really do (220 Hz tone, amplitude 0.15) ---\n");
    {
      t3k::Chain c;
      fresh(c);
      c.slot(t3k::Chain::kAmpSlot).load(model, err);
      std::printf("NAM slot, IN knob (OUT 0 dB):\n");
      for (float in : {-12.0f, -6.0f, 0.0f, 6.0f, 12.0f}) {
        c.slot(t3k::Chain::kAmpSlot).setInputGainDb(in);
        double rms, thd;
        measure(c, 220.0, 0.15, &rms, &thd);
        std::printf("   IN %+5.0f dB -> output %6.1f dB rms, harmonic distortion %5.1f %%\n", in, rms, thd);
      }
      c.slot(t3k::Chain::kAmpSlot).setInputGainDb(0.0f);
      std::printf("NAM slot, OUT knob (IN 0 dB):\n");
      for (float o : {-12.0f, 0.0f, 12.0f}) {
        c.slot(t3k::Chain::kAmpSlot).setOutputGainDb(o);
        double rms, thd;
        measure(c, 220.0, 0.15, &rms, &thd);
        std::printf("   OUT %+5.0f dB -> output %6.1f dB rms, harmonic distortion %5.1f %%\n", o, rms, thd);
      }
    }
    {
      t3k::Chain c;
      fresh(c);
      c.slotIr(3).load(ir, err);
      std::printf("IR in a pedal slot, IN / OUT knobs:\n");
      for (float g : {-12.0f, 0.0f, 12.0f}) {
        c.slotIr(3).setInputGainDb(g);
        c.slotIr(3).setOutputGainDb(0.0f);
        double rms, thd;
        measure(c, 220.0, 0.15, &rms, &thd);
        std::printf("   IN  %+5.0f dB -> output %6.1f dB rms (linear: no distortion added, %4.1f %%)\n", g, rms, thd);
      }
    }
    {
      // NAM TONE: tilt around 1 kHz — low tone should drop, high tone should rise, 1 kHz stays
      t3k::Chain c;
      fresh(c);
      c.slot(t3k::Chain::kAmpSlot).load(model, err);
      std::printf("NAM TONE (relative to TONE 0, per test frequency):\n");
      for (double f : {200.0, 1000.0, 4000.0}) {
        double base = 0;
        for (float t : {0.0f, -1.0f, 1.0f}) {
          c.slot(t3k::Chain::kAmpSlot).setTone(t);
          double rms, thd;
          measure(c, f, 0.02, &rms, &thd);
          if (t == 0.0f) base = rms;
          std::printf("   %5.0f Hz  TONE %+4.1f -> %+5.1f dB\n", f, t, rms - base);
        }
      }
      c.slot(t3k::Chain::kAmpSlot).setTone(0.0f);
      // NAM MIX: 0 = dry (the input itself, so level = input level), 1 = model only
      std::printf("NAM MIX (220 Hz, amplitude 0.15 = -19.5 dB rms):\n");
      for (float m : {0.0f, 0.5f, 1.0f}) {
        c.slot(t3k::Chain::kAmpSlot).setMix(m);
        double rms, thd;
        measure(c, 220.0, 0.15, &rms, &thd);
        std::printf("   MIX %3.0f %% -> output %6.1f dB rms\n", m * 100.0f, rms);
      }
      c.slot(t3k::Chain::kAmpSlot).setMix(1.0f);
      std::printf("NAM LOW CUT / HIGH CUT (level change vs off):\n");
      struct Cs { const char* name; double f; float lo, hi; };
      for (const Cs& k : {Cs{"LOW CUT 200 Hz", 100.0, 200.0f, 20000.0f}, Cs{"LOW CUT 200 Hz", 1000.0, 200.0f, 20000.0f},
                          Cs{"HIGH CUT 4 kHz", 1000.0, 20.0f, 4000.0f}, Cs{"HIGH CUT 4 kHz", 8000.0, 20.0f, 4000.0f}}) {
        double off, on, thd;
        c.slot(t3k::Chain::kAmpSlot).setLowCutHz(20.0f); c.slot(t3k::Chain::kAmpSlot).setHighCutHz(20000.0f);
        measure(c, k.f, 0.02, &off, &thd);
        c.slot(t3k::Chain::kAmpSlot).setLowCutHz(k.lo); c.slot(t3k::Chain::kAmpSlot).setHighCutHz(k.hi);
        measure(c, k.f, 0.02, &on, &thd);
        std::printf("   %s at %5.0f Hz -> %+5.1f dB\n", k.name, k.f, on - off);
      }
      c.slot(t3k::Chain::kAmpSlot).setLowCutHz(20.0f); c.slot(t3k::Chain::kAmpSlot).setHighCutHz(20000.0f);
    }
    {
      // IR cab LOW CUT / HIGH CUT
      t3k::Chain c;
      fresh(c);
      c.cab().load(ir, err);
      std::printf("IR cab LOW CUT / HIGH CUT (level change vs off):\n");
      struct Case { const char* name; double f; float lo, hi; };
      for (const Case& k : {Case{"LOW CUT 200 Hz", 100.0, 200.0f, 20000.0f}, Case{"LOW CUT 200 Hz", 1000.0, 200.0f, 20000.0f},
                            Case{"HIGH CUT 4 kHz", 1000.0, 20.0f, 4000.0f}, Case{"HIGH CUT 4 kHz", 8000.0, 20.0f, 4000.0f}}) {
        double off, on, thd;
        c.cab().setLowCutHz(20.0f); c.cab().setHighCutHz(20000.0f);
        measure(c, k.f, 0.1, &off, &thd);
        c.cab().setLowCutHz(k.lo); c.cab().setHighCutHz(k.hi);
        measure(c, k.f, 0.1, &on, &thd);
        std::printf("   %s at %5.0f Hz -> %+5.1f dB\n", k.name, k.f, on - off);
      }
    }
    {
      // IR in room mode: MIX 0 = dry, 100 = wet, and the wet level is calibrated to the dry level
      t3k::Chain c;
      fresh(c);
      c.slotIr(3).setRoomMode(true);
      c.slotIr(3).load(ir, err);
      std::printf("IR room MIX (noise-calibrated: wet should sit near dry, 220 Hz tone 0.15):\n");
      for (float m : {0.0f, 0.5f, 1.0f}) {
        c.slotIr(3).setMix(m);
        double rms, thd;
        measure(c, 220.0, 0.15, &rms, &thd);
        std::printf("   MIX %3.0f %% -> output %6.1f dB rms\n", m * 100.0f, rms);
      }
      // same with broadband noise (what the calibration uses): wet and dry should be close
      std::printf("IR room MIX with white noise (rms 0.1):\n");
      unsigned seed = 12345;
      for (float m : {0.0f, 1.0f}) {
        c.slotIr(3).setMix(m);
        c.prepare(sr, 512);
        double s = 0;
        long n = 0;
        std::vector<float> buf(128);
        for (int b = 0; b < 750; ++b) {
          for (auto& v : buf) { seed = seed * 1664525u + 1013904223u; v = 0.1f * 1.732f * (static_cast<float>(seed >> 8) / 8388608.0f - 1.0f); }
          c.processMono(buf.data(), 128);
          if (b >= 375) for (float v : buf) { s += static_cast<double>(v) * v; ++n; }
        }
        std::printf("   MIX %3.0f %% -> output %6.1f dB rms (input -20.0)\n", m * 100.0f, 10.0 * std::log10(s / static_cast<double>(n) + 1e-20));
      }
    }
    {
      t3k::Chain c;
      fresh(c);
      c.gate().setEnabled(true);
      std::printf("Gate THRESHOLD with a quiet tone (-46 dBFS peak):\n");
      for (float t : {-80.0f, -60.0f, -40.0f}) {
        c.gate().setThresholdDb(t);
        double rms, thd;
        measure(c, 220.0, 0.005, &rms, &thd);
        std::printf("   threshold %+5.0f dB -> output %6.1f dB rms\n", t, rms);
      }
    }
    {
      t3k::Chain c;
      fresh(c);
      c.eq().setEnabled(true);
      std::printf("EQ low band (100 Hz) with a 100 Hz tone:\n");
      for (float g : {-12.0f, 0.0f, 12.0f}) {
        c.eq().setGainDb(0, g);
        double rms, thd;
        measure(c, 100.0, 0.1, &rms, &thd);
        std::printf("   100 Hz band %+5.0f dB -> output %6.1f dB rms\n", g, rms);
      }
    }
    {
      t3k::Chain c;
      fresh(c);
      std::printf("MASTER LOW CUT 200 Hz / HIGH CUT 4 kHz (level change vs off):\n");
      for (double f : {100.0, 1000.0, 8000.0}) {
        double off, on, thd;
        c.masterCut().setLowCutHz(20.0f); c.masterCut().setHighCutHz(20000.0f);
        measure(c, f, 0.1, &off, &thd);
        c.masterCut().setLowCutHz(200.0f); c.masterCut().setHighCutHz(4000.0f);
        measure(c, f, 0.1, &on, &thd);
        std::printf("   %5.0f Hz -> %+5.1f dB\n", f, on - off);
      }
    }
    std::printf("---\n\n");
  }

  // Device at 44.1 kHz (the user's ASIO4ALL): the core must still run at 48 kHz via the resampler.
  {
    const double dsr = 44100.0;
    t3k::Chain c2;
    c2.prepare(dsr, 512);
    c2.gate().setEnabled(false);

    // 1) Pitch and level: a 1 kHz sine must come out at 1 kHz and about the same level.
    {
      const int total = static_cast<int>(dsr * 3.0);
      std::vector<float> sine(static_cast<size_t>(total));
      for (int i = 0; i < total; ++i) sine[static_cast<size_t>(i)] = 0.1f * static_cast<float>(std::sin(2.0 * 3.14159265358979 * 1000.0 * i / dsr));
      std::vector<float> out = sine;
      for (int pos = 0; pos + 128 <= total; pos += 128) c2.processMono(out.data() + pos, 128);
      int crossings = 0;
      double rmsIn = 0, rmsOut = 0;
      const int from = total - static_cast<int>(dsr);  // last second
      for (int i = from + 1; i < total; ++i) {
        if (out[static_cast<size_t>(i - 1)] < 0.0f && out[static_cast<size_t>(i)] >= 0.0f) ++crossings;
        rmsIn += static_cast<double>(sine[static_cast<size_t>(i)]) * sine[static_cast<size_t>(i)];
        rmsOut += static_cast<double>(out[static_cast<size_t>(i)]) * out[static_cast<size_t>(i)];
      }
      const double gainDb = 10.0 * std::log10(rmsOut / rmsIn);
      std::printf("44.1 kHz device, empty chain, 1 kHz sine: %d crossings/s (expect 1000), level change %.2f dB, resampler latency %.2f ms\n",
                  crossings, gainDb, c2.resampleLatencyMs());
    }

    // 2) Worst case at 44.1 kHz: six NAM slots + cab + eq
    c2.gate().setEnabled(true);
    c2.cab().load(ir, err);
    for (int i = 0; i < t3k::Chain::kSlots; ++i) c2.slot(i).load(model, err);
    std::printf("44.1 kHz device: amp slot rateMismatch = %s (expect false now)\n",
                c2.slot(t3k::Chain::kAmpSlot).rateMismatch() ? "true" : "false");
    const auto input441 = syntheticGuitar(dsr, 12.0);
    for (int b : {128, 256}) print("44.1k: 6 NAM + cab + eq", b, run(c2, input441, b, dsr));
  }
  return 0;
}
