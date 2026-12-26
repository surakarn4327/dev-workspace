#include "MainComponent.h"

#include <algorithm>
#include <cmath>

#include "t3k/T3KConfig.h"

// ---------------------------------------------------------------------------
// Audio callback
// ---------------------------------------------------------------------------

void AudioEngine::audioDeviceAboutToStart(juce::AudioIODevice* device)
{
  const int block = device->getCurrentBufferSizeSamples();
  const int maxBlock = std::max(block, 512);
  tmp_.assign(static_cast<size_t>(maxBlock), 0.0f);
  chain_.prepare(device->getCurrentSampleRate(), maxBlock);
  if (onPrepared) juce::MessageManager::callAsync(onPrepared);
}

void AudioEngine::audioDeviceIOCallbackWithContext(const float* const* in, int numIn, float* const* out, int numOut,
                                                   int n, const juce::AudioIODeviceCallbackContext&)
{
  n = std::min(n, static_cast<int>(tmp_.size()));
  const float* src = nullptr;
  for (int c = 0; c < numIn && src == nullptr; ++c) src = in[c];

  float peak = 0.0f;
  if (src != nullptr) {
    for (int i = 0; i < n; ++i) {
      tmp_[static_cast<size_t>(i)] = src[i];
      peak = std::max(peak, std::fabs(src[i]));
    }
  } else {
    std::fill(tmp_.begin(), tmp_.begin() + n, 0.0f);
  }
  inPeak.store(std::max(inPeak.load() * 0.92f, peak));

  chain_.processMono(tmp_.data(), n);

  float outP = 0.0f;
  for (int i = 0; i < n; ++i) outP = std::max(outP, std::fabs(tmp_[static_cast<size_t>(i)]));
  outPeak.store(std::max(outPeak.load() * 0.92f, outP));

  for (int c = 0; c < numOut; ++c)
    if (out[c] != nullptr) std::copy(tmp_.begin(), tmp_.begin() + n, out[c]);
}

// ---------------------------------------------------------------------------
// MainComponent
// ---------------------------------------------------------------------------

MainComponent::MainComponent(const juce::StringArray& args)
{
  demo_ = args.contains("--demo");

  laf_.setColour(juce::TextButton::buttonColourId, juce::Colour(0xff2a2520));
  laf_.setColour(juce::TextButton::textColourOffId, theme::text);
  laf_.setColour(juce::ComboBox::backgroundColourId, juce::Colour(0xff15130f));
  laf_.setColour(juce::ComboBox::outlineColourId, theme::line);
  laf_.setColour(juce::TextEditor::backgroundColourId, juce::Colour(0xff15130f));
  laf_.setColour(juce::TextEditor::outlineColourId, theme::line);
  laf_.setColour(juce::TextEditor::focusedOutlineColourId, theme::accent);
  laf_.setColour(juce::PopupMenu::backgroundColourId, juce::Colour(0xff1d1a16));
  laf_.setColour(juce::ScrollBar::thumbColourId, juce::Colour(0xff4a4238));
  setLookAndFeel(&laf_);

  for (auto& a : args)
    if (a.startsWith("--flow=")) board_.setFlowStyle(PedalboardComponent::flowStyleFromName(a.fromFirstOccurrenceOf("=", false, false)));

  library_ = std::make_unique<SelectToneComponent>(session_, demo_);
  library_->onClose = [this] { closeLibrary(); };
  board_.onOpenLibrary = [this](int block) { openLibrary(block); };

  addAndMakeVisible(board_);
  addChildComponent(*library_);
  for (auto* b : {&prevButton_, &nextButton_, &presetButton_, &saveButton_, &soundsButton_, &audioButton_}) addAndMakeVisible(*b);
  addAndMakeVisible(statsLabel_);
  statsLabel_.setFont(theme::mono(11.5f));
  statsLabel_.setColour(juce::Label::textColourId, theme::muted);
  statsLabel_.setJustificationType(juce::Justification::centredRight);

  rail_ = std::make_unique<PresetRail>(session_, demo_);
  addChildComponent(*rail_);
  rail_->onClose = [this] { rail_->setVisible(false); };
  rail_->onLoad = [this](const juce::String& name) { guardedSwitch([this, name] { session_.loadPreset(name); }); };
  rail_->onNew = [this] { guardedSwitch([this] { session_.newPreset(); }); };
  rail_->onDuplicate = [this] { session_.duplicateCurrent(); };
  rail_->onSaveAs = [this] { askText("Save preset as", session_.presetName(), [this](const juce::String& n) { session_.savePresetAs(n); }); };
  rail_->onDelete = [this] { confirmDelete(); };

  prevButton_.onClick = [this] { guardedSwitch([this] { session_.stepPreset(-1); }); };
  nextButton_.onClick = [this] { guardedSwitch([this] { session_.stepPreset(1); }); };
  presetButton_.onClick = [this] { toggleRail(); };
  presetButton_.setColour(juce::TextButton::buttonColourId, juce::Colour(0xff1d1a16));
  saveButton_.setColour(juce::TextButton::buttonColourId, theme::accent);
  saveButton_.setColour(juce::TextButton::textColourOffId, juce::Colour(0xff12100e));
  saveButton_.onClick = [this] {
    if (session_.presetName() == "Init" && session_.presetNames().isEmpty())
      askText("Save preset as", "My first preset", [this](const juce::String& n) { session_.savePresetAs(n); });
    else
      session_.savePreset();
  };
  audioButton_.onClick = [this] { showAudioSettings(); };
  soundsButton_.setColour(juce::TextButton::buttonColourId, juce::Colour(0xff1d1a16));
  soundsButton_.onClick = [this] { openLibrary(board_.selected()); };

  for (int i = 0; i < 4; ++i) {
    auto b = std::make_unique<juce::TextButton>();
    b->setClickingTogglesState(false);
    b->setColour(juce::TextButton::buttonColourId, juce::Colour(0xff1d1a16));
    b->setColour(juce::TextButton::buttonOnColourId, theme::accent);
    b->setColour(juce::TextButton::textColourOnId, juce::Colour(0xff12100e));
    b->onClick = [this, i] { session_.selectScene(i); };
    b->addMouseListener(this, false);
    addAndMakeVisible(*b);
    sceneButtons_[static_cast<size_t>(i)] = std::move(b);
  }

  session_.addChangeListener(this);

  if (demo_) {
    session_.fillDemo();
  } else {
    stateFile_ = t3k::config::appDataDirectory().getChildFile("audio.xml");
    startAudio();
    session_.restoreLast();
  }
  syncFromSession();
  setSize(1620, 900);
  if (args.contains("--open-presets")) toggleRail();  // for screenshots
  if (args.contains("--open-library")) {  // for screenshots; --library-block=<Block number> picks the target
    int block = kAmp;
    for (auto& a : args)
      if (a.startsWith("--library-block=")) block = a.fromFirstOccurrenceOf("=", false, false).getIntValue();
    openLibrary(block);
  }
  startTimerHz(10);
}

void MainComponent::openLibrary(int block)
{
  board_.setSelected(block == kCab || isNamBlock(block) ? block : kAmp);
  library_->openFor(block);
  library_->setBounds(getLocalBounds().withTrimmedTop(56));
  library_->setVisible(true);
  library_->toFront(true);
}

void MainComponent::closeLibrary()
{
  library_->setVisible(false);
  board_.grabKeyboardFocus();
}

void MainComponent::toggleRail()
{
  const bool show = !rail_->isVisible();
  if (show) {
    rail_->refresh();
    rail_->setBounds(0, 56, 340, getHeight() - 56);
    rail_->toFront(true);
  }
  rail_->setVisible(show);
}

void MainComponent::guardedSwitch(std::function<void()> proceed)
{
  if (!session_.dirty()) {
    proceed();
    return;
  }
  const auto opts = juce::MessageBoxOptions::makeOptionsYesNoCancel(
      juce::MessageBoxIconType::QuestionIcon, "Unsaved changes", "Save the changes to \"" + session_.presetName() + "\" before switching?", "Save", "Discard", "Cancel", this);
  juce::Component::SafePointer<MainComponent> self(this);
  juce::AlertWindow::showAsync(opts, [self, proceed](int result) {
    if (self == nullptr) return;
    if (result == 1) {  // Save
      if (self->session_.presetNames().contains(self->session_.presetName())) {
        self->session_.savePreset();
        proceed();
      } else {
        self->askText("Save preset as", self->session_.presetName(), [self, proceed](const juce::String& n) {
          if (self->session_.savePresetAs(n)) proceed();
        });
      }
    } else if (result == 2) {  // Discard
      proceed();
    }
  });
}

void MainComponent::confirmDelete()
{
  const auto name = session_.presetName();
  if (!session_.presetNames().contains(name)) return;
  const auto opts = juce::MessageBoxOptions::makeOptionsOkCancel(juce::MessageBoxIconType::WarningIcon, "Delete preset",
                                                                  "Delete \"" + name + "\"? This cannot be undone.", "Delete", "Cancel", this);
  juce::Component::SafePointer<MainComponent> self(this);
  juce::AlertWindow::showAsync(opts, [self](int result) {
    if (self != nullptr && result == 1) self->session_.deleteCurrentPreset();
  });
}

MainComponent::~MainComponent()
{
  stopTimer();
  session_.removeChangeListener(this);
  if (!demo_) {
    deviceManager_.removeAudioCallback(&engine_);
    deviceManager_.closeAudioDevice();
  }
  setLookAndFeel(nullptr);
}

void MainComponent::startAudio()
{
  std::unique_ptr<juce::XmlElement> saved;
  if (stateFile_.existsAsFile()) saved = juce::XmlDocument::parse(stateFile_);
  const juce::String err = deviceManager_.initialise(1, 2, saved.get(), true);
  if (err.isNotEmpty()) session_.setStatus("Audio device error: " + err);
  engine_.onPrepared = [this] { session_.reloadModelsAfterDeviceChange(); };
  deviceManager_.addAudioCallback(&engine_);
  deviceManager_.addChangeListener(this);
}

void MainComponent::saveDeviceState()
{
  if (auto xml = deviceManager_.createStateXml()) {
    stateFile_.getParentDirectory().createDirectory();
    xml->writeTo(stateFile_);
  }
}

void MainComponent::changeListenerCallback(juce::ChangeBroadcaster* src)
{
  if (src == &deviceManager_) {
    saveDeviceState();
    return;
  }
  syncFromSession();
}

void MainComponent::syncFromSession()
{
  presetButton_.setButtonText(session_.presetName() + (session_.dirty() ? "  *" : ""));
  for (int i = 0; i < 4; ++i) {
    auto& b = *sceneButtons_[static_cast<size_t>(i)];
    b.setButtonText(juce::String(i + 1) + "   " + session_.sceneName(i));
    b.setToggleState(i == session_.activeScene(), juce::dontSendNotification);
  }
  statusText_ = session_.status();
  board_.refresh();
  if (rail_ != nullptr && rail_->isVisible()) rail_->refresh();
  repaint();
}

void MainComponent::showPresetMenu()
{
  juce::PopupMenu m;
  const auto names = session_.presetNames();
  for (int i = 0; i < names.size(); ++i) m.addItem(100 + i, names[i], true, names[i] == session_.presetName());
  if (!names.isEmpty()) m.addSeparator();
  m.addItem(1, "New preset");
  m.addItem(2, "Save as...");
  m.addItem(3, "Delete this preset", names.contains(session_.presetName()));
  juce::Component::SafePointer<MainComponent> self(this);
  m.showMenuAsync(juce::PopupMenu::Options().withTargetComponent(&presetButton_), [self, names](int r) {
    if (self == nullptr || r == 0) return;
    if (r >= 100) self->session_.loadPreset(names[r - 100]);
    else if (r == 1) self->session_.newPreset();
    else if (r == 2) self->askText("Save preset as", self->session_.presetName(), [self](const juce::String& n) { self->session_.savePresetAs(n); });
    else if (r == 3) self->session_.deleteCurrentPreset();
  });
}

void MainComponent::askText(const juce::String& title, const juce::String& initial, std::function<void(const juce::String&)> onOk)
{
  auto* aw = new juce::AlertWindow(title, "", juce::MessageBoxIconType::NoIcon, this);
  aw->addTextEditor("text", initial, "");
  aw->addButton("OK", 1, juce::KeyPress(juce::KeyPress::returnKey));
  aw->addButton("Cancel", 0, juce::KeyPress(juce::KeyPress::escapeKey));
  juce::Component::SafePointer<juce::AlertWindow> sp(aw);
  aw->enterModalState(true, juce::ModalCallbackFunction::create([sp, onOk](int r) {
                        if (r == 1 && sp != nullptr) onOk(sp->getTextEditorContents("text"));
                      }),
                      true);
}

void MainComponent::showAudioSettings()
{
  if (demo_) return;
  auto* selector = new juce::AudioDeviceSelectorComponent(deviceManager_, 0, 2, 0, 2, false, false, false, false);
  selector->setSize(520, 460);
  juce::DialogWindow::LaunchOptions opts;
  opts.content.setOwned(selector);
  opts.dialogTitle = "Audio settings";
  opts.componentToCentreAround = this;
  opts.dialogBackgroundColour = juce::Colour(0xff15130f);
  opts.useNativeTitleBar = true;
  opts.resizable = false;
  opts.launchAsync();
}

void MainComponent::mouseDown(const juce::MouseEvent& e)
{
  if (!e.mods.isPopupMenu()) return;
  for (int i = 0; i < 4; ++i)
    if (e.eventComponent == sceneButtons_[static_cast<size_t>(i)].get())
      askText("Rename scene " + juce::String(i + 1), session_.sceneName(i), [this, i](const juce::String& n) { session_.renameScene(i, n); });
}

void MainComponent::timerCallback()
{
  juce::String text;
  if (auto* device = deviceManager_.getCurrentAudioDevice()) {
    const double sr = device->getCurrentSampleRate();
    const double lat = (device->getInputLatencyInSamples() + device->getOutputLatencyInSamples()) / sr * 1000.0 + chain_.resampleLatencyMs();
    const double budget = chain_.budgetMs();
    text << juce::String(sr, 0) << " Hz  buf " << device->getCurrentBufferSizeSamples() << "  ~" << juce::String(lat, 1) << " ms  cpu "
         << static_cast<int>(std::lround(budget > 0 ? chain_.avgBlockMs() / budget * 100.0 : 0.0)) << "%";
    if (chain_.lateBlocks() > 0) text << "  late " << static_cast<int>(chain_.lateBlocks());
  } else if (!demo_) {
    text = "no audio device";
  } else {
    text = "44100 Hz  buf 128  ~12.4 ms  cpu 14%";
  }
  statsLabel_.setText(text, juce::dontSendNotification);
  {
    const float p = demo_ ? 0.45f : engine_.outPeak.load();
    const float db = p > 1.0e-5f ? 20.0f * std::log10(p) : -90.0f;
    board_.setSignalLevel(juce::jlimit(0.0f, 1.0f, (db + 50.0f) / 50.0f));
  }
  repaint(meterIn_.getUnion(meterOut_).expanded(2));
}

void MainComponent::paint(juce::Graphics& g)
{
  g.fillAll(theme::app);
  const auto top = getLocalBounds().removeFromTop(56);
  g.setColour(theme::topbar);
  g.fillRect(top);
  g.setColour(theme::line);
  g.drawHorizontalLine(55, 0.0f, static_cast<float>(getWidth()));

  auto meter = [&g](juce::Rectangle<int> r, float peak, const juce::String& label) {
    g.setColour(theme::muted);
    g.setFont(theme::mono(10.0f));
    g.drawText(label, r.getX() - 28, r.getY() - 4, 26, r.getHeight() + 8, juce::Justification::centredRight);
    g.setColour(juce::Colour(0xff2a2520));
    g.fillRoundedRectangle(r.toFloat(), 3.0f);
    const float db = peak > 1.0e-5f ? 20.0f * std::log10(peak) : -90.0f;
    const float norm = juce::jlimit(0.0f, 1.0f, (db + 60.0f) / 60.0f);
    g.setColour(db > -3.0f ? theme::danger : (db > -12.0f ? theme::accent : theme::good));
    g.fillRoundedRectangle(r.toFloat().withWidth(r.getWidth() * norm), 3.0f);
  };
  meter(meterIn_, demo_ ? 0.18f : engine_.inPeak.load(), "IN");
  meter(meterOut_, demo_ ? 0.3f : engine_.outPeak.load(), "OUT");

  // status strip under the board
  g.setColour(theme::muted);
  g.setFont(theme::ui(12.5f));
  g.drawText(statusText_, 24, getHeight() - 26, board_.getWidth() - 48, 20, juce::Justification::centredLeft);
}

void MainComponent::resized()
{
  auto r = getLocalBounds();
  auto top = r.removeFromTop(56);
  library_->setBounds(r);                // overlays the board when open
  board_.setBounds(r.withTrimmedBottom(30));
  rail_->setBounds(r.withWidth(340));    // the preset list slides over the left of the board

  auto left = top.reduced(16, 11);
  prevButton_.setBounds(left.removeFromLeft(34));
  left.removeFromLeft(4);
  presetButton_.setBounds(left.removeFromLeft(240));
  left.removeFromLeft(4);
  nextButton_.setBounds(left.removeFromLeft(34));
  left.removeFromLeft(10);
  saveButton_.setBounds(left.removeFromLeft(70));

  auto right = top.reduced(16, 11);
  audioButton_.setBounds(right.removeFromRight(70));
  right.removeFromRight(8);
  soundsButton_.setBounds(right.removeFromRight(80));
  right.removeFromRight(12);
  meterOut_ = right.removeFromRight(80).withSizeKeepingCentre(80, 8);
  right.removeFromRight(38);
  meterIn_ = right.removeFromRight(80).withSizeKeepingCentre(80, 8);
  right.removeFromRight(34);
  statsLabel_.setBounds(right.removeFromRight(240));

  // scenes sit between the preset controls (left) and the status/meters (right)
  const int sceneW = 118, startX = 430;
  for (int i = 0; i < 4; ++i)
    sceneButtons_[static_cast<size_t>(i)]->setBounds(startX + i * (sceneW + 8), 11, sceneW, 34);
}
