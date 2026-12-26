#include "Session.h"

#include <algorithm>

#include "t3k/Client.h"
#include "t3k/T3KConfig.h"

const char* blockTitle(int b)
{
  static const char* t[kBlockCount] = {"Gate", "Pedal 1", "Pedal 2", "Amp", "Cab", "Pedal 3", "Pedal 4", "Pedal 5", "EQ"};
  return t[b];
}

namespace {

template <typename Arr>
juce::var floatsToVar(const Arr& a)
{
  juce::Array<juce::var> out;
  for (auto v : a) out.add(static_cast<double>(v));
  return out;
}

template <typename Arr>
void varToFloats(const juce::var& v, Arr& dst)
{
  if (auto* a = v.getArray())
    for (int i = 0; i < a->size() && i < static_cast<int>(dst.size()); ++i) dst[static_cast<size_t>(i)] = static_cast<float>(static_cast<double>((*a)[i]));
}

juce::var boolsToVar(const std::array<bool, 6>& a)
{
  juce::Array<juce::var> out;
  for (bool v : a) out.add(v);
  return out;
}

void varToBools(const juce::var& v, std::array<bool, 6>& dst)
{
  if (auto* a = v.getArray())
    for (int i = 0; i < a->size() && i < 6; ++i) dst[static_cast<size_t>(i)] = static_cast<bool>((*a)[i]);
}

}  // namespace

// ---------------------------------------------------------------------------
// Serialisation
// ---------------------------------------------------------------------------

juce::var ToneRef::toVar() const
{
  auto* o = new juce::DynamicObject();
  o->setProperty("toneId", toneId);
  o->setProperty("modelId", modelId);
  o->setProperty("title", title);
  o->setProperty("creator", creator);
  o->setProperty("license", license);
  o->setProperty("format", format);
  o->setProperty("gear", gear);
  o->setProperty("modelName", modelName);
  o->setProperty("file", fileName);
  o->setProperty("local", isLocalFile);
  o->setProperty("knobs", knobs);
  return juce::var(o);
}

int ToneRef::classify(const juce::String& format, const juce::String& gear, const juce::String& title, const juce::StringArray& tags, bool atCab)
{
  static const char* words[] = {"delay", "echo", "reverb", "verb", "chorus", "flanger", "phaser", "tremolo", "vibrato", "rotary", "modulation", "shimmer", "plate", "spring", "hall", "room"};
  const juce::String hay = (title + " " + tags.joinIntoString(" ")).toLowerCase();
  bool effectWord = gear == "space" || gear == "outboard";
  // whole words only ("Marshall" must not match "hall"); a plural 's'/'es' or "-er/-ing" tail is fine
  const auto tokens = juce::StringArray::fromTokens(hay.retainCharacters("abcdefghijklmnopqrstuvwxyz0123456789 -_/"), " -_/", "");
  for (const auto& t : tokens)
    for (auto* w : words) {
      const juce::String ww(w);
      if (t == ww || t == ww + "s" || t == ww + "es" || t == ww + "ing" || t == ww + "er") effectWord = true;
    }
  if (format == "ir") {
    if (gear == "cab") return kKnobsCab;
    if (effectWord) return kKnobsRoom;
    return atCab ? kKnobsCab : kKnobsRoom;
  }
  if (effectWord) return kKnobsEffect;
  return atCab ? kKnobsNamCut : kKnobsDirt;
}

ToneRef ToneRef::fromVar(const juce::var& v)
{
  ToneRef r;
  r.toneId = static_cast<int>(v.getProperty("toneId", 0));
  r.modelId = static_cast<int>(v.getProperty("modelId", 0));
  r.title = v.getProperty("title", {}).toString();
  r.creator = v.getProperty("creator", {}).toString();
  r.license = v.getProperty("license", {}).toString();
  r.format = v.getProperty("format", {}).toString();
  r.gear = v.getProperty("gear", {}).toString();
  r.modelName = v.getProperty("modelName", {}).toString();
  r.fileName = v.getProperty("file", {}).toString();
  r.isLocalFile = static_cast<bool>(v.getProperty("local", false));
  if (v.hasProperty("knobs")) r.knobs = juce::jlimit(0, 5, static_cast<int>(v.getProperty("knobs", 0)));
  else if (r.fileName.isNotEmpty()) r.knobs = classify(r.format, r.gear, r.title, {}, false);  // presets saved before knob sets existed
  return r;
}

juce::var Params::toVar() const
{
  auto* o = new juce::DynamicObject();
  o->setProperty("gateOn", gateOn);
  o->setProperty("gateThr", static_cast<double>(gateThr));
  o->setProperty("slotOn", boolsToVar(slotOn));
  o->setProperty("drive", floatsToVar(drive));
  o->setProperty("vol", floatsToVar(vol));
  o->setProperty("tone", floatsToVar(tone));
  o->setProperty("mix", floatsToVar(mix));
  o->setProperty("lowCut", floatsToVar(lowCut));
  o->setProperty("highCut", floatsToVar(highCut));
  o->setProperty("cabOn", cabOn);
  o->setProperty("eqOn", eqOn);
  o->setProperty("eq", floatsToVar(eq));
  o->setProperty("inputDb", static_cast<double>(inputDb));
  o->setProperty("masterDb", static_cast<double>(masterDb));
  o->setProperty("masterLow", static_cast<double>(masterLow));
  o->setProperty("masterHigh", static_cast<double>(masterHigh));
  return juce::var(o);
}

Params Params::fromVar(const juce::var& v)
{
  Params p;
  p.gateOn = static_cast<bool>(v.getProperty("gateOn", true));
  p.gateThr = static_cast<float>(static_cast<double>(v.getProperty("gateThr", -60.0)));
  varToBools(v.getProperty("slotOn", {}), p.slotOn);
  // presets saved before the knob sets stored "in" / "out": they become DRIVE / VOL
  varToFloats(v.getProperty("in", {}), p.drive);
  varToFloats(v.getProperty("out", {}), p.vol);
  varToFloats(v.getProperty("drive", {}), p.drive);
  varToFloats(v.getProperty("vol", {}), p.vol);
  varToFloats(v.getProperty("tone", {}), p.tone);
  varToFloats(v.getProperty("mix", {}), p.mix);
  varToFloats(v.getProperty("lowCut", {}), p.lowCut);
  varToFloats(v.getProperty("highCut", {}), p.highCut);
  p.cabOn = static_cast<bool>(v.getProperty("cabOn", true));
  p.eqOn = static_cast<bool>(v.getProperty("eqOn", true));
  varToFloats(v.getProperty("eq", {}), p.eq);
  p.inputDb = static_cast<float>(static_cast<double>(v.getProperty("inputDb", 0.0)));
  p.masterDb = static_cast<float>(static_cast<double>(v.getProperty("masterDb", 0.0)));
  p.masterLow = static_cast<float>(static_cast<double>(v.getProperty("masterLow", 20.0)));
  p.masterHigh = static_cast<float>(static_cast<double>(v.getProperty("masterHigh", 20000.0)));
  return p;
}

juce::var PresetData::toVar() const
{
  auto* o = new juce::DynamicObject();
  o->setProperty("version", 1);
  o->setProperty("name", name);
  o->setProperty("activeScene", activeScene);
  juce::Array<juce::var> s, scenes_, names, touched;
  for (auto& r : slots) s.add(r.toVar());
  for (auto& p : scenes) scenes_.add(p.toVar());
  for (auto& n : sceneNames) names.add(n);
  for (bool t : sceneTouched) touched.add(t);
  o->setProperty("slots", s);
  o->setProperty("cab", cab.toVar());
  o->setProperty("scenes", scenes_);
  o->setProperty("sceneNames", names);
  o->setProperty("sceneTouched", touched);
  return juce::var(o);
}

PresetData PresetData::fromVar(const juce::var& v)
{
  PresetData d;
  d.name = v.getProperty("name", "Init").toString();
  d.activeScene = juce::jlimit(0, 3, static_cast<int>(v.getProperty("activeScene", 0)));
  if (auto* a = v.getProperty("slots", {}).getArray())
    for (int i = 0; i < a->size() && i < 6; ++i) d.slots[static_cast<size_t>(i)] = ToneRef::fromVar((*a)[i]);
  d.cab = ToneRef::fromVar(v.getProperty("cab", {}));
  if (auto* a = v.getProperty("scenes", {}).getArray())
    for (int i = 0; i < a->size() && i < 4; ++i) d.scenes[static_cast<size_t>(i)] = Params::fromVar((*a)[i]);
  if (auto* a = v.getProperty("sceneNames", {}).getArray())
    for (int i = 0; i < a->size() && i < 4; ++i) d.sceneNames[static_cast<size_t>(i)] = (*a)[i].toString();
  d.sceneTouched = {true, false, false, false};
  if (auto* a = v.getProperty("sceneTouched", {}).getArray())
    for (int i = 0; i < a->size() && i < 4; ++i) d.sceneTouched[static_cast<size_t>(i)] = static_cast<bool>((*a)[i]);
  d.sceneTouched[static_cast<size_t>(d.activeScene)] = true;
  return d;
}

// ---------------------------------------------------------------------------
// Session
// ---------------------------------------------------------------------------

Session::Session(t3k::Chain& chain) : chain_(chain)
{
  pushToChain();
}

Session::~Session()
{
  pool_.removeAllJobs(true, 8000);
}

juce::File Session::presetsDirectory()
{
  return t3k::config::appDataDirectory().getChildFile("presets");
}

void Session::setStatus(const juce::String& s)
{
  status_ = s;
  sendChangeMessage();
}

void Session::pushToChain()
{
  const Params& p = params();
  chain_.gate().setEnabled(p.gateOn);
  chain_.gate().setThresholdDb(p.gateThr);
  for (int b : {kPedal1, kPedal2, kAmp, kCab, kPedal3, kPedal4, kPedal5}) applyPosition(b, p);
  chain_.eq().setEnabled(p.eqOn);
  // BASS = 100 Hz shelf, MIDDLE = the two mid peaks together, TREBLE = 8 kHz shelf (eq[2] is unused)
  chain_.eq().setGainDb(0, p.eq[0]);
  chain_.eq().setGainDb(1, p.eq[1]);
  chain_.eq().setGainDb(2, p.eq[1]);
  chain_.eq().setGainDb(3, p.eq[3]);
  chain_.masterCut().setLowCutHz(p.masterLow);
  chain_.masterCut().setHighCutHz(p.masterHigh);
  chain_.setInputGainDb(p.inputDb);
  chain_.setMasterDb(p.masterDb);
}

// Turns the knob values of one position into engine settings, according to the knob set of the sound
// it holds. Knobs a set does not show are forced to neutral so they never colour the sound.
void Session::applyPosition(int block, const Params& p)
{
  const size_t pos = static_cast<size_t>(posOfBlock(block));
  auto& nam = namOf(block);
  auto& ir = irOf(block);
  const bool on = block == kCab ? p.cabOn : p.slotOn[pos];
  nam.setEnabled(on);
  ir.setEnabled(on);

  const float vol = p.vol[pos];
  nam.setInputGainDb(0.0f);
  nam.setTone(0.0f);
  nam.setMix(1.0f);
  nam.setNormalize(true);
  nam.setLowCutHz(20.0f);
  nam.setHighCutHz(20000.0f);
  nam.setOutputGainDb(vol);
  ir.setInputGainDb(0.0f);
  ir.setMix(1.0f);
  ir.setLowCutHz(20.0f);
  ir.setHighCutHz(20000.0f);
  ir.setOutputGainDb(vol);

  // every position has just MIX and VOL (the master panel holds the tone and cuts)
  nam.setMix(p.mix[pos] / 100.0f);
  ir.setMix(p.mix[pos] / 100.0f);
  // an effect must stay at its own level so MIX blends like a real pedal
  if (knobSet(block) == kKnobsEffect) nam.setNormalize(false);
}

void Session::setKnobSet(int block, int set)
{
  if (block != kCab && !isNamBlock(block)) return;
  ToneRef& r = block == kCab ? preset_.cab : preset_.slots[static_cast<size_t>(slotOfBlock(block))];
  if (r.empty() || r.knobs == set) return;
  const bool roomChanged = r.format == "ir" && ((r.knobs == kKnobsRoom) != (set == kKnobsRoom));
  r.knobs = set;
  dirty_ = true;
  if (roomChanged) loadRefIntoChain(block, r);  // room mode changes how the IR level is matched, so reload it
  pushToChain();
  sendChangeMessage();
}

void Session::paramsChanged()
{
  preset_.sceneTouched[static_cast<size_t>(preset_.activeScene)] = true;
  dirty_ = true;
  pushToChain();
  sendChangeMessage();
}

void Session::selectScene(int i)
{
  i = juce::jlimit(0, 3, i);
  if (i == preset_.activeScene) return;
  if (!preset_.sceneTouched[static_cast<size_t>(i)]) {
    // A scene nobody edited yet starts as a copy of the one you are leaving.
    preset_.scenes[static_cast<size_t>(i)] = params();
    preset_.sceneTouched[static_cast<size_t>(i)] = true;
  }
  preset_.activeScene = i;
  pushToChain();
  sendChangeMessage();
}

void Session::renameScene(int i, const juce::String& name)
{
  preset_.sceneNames[static_cast<size_t>(juce::jlimit(0, 3, i))] = name.trim().isEmpty() ? "Scene " + juce::String(i + 1) : name.trim();
  dirty_ = true;
  sendChangeMessage();
}

const ToneRef& Session::ref(int block) const
{
  static const ToneRef none;
  if (block == kCab) return preset_.cab;
  const int s = slotOfBlock(block);
  return s >= 0 ? preset_.slots[static_cast<size_t>(s)] : none;
}

bool Session::rateMismatch(int block) const
{
  const int s = slotOfBlock(block);
  return s >= 0 && chain_.slot(s).rateMismatch();
}

juce::File Session::fileFor(const ToneRef& r)
{
  return r.isLocalFile ? juce::File(r.fileName) : t3k::Client::modelCacheDirectory().getChildFile(r.fileName);
}

void Session::assignModel(int block, const t3k::Tone& tone, const t3k::Model& model)
{
  if (block != kCab && !isNamBlock(block)) return;
  ToneRef r;
  r.toneId = tone.id;
  r.modelId = model.id;
  r.title = tone.title;
  r.creator = tone.user.creatorName();
  r.license = tone.license;
  r.format = tone.format;
  r.gear = tone.gear;
  r.modelName = model.name;
  juce::StringArray tags;
  for (auto& t : tone.tags) tags.add(t.name);
  r.knobs = ToneRef::classify(tone.format, tone.gear, tone.title, tags, block == kCab);
  loading_[static_cast<size_t>(block)] = true;
  setStatus("Downloading " + tone.title + " ...");
  t3k::client().downloadModelFile(model, scope_.wrap([this, block, r](t3k::Result<juce::File> res) {
    if (!res.ok()) {
      loading_[static_cast<size_t>(block)] = false;
      setStatus(res.error.userMessage("Download"));
      return;
    }
    ToneRef done = r;
    done.fileName = res->getFileName();
    loadFileIntoChain(block, *res, done, true);
  }));
}

void Session::assignFile(int block, const juce::File& file)
{
  if (block != kCab && !isNamBlock(block)) return;
  ToneRef r;
  r.title = file.getFileNameWithoutExtension();
  r.creator = "local file";
  r.format = file.hasFileExtension("wav;aif;aiff;flac") ? "ir" : "nam";
  r.fileName = file.getFullPathName();
  r.isLocalFile = true;
  r.knobs = r.format == "ir" ? (block == kCab ? kKnobsCab : kKnobsRoom) : (block == kCab ? kKnobsNamCut : kKnobsDirt);
  loadFileIntoChain(block, file, r, true);
}

void Session::loadFileIntoChain(int block, const juce::File& file, const ToneRef& r, bool updateRef)
{
  loading_[static_cast<size_t>(block)] = true;
  sendChangeMessage();
  const std::string path = file.getFullPathName().toStdString();
  pool_.addJob([this, block, r, path, updateRef] {
    std::string err;
    bool ok = false;
    if (r.format == "ir") {
      irOf(block).setRoomMode(r.knobs == kKnobsRoom);  // before load: room mode matches the wet level to the dry level
      ok = irOf(block).load(path, err);
      if (ok) namOf(block).clear();  // a position holds either a model or an IR
    } else {
      ok = namOf(block).load(path, err);
      if (ok) irOf(block).clear();
    }
    juce::MessageManager::callAsync(scope_.wrap([this, block, r, ok, err, updateRef] {
      loading_[static_cast<size_t>(block)] = false;
      if (ok) {
        if (updateRef) {
          if (block == kCab) preset_.cab = r;
          else preset_.slots[static_cast<size_t>(slotOfBlock(block))] = r;
          dirty_ = true;
        }
        pushToChain();  // the knob set may have changed with the new sound
        setStatus("Loaded " + r.title);
      } else {
        setStatus(juce::String(err));
      }
      sendChangeMessage();
    }));
  });
}

void Session::loadRefIntoChain(int block, const ToneRef& r)
{
  if (r.empty()) return;
  const juce::File f = fileFor(r);
  if (f.existsAsFile()) {
    loadFileIntoChain(block, f, r, false);
    return;
  }
  if (r.isLocalFile) {
    setStatus("Missing file: " + f.getFullPathName());
    return;
  }
  if (!t3k::client().isConnected() || r.toneId == 0) {
    setStatus("\"" + r.title + "\" is not downloaded yet: connect to TONE3000 to fetch it");
    return;
  }
  loading_[static_cast<size_t>(block)] = true;
  setStatus("Fetching " + r.title + " ...");
  t3k::client().listModels(r.toneId, scope_.wrap([this, block, r](t3k::Result<juce::Array<t3k::Model>> res) {
    const t3k::Model* found = nullptr;
    if (res.ok())
      for (auto& m : *res)
        if (m.id == r.modelId) found = &m;
    if (found == nullptr) {
      loading_[static_cast<size_t>(block)] = false;
      setStatus("\"" + r.title + "\" is no longer available on TONE3000");
      return;
    }
    t3k::client().downloadModelFile(*found, scope_.wrap([this, block, r](t3k::Result<juce::File> dl) {
      if (!dl.ok()) {
        loading_[static_cast<size_t>(block)] = false;
        setStatus(dl.error.userMessage("Download"));
        return;
      }
      loadFileIntoChain(block, *dl, r, false);
    }));
  }), r.format != "ir");
}

void Session::clearBlock(int block)
{
  if (isNamBlock(block)) {
    namOf(block).clear();
    irOf(block).clear();
    preset_.slots[static_cast<size_t>(slotOfBlock(block))] = ToneRef();
  } else if (block == kCab) {
    namOf(block).clear();
    irOf(block).clear();
    preset_.cab = ToneRef();
  } else {
    return;
  }
  dirty_ = true;
  pushToChain();
  setStatus(juce::String(blockTitle(block)) + " cleared");
}

t3k::NamSlot& Session::namOf(int block)
{
  return block == kCab ? chain_.cabNam() : chain_.slot(slotOfBlock(block));
}

t3k::CabIr& Session::irOf(int block)
{
  return block == kCab ? chain_.cab() : chain_.slotIr(slotOfBlock(block));
}

void Session::clearAllChain()
{
  for (int i = 0; i < 6; ++i) {
    chain_.slot(i).clear();
    chain_.slotIr(i).clear();
  }
  chain_.cabNam().clear();
  chain_.cab().clear();
}

void Session::reloadModelsAfterDeviceChange()
{
  for (int b = 0; b < kBlockCount; ++b)
    if (b == kCab || isNamBlock(b)) loadRefIntoChain(b, ref(b));
}

// --- presets ---------------------------------------------------------------

juce::StringArray Session::presetNames() const
{
  juce::StringArray names;
  for (auto& f : presetsDirectory().findChildFiles(juce::File::findFiles, false, "*.json"))
    names.add(f.getFileNameWithoutExtension());
  names.sortNatural();
  return names;
}

juce::Array<PresetInfo> Session::presetInfos() const
{
  juce::Array<PresetInfo> out;
  for (auto& n : presetNames()) {
    PresetInfo info;
    info.name = n;
    const auto v = juce::JSON::parse(presetsDirectory().getChildFile(juce::File::createLegalFileName(n) + ".json"));
    if (v.getDynamicObject() != nullptr) {
      const PresetData d = PresetData::fromVar(v);
      const Params& p = d.scenes[static_cast<size_t>(d.activeScene)];
      auto has = [&d](size_t slot) { return !d.slots[slot].empty(); };
      info.on = {p.gateOn,
                 p.slotOn[0] && has(0), p.slotOn[1] && has(1), p.slotOn[2] && has(2),
                 p.cabOn && !d.cab.empty(),
                 p.slotOn[3] && has(3), p.slotOn[4] && has(4), p.slotOn[5] && has(5),
                 p.eqOn};
    }
    out.add(info);
  }
  return out;
}

bool Session::duplicateCurrent()
{
  const auto names = presetNames();
  const juce::String base = preset_.name + " copy";
  juce::String candidate = base;
  for (int i = 2; names.contains(candidate); ++i) candidate = base + " " + juce::String(i);
  return savePresetAs(candidate);
}

bool Session::loadPreset(const juce::String& name)
{
  const auto file = presetsDirectory().getChildFile(juce::File::createLegalFileName(name) + ".json");
  if (!file.existsAsFile()) return false;
  const auto v = juce::JSON::parse(file);
  if (v.getDynamicObject() == nullptr) {
    setStatus("Could not read preset " + name);
    return false;
  }
  preset_ = PresetData::fromVar(v);
  preset_.name = name;
  dirty_ = false;
  clearAllChain();
  pushToChain();
  for (int b = 0; b < kBlockCount; ++b)
    if (b == kCab || isNamBlock(b)) loadRefIntoChain(b, ref(b));
  t3k::config::writeSetting("lastPreset", name);
  setStatus("Preset " + name);
  return true;
}

bool Session::savePreset()
{
  presetsDirectory().createDirectory();
  const auto file = presetsDirectory().getChildFile(juce::File::createLegalFileName(preset_.name) + ".json");
  if (!file.replaceWithText(juce::JSON::toString(preset_.toVar()))) {
    setStatus("Could not save " + preset_.name);
    return false;
  }
  dirty_ = false;
  t3k::config::writeSetting("lastPreset", preset_.name);
  setStatus("Saved " + preset_.name);
  return true;
}

bool Session::savePresetAs(const juce::String& name)
{
  const auto clean = name.trim();
  if (clean.isEmpty()) return false;
  preset_.name = clean;
  return savePreset();
}

bool Session::deleteCurrentPreset()
{
  const auto file = presetsDirectory().getChildFile(juce::File::createLegalFileName(preset_.name) + ".json");
  const bool ok = !file.existsAsFile() || file.deleteFile();
  newPreset();
  return ok;
}

void Session::newPreset()
{
  preset_ = PresetData();
  dirty_ = false;
  clearAllChain();
  pushToChain();
  setStatus("New preset");
}

void Session::stepPreset(int delta)
{
  const auto names = presetNames();
  if (names.isEmpty()) return;
  int idx = names.indexOf(preset_.name);
  idx = idx < 0 ? 0 : (idx + delta + names.size()) % names.size();
  loadPreset(names[idx]);
}

void Session::restoreLast()
{
  const auto last = t3k::config::readSettings().getProperty("lastPreset", {}).toString();
  if (last.isNotEmpty() && loadPreset(last)) return;
  const auto names = presetNames();
  if (names.isEmpty()) newPreset();
  else loadPreset(names[0]);
}

void Session::fillDemo()
{
  auto mk = [](int toneId, const char* title, const char* creator, const char* license, const char* format, const char* gear) {
    ToneRef r;
    r.toneId = toneId;
    r.title = title;
    r.creator = creator;
    r.license = license;
    r.format = format;
    r.gear = gear;
    r.fileName = "demo";
    r.knobs = ToneRef::classify(r.format, r.gear, r.title, {}, r.format == "ir");
    return r;
  };
  preset_.name = "Crunch Rhythm";
  preset_.slots[0] = mk(1, "Tube Screamer TS9", "lowgain_lee", "t3k", "nam", "pedal");
  preset_.slots[2] = mk(2, "Marshall JVM Crunch", "riffmaker", "cc-by", "nam", "amp-cab");
  preset_.slots[3] = mk(3, "Digital Delay Warm", "echo_lab", "cc-by-nc", "nam", "pedal");
  preset_.cab = mk(4, "Celestion V30 4x12 SM57", "cabsmith", "t3k", "ir", "cab");
  Params& p = params();
  p.slotOn = {true, false, true, true, false, false};
  p.drive[2] = 2.0f;
  p.vol[2] = -3.5f;
  p.eq = {1.5f, -2.0f, 0.5f, 3.0f};
  p.gateThr = -58.0f;
  preset_.sceneNames = {"Rhythm", "Lead", "Clean", "Boost"};
  sendChangeMessage();
}
