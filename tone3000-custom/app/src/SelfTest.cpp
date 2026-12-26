#include "SelfTest.h"

#include <cmath>
#include <map>
#include <memory>
#include <vector>

#include "Session.h"
#include "engine/Chain.h"
#include "t3k/Client.h"
#include "t3k/T3KConfig.h"

namespace {

struct State {
  t3k::Chain chain;
  Session session{chain};
  juce::File log, model, cab;
  juce::String report;
  int failures = 0;
  std::function<void(bool)> done;

  void check(bool ok, const juce::String& what)
  {
    report << (ok ? "PASS  " : "FAIL  ") << what << "\n";
    if (!ok) ++failures;
  }

  void finish()
  {
    report << (failures == 0 ? "\nALL PASSED\n" : "\n" + juce::String(failures) + " FAILED\n");
    log.replaceWithText(report);
    done(failures == 0);
  }
};

// Runs the chain over synthetic guitar and reports whether the output is finite and non-silent.
struct Audio {
  bool finite = true;
  double rms = 0.0, inRms = 0.0;
};

Audio runAudio(t3k::Chain& chain)
{
  const double sr = 44100.0;
  chain.prepare(sr, 512);
  Audio a;
  std::vector<float> in(128), out(128);
  double sumIn = 0, sumOut = 0;
  int count = 0;
  for (int blk = 0; blk < 600; ++blk) {
    for (int i = 0; i < 128; ++i) {
      const double t = (blk * 128 + i) / sr;
      float v = 0.0f;
      for (int h = 1; h <= 6; ++h) v += static_cast<float>(std::sin(2.0 * 3.14159265358979 * 110.0 * h * t) / h);
      in[static_cast<size_t>(i)] = 0.2f * v;
    }
    out = in;
    chain.processMono(out.data(), 128);
    if (blk >= 200)
      for (int i = 0; i < 128; ++i) {
        if (!std::isfinite(out[static_cast<size_t>(i)])) a.finite = false;
        sumIn += static_cast<double>(in[static_cast<size_t>(i)]) * in[static_cast<size_t>(i)];
        sumOut += static_cast<double>(out[static_cast<size_t>(i)]) * out[static_cast<size_t>(i)];
        ++count;
      }
  }
  a.rms = std::sqrt(sumOut / count);
  a.inRms = std::sqrt(sumIn / count);
  return a;
}

}  // namespace

namespace {

// Small async sequencer: each step calls `next` when it has finished.
using Next = std::function<void()>;
using Step = std::function<void(Next)>;

void runSteps(std::shared_ptr<std::vector<Step>> steps, size_t i, Next finished)
{
  if (i >= steps->size()) {
    finished();
    return;
  }
  (*steps)[i]([steps, i, finished] { runSteps(steps, i + 1, finished); });
}

// Polls `cond` every 150 ms until it holds or `timeoutMs` passes, then calls `then(ok)`.
void waitFor(std::function<bool()> cond, int timeoutMs, std::function<void(bool)> then)
{
  auto poll = std::make_shared<std::function<void(int)>>();
  *poll = [cond, then, poll](int left) {
    if (cond()) { then(true); return; }
    if (left <= 0) { then(false); return; }
    juce::Timer::callAfterDelay(150, [poll, left] { (*poll)(left - 150); });
  };
  (*poll)(timeoutMs);
}

}  // namespace

void runFormatProbe(const juce::File& logFile, std::function<void(bool)> done)
{
  auto s = std::make_shared<State>();
  s->log = logFile;
  s->done = std::move(done);
  if (!t3k::client().isConnected()) {
    s->check(false, "connected to TONE3000");
    s->finish();
    return;
  }
  struct Probe { juce::String label, format; int arch; juce::StringArray gears; };
  auto probes = std::make_shared<std::vector<Probe>>(std::vector<Probe>{
      {"no format, no architecture", "", 0, {}},
      {"no format, architecture=2", "", 2, {}},
      {"format=nam_ir", "nam_ir", 0, {}},
      {"format=nam,ir", "nam,ir", 0, {}},
      {"format=nam architecture=2", "nam", 2, {}},
      {"format=ir", "ir", 0, {}},
      {"format=ir architecture=2", "ir", 2, {}},
      {"gears=space, no format", "", 0, {t3k::gear::space}},
      {"gears=space format=ir", "ir", 0, {t3k::gear::space}}});
  auto step = std::make_shared<std::function<void(size_t)>>();
  *step = [s, probes, step](size_t i) {
    if (i >= probes->size()) { s->finish(); return; }
    const Probe pr = (*probes)[i];
    t3k::SearchTonesParams p;
    p.format = pr.format;
    p.gears = pr.gears;
    p.pageSize = 24;
    p.sort = t3k::tonesSort::bestMatch;
    if (pr.arch > 0) p.architecture = pr.arch;
    t3k::client().searchTones(p, [s, pr, i, step](t3k::Result<t3k::Page<t3k::Tone>> r) {
      if (!r.ok()) {
        s->report << "INFO  " << pr.label << ": error " << r.error.userMessage("Search") << "\n";
      } else {
        std::map<juce::String, int> hist;
        for (auto& t : r->data) ++hist[t.format.isEmpty() ? "?" : t.format];
        juce::String h;
        for (auto& kv : hist) h << kv.first << "=" << kv.second << " ";
        s->report << "INFO  " << pr.label << ": total " << r->total << ", page of " << r->data.size() << " -> " << h << "\n";
      }
      (*step)(i + 1);
    });
  };
  (*step)(0);
}

void runApiTest(const juce::File& logFile, std::function<void(bool)> done)
{
  auto s = std::make_shared<State>();
  s->log = logFile;
  s->done = std::move(done);
  s->chain.prepare(44100.0, 512);
  s->session.newPreset();

  if (!t3k::client().isConnected()) {
    s->check(false, "connected to TONE3000 (open the app and press Connect first)");
    s->finish();
    return;
  }
  s->check(true, "connected with the stored tokens");

  auto steps = std::make_shared<std::vector<Step>>();

  // Search -> first tone -> models -> assign to a block -> wait until it is in the chain.
  auto addPick = [s, steps](const juce::String& label, int block, const juce::String& query, const juce::String& format, juce::StringArray gears,
                            std::function<bool()> loaded) {
    steps->push_back([=](Next next) {
      t3k::SearchTonesParams p;
      p.query = query;
      p.format = format;
      p.gears = gears;
      p.pageSize = 5;
      p.sort = t3k::tonesSort::bestMatch;
      if (format == "nam") p.architecture = t3k::config::demoArchitecture;
      t3k::client().searchTones(p, [=](t3k::Result<t3k::Page<t3k::Tone>> r) {
        if (!r.ok() || r->data.isEmpty()) {
          s->check(false, label + ": search returned tones (" + (r.ok() ? juce::String("none") : r.error.userMessage("Search")) + ")");
          next();
          return;
        }
        const t3k::Tone tone = r->data[0];
        s->check(true, label + ": search found \"" + tone.title + "\" by " + tone.user.creatorName() + " (" + juce::String(r->total) + " results)");
        t3k::client().listModels(tone.id, [=](t3k::Result<juce::Array<t3k::Model>> m) {
          if (!m.ok() || m->isEmpty()) {
            s->check(false, label + ": tone has models (" + (m.ok() ? juce::String("none") : m.error.userMessage("Models")) + ")");
            next();
            return;
          }
          s->check(true, label + ": tone has " + juce::String(m->size()) + " model(s), using \"" + (*m)[0].name + "\"");
          s->session.assignModel(block, tone, (*m)[0]);
          waitFor(loaded, 45000, [=](bool ok) {
            s->check(ok, label + ": downloaded and loaded into the chain" + (ok ? "" : " (" + s->session.status() + ")"));
            next();
          });
        }, format != "ir");
      });
    });
  };

  addPick("amp", kAmp, "marshall", "nam", {t3k::gear::amp, t3k::gear::ampCab}, [s] { return s->chain.slot(2).hasModel(); });
  addPick("cab (IR)", kCab, "celestion", "ir", {t3k::gear::cab}, [s] { return s->chain.cab().hasIr(); });
  addPick("pedal 1", kPedal1, "overdrive", "nam", {t3k::gear::pedal}, [s] { return s->chain.slot(0).hasModel(); });
  addPick("pedal 3 (IR)", kPedal3, "plate", "ir", {}, [s] { return s->chain.slotIr(3).hasIr() && !s->chain.slot(3).hasModel(); });

  steps->push_back([s](Next next) {
    t3k::ListLibraryParams p;
    p.pageSize = 10;
    t3k::client().listFavoritedTones(p, [s, next](t3k::Result<t3k::Page<t3k::Tone>> r) {
      s->check(r.ok(), "favourites list readable" + (r.ok() ? " (" + juce::String(r->total) + " favourites)" : " (" + r.error.userMessage("Favourites") + ")"));
      next();
    });
  });

  steps->push_back([s](Next next) {
    const Audio a = runAudio(s->chain);
    s->check(a.finite && a.rms > 0.005 && std::fabs(a.rms - a.inRms) > 0.002,
             "audio through downloaded amp + IR + pedal (in " + juce::String(a.inRms, 3) + ", out " + juce::String(a.rms, 3) + ")");
    next();
  });

  steps->push_back([s](Next next) {
    s->check(s->session.savePresetAs("apitest preset"), "preset with downloaded sounds saved");
    s->session.newPreset();
    juce::Timer::callAfterDelay(300, [s, next] {
      s->check(s->session.loadPreset("apitest preset"), "preset loaded back");
      waitFor([s] { return s->chain.slot(2).hasModel() && s->chain.cab().hasIr() && s->chain.slot(0).hasModel() && s->chain.slotIr(3).hasIr(); }, 20000, [s, next](bool ok) {
        s->check(ok, "all four sounds reloaded from the cache (no new download needed)");
        s->session.deleteCurrentPreset();
        next();
      });
    });
  });

  runSteps(steps, 0, [s] { s->finish(); });
}

void runSelfTest(const juce::File& logFile, const juce::File& model, const juce::File& cab, std::function<void(bool)> done)
{
  auto s = std::make_shared<State>();
  s->log = logFile;
  s->model = model;
  s->cab = cab;
  s->done = std::move(done);
  s->chain.prepare(44100.0, 512);

  // --- step 1: assign local files, edit two scenes, save ---------------------------------------
  s->session.newPreset();
  s->session.assignFile(kAmp, model);
  s->session.assignFile(kPedal1, model);
  s->session.assignFile(kCab, cab);
  s->session.assignFile(kPedal3, cab);  // an impulse response in a pedal slot (every position takes NAM or IR)

  juce::Timer::callAfterDelay(1500, [s] {
    auto& se = s->session;
    s->check(s->chain.slotIr(3).hasIr() && !s->chain.slot(3).hasModel(), "an IR can sit in a pedal slot (pedal 3)");
    s->check(s->chain.slot(2).hasModel(), "amp model loaded into the chain");
    s->check(s->chain.slot(0).hasModel(), "pedal 1 model loaded into the chain");
    s->check(s->chain.cab().hasIr(), "cab IR loaded into the chain");
    s->check(!se.ref(kAmp).empty() && se.ref(kAmp).isLocalFile, "amp reference stored in the preset");

    se.params().drive[2] = 3.0f;
    se.params().eq[0] = 2.0f;
    se.paramsChanged();
    se.renameScene(0, "Rhythm");
    se.selectScene(1);
    s->check(se.params().drive[2] == 3.0f, "scene 2 starts as a copy of scene 1");
    se.params().slotOn[0] = false;
    se.params().eq[0] = -4.0f;
    se.paramsChanged();
    se.renameScene(1, "Lead");
    s->check(se.savePresetAs("selftest preset"), "preset saved to disk");
    s->check(se.presetNames().contains("selftest preset"), "preset appears in the preset list");
    {
      bool found = false, shapeOk = false;
      for (auto& info : se.presetInfos())
        if (info.name == "selftest preset") {
          found = true;
          shapeOk = !info.on[1] && info.on[3] && info.on[4] && info.on[5];  // pedal 1 off in the saved scene; amp, cab, pedal 3 (IR) active
        }
      s->check(found && shapeOk, "preset list shows which blocks are active (nine dots)");
    }
    s->check(se.duplicateCurrent() && se.presetNames().contains("selftest preset copy") && se.presetName() == "selftest preset copy", "duplicate makes a copy and switches to it");
    se.savePresetAs("selftest preset");  // back to the original name for the reload test below

    // --- step 2: wipe, reload, compare --------------------------------------------------------
    se.newPreset();
    s->check(se.ref(kAmp).empty() && se.ref(kCab).empty() && !s->chain.slot(2).hasModel() && !s->chain.cab().hasIr(), "new preset starts empty (refs and chain)");
    juce::Timer::callAfterDelay(300, [s] {
      auto& se2 = s->session;
      s->check(se2.loadPreset("selftest preset"), "preset loaded back");
      juce::Timer::callAfterDelay(1500, [s] {
        auto& se3 = s->session;
        s->check(se3.activeScene() == 1, "active scene restored (scene 2)");
        s->check(!se3.ref(kAmp).empty() && !se3.ref(kPedal1).empty() && !se3.ref(kCab).empty(), "model references restored");
        s->check(s->chain.slot(2).hasModel() && s->chain.slot(0).hasModel() && s->chain.cab().hasIr(), "models reloaded into the chain from the preset");
        s->check(se3.sceneName(0) == "Rhythm" && se3.sceneName(1) == "Lead", "scene names restored");
        s->check(s->chain.slotIr(3).hasIr() && se3.ref(kPedal3).format == "ir", "the IR in the pedal slot survives save and reload");
        s->check(se3.params().slotOn[0] == false && se3.params().eq[0] == -4.0f, "scene 2 values restored");
        se3.selectScene(0);
        s->check(se3.params().slotOn[0] == true && se3.params().eq[0] == 2.0f && se3.params().drive[2] == 3.0f, "scene 1 values restored");

        // --- step 3: audio through the loaded chain at 44.1 kHz ---------------------------------
        const Audio a = runAudio(s->chain);
        s->check(a.finite, "audio output is finite");
        s->check(a.rms > 0.005, "audio output is not silent (rms " + juce::String(a.rms, 3) + ")");
        s->check(std::fabs(a.rms - a.inRms) > 0.002, "audio is actually processed (in " + juce::String(a.inRms, 3) + ", out " + juce::String(a.rms, 3) + ")");

        se3.deleteCurrentPreset();
        Session::presetsDirectory().getChildFile("selftest preset copy.json").deleteFile();
        s->check(!se3.presetNames().contains("selftest preset") && !se3.presetNames().contains("selftest preset copy"), "test presets deleted");
        s->finish();
      });
    });
  });
}
