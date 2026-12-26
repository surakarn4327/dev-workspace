// Knob audit: every knob on the board is turned through the Session (the same path the UI uses), a test
// tone runs through the chain and the report says whether the knob really changes the sound as labelled.
#include <cmath>
#include <memory>
#include <vector>

#include "SelfTest.h"
#include "Session.h"
#include "engine/Chain.h"

namespace {

struct State {
  t3k::Chain chain;
  Session session{chain};
  juce::File log;
  juce::String report;
  int failures = 0;
  std::function<void(bool)> done;

  void finish()
  {
    report << (failures == 0 ? "\nALL KNOBS WORK\n" : "\n" + juce::String(failures) + " KNOB(S) NOT WORKING\n");
    log.replaceWithText(report);
    done(failures == 0);
  }
};

// A sine through the whole chain (as set up by the Session); returns the output level in dB rms.
double toneDb(t3k::Chain& chain, double freq, double amp)
{
  const double sr = 44100.0;
  chain.prepare(sr, 512);
  std::vector<float> buf(128);
  double sum = 0;
  long n = 0;
  for (int b = 0; b < 500; ++b) {
    for (int i = 0; i < 128; ++i) buf[static_cast<size_t>(i)] = static_cast<float>(amp * std::sin(2.0 * 3.14159265358979 * freq * (b * 128 + i) / sr));
    chain.processMono(buf.data(), 128);
    if (b >= 250)
      for (float v : buf) { sum += static_cast<double>(v) * v; ++n; }
  }
  return 10.0 * std::log10(sum / static_cast<double>(n) + 1e-20);
}

juce::String db(double v) { return (v >= 0 ? "+" : "") + juce::String(v, 1) + " dB"; }

struct Audit {
  std::shared_ptr<State> s;
  Session& se() { return s->session; }
  t3k::Chain& chain() { return s->chain; }

  // every block off, EQ and gate off: the chain is a plain wire
  void wire()
  {
    se().params() = Params();
    auto& p = se().params();
    p.gateOn = false;
    p.slotOn = {false, false, false, false, false, false};
    p.cabOn = false;
    p.eqOn = false;
    se().paramsChanged();
  }
  void only(int block)
  {
    wire();
    auto& p = se().params();
    if (block == kCab) p.cabOn = true;
    else p.slotOn[static_cast<size_t>(slotOfBlock(block))] = true;
    se().paramsChanged();
  }
  void line(bool ok, const juce::String& what, const juce::String& detail)
  {
    s->report << (ok ? "WORKS      " : "NOT WORKING") << "  " << what << "  -  " << detail << "\n";
    if (!ok) ++s->failures;
  }
  void level(const juce::String& name, double base, double hi, double lo, double expectSpan, double tol)
  {
    const double span = hi - lo;
    line(std::fabs(span - expectSpan) <= tol, name, "min " + db(lo - base) + ", max " + db(hi - base) + " (span " + juce::String(span, 1) + ", expected " + juce::String(expectSpan, 0) + ")");
  }

  void run()
  {
    auto& c = chain();
    wire();
    const double in = toneDb(c, 220.0, 0.1);  // reference: the tone through a plain wire
    s->report << "reference: 220 Hz tone, amplitude 0.1 = " << juce::String(in, 1) << " dB rms through a plain wire\n\n";

    s->report << "[MASTER panel]\n";
    {
      wire();
      se().params().inputDb = -12; se().paramsChanged(); const double lo = toneDb(c, 220.0, 0.005);
      se().params().inputDb = 0;   se().paramsChanged(); const double mid = toneDb(c, 220.0, 0.005);
      se().params().inputDb = 24;  se().paramsChanged(); const double hi = toneDb(c, 220.0, 0.005);
      level("INPUT  (-12..+24 dB)", mid, hi, lo, 36.0, 1.0);
      wire();
      se().params().masterDb = -24; se().paramsChanged(); const double mlo = toneDb(c, 220.0, 0.005);
      se().params().masterDb = 0;   se().paramsChanged(); const double mmid = toneDb(c, 220.0, 0.005);
      se().params().masterDb = 6;   se().paramsChanged(); const double mhi = toneDb(c, 220.0, 0.005);
      level("MASTER (-24..+6 dB)", mmid, mhi, mlo, 30.0, 1.0);
    }
    struct Band { const char* name; size_t idx; double f; double other; };
    for (const Band& b : {Band{"BASS", 0, 100.0, 2500.0}, Band{"MIDDLE", 1, 1000.0, 100.0}, Band{"TREBLE", 3, 8000.0, 100.0}}) {
      wire();
      se().params().eqOn = true;
      se().paramsChanged();
      const double base = toneDb(c, b.f, 0.1), baseOther = toneDb(c, b.other, 0.1);
      se().params().eq[b.idx] = 12.0f; se().paramsChanged();
      const double up = toneDb(c, b.f, 0.1) - base, upOther = toneDb(c, b.other, 0.1) - baseOther;
      se().params().eq[b.idx] = -12.0f; se().paramsChanged();
      const double dn = toneDb(c, b.f, 0.1) - base;
      line(up > 5.0 && dn < -5.0 && std::fabs(upOther) < 2.0, juce::String(b.name) + " (0..10, 5 = flat)",
           "at " + juce::String(b.f, 0) + " Hz: 10 gives " + db(up) + ", 0 gives " + db(dn) + "; leaks " + db(upOther) + " into " + juce::String(b.other, 0) + " Hz");
    }
    {
      wire();
      se().params().eqOn = false;
      se().params().eq = {12.0f, 12.0f, 12.0f, 12.0f};
      se().paramsChanged();
      const double a = toneDb(c, 100.0, 0.1);
      se().params().eqOn = true; se().paramsChanged();
      const double b = toneDb(c, 100.0, 0.1);
      line(b - a > 5.0, "MASTER footswitch (turns BASS/MIDDLE/TREBLE on and off)", "bass at max: off " + db(a) + ", on " + db(b));
    }
    {
      wire();
      const double r100 = toneDb(c, 100.0, 0.1), r8k = toneDb(c, 8000.0, 0.1), r1k = toneDb(c, 1000.0, 0.1);
      se().params().masterLow = 200.0f; se().paramsChanged();
      const double lo100 = toneDb(c, 100.0, 0.1) - r100, lo1k = toneDb(c, 1000.0, 0.1) - r1k;
      se().params().masterLow = 20.0f; se().params().masterHigh = 4000.0f; se().paramsChanged();
      const double hi8k = toneDb(c, 8000.0, 0.1) - r8k, hi1k = toneDb(c, 1000.0, 0.1) - r1k;
      line(lo100 < -6.0 && std::fabs(lo1k) < 1.0, "LOW CUT (20..500 Hz)", "set to 200 Hz: 100 Hz " + db(lo100) + ", 1 kHz " + db(lo1k));
      line(hi8k < -6.0 && std::fabs(hi1k) < 2.0, "HIGH CUT (2..20 kHz)", "set to 4 kHz: 8 kHz " + db(hi8k) + ", 1 kHz " + db(hi1k));
    }

    s->report << "\n[GATE]\n";
    {
      wire();
      se().params().gateOn = true; se().params().gateThr = -80.0f; se().paramsChanged();
      const double open = toneDb(c, 220.0, 0.005);
      se().params().gateThr = -40.0f; se().paramsChanged();
      const double shut = toneDb(c, 220.0, 0.005);
      se().params().gateOn = false; se().paramsChanged();
      const double off = toneDb(c, 220.0, 0.005);
      line(open - shut > 20.0, "THRESHOLD (-80..-20 dB)", "quiet tone: -80 passes at " + db(open) + ", -40 cuts it to " + db(shut));
      line(std::fabs(off - open) < 1.0, "GATE footswitch", "off lets the tone through (" + db(off) + " vs " + db(open) + ")");
    }

    struct Target { const char* name; int block; };
    for (const Target& t : {Target{"PEDAL 1 (NAM, drive)", kPedal1}, Target{"PEDAL 2 (IR, room)", kPedal2}, Target{"AMP (NAM)", kAmp},
                            Target{"CAB (IR)", kCab}, Target{"PEDAL 3 (NAM, effect)", kPedal3}}) {
      s->report << "\n[" << t.name << "]\n";
      const size_t pos = static_cast<size_t>(posOfBlock(t.block));
      only(t.block);
      const double wet = toneDb(c, 220.0, 0.1);  const double wetQuiet = toneDb(c, 220.0, 0.005);
      se().params().vol[pos] = -18.0f; se().paramsChanged(); const double v0 = toneDb(c, 220.0, 0.005);
      se().params().vol[pos] = 18.0f;  se().paramsChanged(); const double v10 = toneDb(c, 220.0, 0.005);
      se().params().vol[pos] = 0.0f;
      level("VOL (0..10, 5 = unity)", wetQuiet, v10, v0, 36.0, 1.5);
      se().params().mix[pos] = 0.0f;   se().paramsChanged(); const double m0 = toneDb(c, 220.0, 0.1);
      se().params().mix[pos] = 50.0f;  se().paramsChanged(); const double m5 = toneDb(c, 220.0, 0.1);
      se().params().mix[pos] = 100.0f; se().paramsChanged(); const double m10 = toneDb(c, 220.0, 0.1);
      line(std::fabs(m0 - in) < 0.7 && std::fabs(m10 - wet) < 0.3 && std::fabs(m5 - m0) > 0.3 && std::fabs(m5 - m10) > 0.3, "MIX (0..10)",
           "0 gives " + db(m0 - in) + " vs the dry tone, 5 gives " + db(m5 - in) + ", 10 gives " + db(m10 - in));
      wire();
      const double off = toneDb(c, 220.0, 0.1);
      line(std::fabs(off - in) < 0.5 && std::fabs(wet - in) > 0.3, "footswitch / LED", "off = " + db(off - in) + " vs dry, on = " + db(wet - in) + " vs dry");
    }
    s->report << "\n(DRIVE, TONE and per-pedal LOW/HIGH CUT no longer have knobs on the pedals, so they are not tested)\n";
  }
};

}  // namespace

void runKnobAudit(const juce::File& logFile, const juce::File& model, const juce::File& cab, std::function<void(bool)> done)
{
  auto s = std::make_shared<State>();
  s->log = logFile;
  s->done = std::move(done);
  s->chain.prepare(44100.0, 512);
  s->session.newPreset();
  s->session.assignFile(kPedal1, model);
  s->session.assignFile(kPedal2, cab);
  s->session.assignFile(kAmp, model);
  s->session.assignFile(kCab, cab);
  s->session.assignFile(kPedal3, model);
  juce::Timer::callAfterDelay(2500, [s] {
    s->session.setKnobSet(kPedal3, kKnobsEffect);
    s->report << "knob audit: every knob set through the Session, then a tone through the chain\n";
    s->report << "loaded: " << (s->chain.slot(0).hasModel() ? "pedal1 " : "") << (s->chain.slotIr(1).hasIr() ? "pedal2(IR) " : "")
              << (s->chain.slot(2).hasModel() ? "amp " : "") << (s->chain.cab().hasIr() ? "cab(IR) " : "") << (s->chain.slot(3).hasModel() ? "pedal3 " : "") << "\n\n";
    Audit a{s};
    a.run();
    s->finish();
  });
}

