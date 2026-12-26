#include "SelectToneComponent.h"

#include <algorithm>
#include <cmath>
#include <set>

#include "t3k/T3KConfig.h"

namespace {

constexpr int kCardH = 150, kCardGap = 16, kMinCardW = 430, kDetailW = 440, kPageSize = 24, kPad = 28;

float textWidth(const juce::Font& f, const juce::String& s)
{
  juce::GlyphArrangement ga;
  ga.addLineOfText(f, s, 0.0f, 0.0f);
  return ga.getBoundingBox(0, -1, true).getWidth();
}

juce::String compactCount(int n)
{
  if (n < 10000) {
    juce::String s(n), out;
    for (int i = 0; i < s.length(); ++i) {
      if (i > 0 && (s.length() - i) % 3 == 0) out << ",";
      out << s[i];
    }
    return out;
  }
  auto trim = [](double v, const char* unit) {
    juce::String t(v, 2);
    while (t.endsWith("0")) t = t.dropLastCharacters(1);
    if (t.endsWith(".")) t = t.dropLastCharacters(1);
    return t + unit;
  };
  return n < 1000000 ? trim(n / 1000.0, "K") : trim(n / 1000000.0, "M");
}

juce::String ageText(const juce::String& iso)
{
  if (iso.isEmpty()) return {};
  const auto t = juce::Time::fromISO8601(iso);
  const auto secs = (juce::Time::getCurrentTime() - t).inSeconds();
  if (secs < 3600) return "now";
  if (secs < 86400) return juce::String(static_cast<int>(secs / 3600)) + "h";
  const int days = static_cast<int>(secs / 86400);
  if (days < 7) return juce::String(days) + "d";
  if (days < 35) return juce::String(days / 7) + "w";
  if (days < 365) return juce::String(days / 30) + "mo";
  return juce::String(days / 365) + "y";
}

juce::Path heartPath(juce::Rectangle<float> r)
{
  juce::Path p;
  const float x = r.getX(), y = r.getY(), w = r.getWidth(), h = r.getHeight();
  p.startNewSubPath(x + w * 0.5f, y + h * 0.92f);
  p.cubicTo(x - w * 0.15f, y + h * 0.55f, x + w * 0.05f, y - h * 0.05f, x + w * 0.5f, y + h * 0.28f);
  p.cubicTo(x + w * 0.95f, y - h * 0.05f, x + w * 1.15f, y + h * 0.55f, x + w * 0.5f, y + h * 0.92f);
  p.closeSubPath();
  return p;
}

void drawBadge(juce::Graphics& g, float x, float y, const juce::String& text, float& widthOut)
{
  const auto font = theme::ui(11.0f, true);
  const float w = textWidth(font, text) + 14.0f;
  const juce::Rectangle<float> r(x, y, w, 19.0f);
  g.setColour(juce::Colour(0xff3a342d));
  g.fillRoundedRectangle(r, 4.0f);
  g.setColour(theme::text.withAlpha(0.85f));
  g.setFont(font);
  g.drawText(text, r, juce::Justification::centred);
  widthOut = w;
}

void drawDownloadIcon(juce::Graphics& g, float x, float y)
{
  g.setColour(theme::muted);
  g.drawLine(x + 6.0f, y + 1.0f, x + 6.0f, y + 9.0f, 1.4f);
  juce::Path a;
  a.startNewSubPath(x + 2.5f, y + 6.0f);
  a.lineTo(x + 6.0f, y + 9.5f);
  a.lineTo(x + 9.5f, y + 6.0f);
  g.strokePath(a, juce::PathStrokeType(1.4f));
  g.drawLine(x + 1.5f, y + 12.0f, x + 10.5f, y + 12.0f, 1.4f);
}

void drawFolderIcon(juce::Graphics& g, float x, float y)
{
  g.setColour(theme::muted);
  juce::Path f;
  f.startNewSubPath(x + 1.0f, y + 3.0f);
  f.lineTo(x + 4.5f, y + 3.0f);
  f.lineTo(x + 6.0f, y + 4.5f);
  f.lineTo(x + 11.0f, y + 4.5f);
  f.lineTo(x + 11.0f, y + 11.5f);
  f.lineTo(x + 1.0f, y + 11.5f);
  f.closeSubPath();
  g.strokePath(f, juce::PathStrokeType(1.3f));
}

void drawCheck(juce::Graphics& g, float x, float y)
{
  g.setColour(theme::accent);
  g.fillEllipse(x, y, 12.0f, 12.0f);
  juce::Path c;
  c.startNewSubPath(x + 3.0f, y + 6.3f);
  c.lineTo(x + 5.2f, y + 8.4f);
  c.lineTo(x + 9.0f, y + 3.8f);
  g.setColour(juce::Colour(0xff12100e));
  g.strokePath(c, juce::PathStrokeType(1.5f));
}

}  // namespace

// ---------------------------------------------------------------------------
// Models list (inside the detail panel)
// ---------------------------------------------------------------------------

class SelectToneComponent::ModelsModel : public juce::ListBoxModel {
public:
  explicit ModelsModel(SelectToneComponent& o) : owner_(o) {}
  int getNumRows() override { return owner_.modelList_.size(); }
  void paintListBoxItem(int row, juce::Graphics& g, int w, int h, bool selected) override
  {
    if (row >= owner_.modelList_.size()) return;
    if (selected) {
      g.setColour(theme::accent.withAlpha(0.22f));
      g.fillRect(0, 0, w, h);
      g.setColour(theme::accent);
      g.fillRect(0, 0, 3, h);
    }
    g.setColour(theme::text);
    g.setFont(theme::ui(13.0f));
    g.drawFittedText(owner_.modelList_[row].name, 12, 0, w - 24, h, juce::Justification::centredLeft, 1);
  }
  void listBoxItemDoubleClicked(int, const juce::MouseEvent&) override { owner_.useSelected(); }

private:
  SelectToneComponent& owner_;
};

// ---------------------------------------------------------------------------

SelectToneComponent::SelectToneComponent(Session& session, bool demo) : session_(session), demo_(demo)
{
  setWantsKeyboardFocus(true);

  const std::pair<const char*, const char*> gears[] = {{"Amp + Cab", t3k::gear::ampCab},    {"Amp Head", t3k::gear::amp},
                                                       {"Cabinet", t3k::gear::cab},         {"Pedal", t3k::gear::pedal},
                                                       {"Outboard", t3k::gear::outboard},   {"Spaces", t3k::gear::space},
                                                       {"Experimental", t3k::gear::experimental}};
  for (auto& g : gears) chips_.push_back({g.first, g.second, false, {}});

  modelsModel_ = std::make_unique<ModelsModel>(*this);
  models_.setModel(modelsModel_.get());
  models_.setRowHeight(30);
  models_.setColour(juce::ListBox::backgroundColourId, juce::Colour(0xff15130f));
  models_.setColour(juce::ListBox::outlineColourId, theme::line);
  models_.setOutlineThickness(1);

  searchBox_.setTextToShowWhenEmpty("Search...", theme::muted);
  searchBox_.setFont(theme::ui(15.0f));
  searchBox_.setIndents(18, 12);
  searchBox_.setColour(juce::TextEditor::backgroundColourId, juce::Colour(0xff15130f));
  searchBox_.setColour(juce::TextEditor::outlineColourId, theme::line);
  searchBox_.onTextChange = [this] { scheduleSearch(); };

  sortBox_.addItem("Best match", 1);
  sortBox_.addItem("Trending", 2);
  sortBox_.addItem("Newest", 3);
  sortBox_.addItem("Most downloaded", 4);
  sortBox_.setSelectedId(1, juce::dontSendNotification);
  sortBox_.onChange = [this] { scheduleSearch(); };

  useButton_.setColour(juce::TextButton::buttonColourId, theme::accent);
  useButton_.setColour(juce::TextButton::textColourOffId, juce::Colour(0xff12100e));
  useButton_.onClick = [this] { useSelected(); };
  openButton_.onClick = [this] {
    if (selectedTone_ >= 0 && selectedTone_ < static_cast<int>(tones_.size()) && tones_[static_cast<size_t>(selectedTone_)].url.isNotEmpty())
      juce::URL(tones_[static_cast<size_t>(selectedTone_)].url).launchInDefaultBrowser();
  };

  poweredBy_.setFont(theme::ui(12.0f, true), false, juce::Justification::centredLeft);
  poweredBy_.setColour(juce::HyperlinkButton::textColourId, theme::muted);

  overlayText_.setJustificationType(juce::Justification::centred);
  overlayText_.setFont(theme::ui(15.0f));
  overlayText_.setColour(juce::Label::textColourId, theme::text);
  connectButton_.setColour(juce::TextButton::buttonColourId, theme::accent);
  connectButton_.setColour(juce::TextButton::textColourOffId, juce::Colour(0xff12100e));
  connectButton_.onClick = [this] { startConnect(); };
  keyBox_.setTextToShowWhenEmpty("t3k_pub_...", theme::muted);
  keyBox_.setFont(theme::mono(13.0f));
  keySave_.onClick = [this] {
    const auto k = keyBox_.getText().trim();
    if (t3k::config::savePublishableKey(k)) {
      t3k::client().setPublishableKey(k);
      keyBox_.clear();
      updateOverlay();
    } else {
      message_ = "That is not a publishable key (it starts with t3k_pub_). Never paste the secret key.";
      repaint();
    }
  };

  for (auto* c : std::initializer_list<juce::Component*>{&searchBox_, &sortBox_, &models_, &useButton_, &openButton_, &poweredBy_, &overlayText_,
                                                         &connectButton_, &keyBox_, &keySave_})
    addAndMakeVisible(*c);

  if (demo_) {
    auto mk = [](int id, const char* title, const char* creator, const char* gear, const char* license, int dl, int models, bool verified, bool fav,
                 const char* iso) {
      t3k::Tone t;
      t.id = id;
      t.title = title;
      t.user.username = creator;
      t.user.isVerified = verified;
      t.gear = gear;
      t.format = "nam";
      t.license = license;
      t.downloadsCount = dl;
      t.modelsCount = models;
      t.isFavorite = fav;
      t.publishedAt = iso;
      t.description = "Captured from a real amp with a close mic. Several gain stages from clean to crunch, ready for the signal chain.";
      return t;
    };
    const auto now = juce::Time::getCurrentTime();
    auto ago = [&now](int hours) { return (now - juce::RelativeTime::hours(hours)).toISO8601(true); };
    tones_ = {mk(1, "Peavey 5150 Block Letter - Boosted High Gain", "AmalgamAudio", "amp-cab", "t3k", 3630, 1, true, false, ago(23).toRawUTF8()),
              mk(2, "Mesa Boogie Dual Rectifier Rev F - Red Channel + OD808 - High Gain", "AmalgamAudio", "amp-cab", "t3k", 82190, 1, true, false, ago(24 * 33).toRawUTF8()),
              mk(3, "Matchless HC-30 - EF86 - Edge of Breakup", "AmalgamAudio", "amp-cab", "cc-by", 22390, 1, true, true, ago(24 * 8).toRawUTF8()),
              mk(4, "Fender Super Reverb 1965 - Edge of Breakup - A2", "AmalgamAudio", "amp-cab", "t3k", 232900, 1, true, false, ago(24 * 90).toRawUTF8()),
              mk(5, "Marshall Jcm800 + V30 1960", "flaviospanker", "amp-cab", "cc-by-nc", 193100, 1, false, false, ago(24 * 95).toRawUTF8()),
              mk(6, "Matchless C-30 (1994, Sampson-era), Clean and driven", "SIGNAL THEORY AUDIO", "amp-cab", "t3k", 16820, 2, true, false, ago(24 * 6).toRawUTF8()),
              mk(7, "Boss SD-1 Super Overdrive", "AmpsPedalsPickups", "pedal", "cc-by", 145900, 9, true, true, ago(24 * 100).toRawUTF8()),
              mk(8, "Two-Rock SSS - Ultimate Clean", "AmalgamAudio", "amp-cab", "t3k", 55630, 1, true, false, ago(24 * 34).toRawUTF8()),
              mk(9, "Marshall JMP-100 2203 / JCM800 1975 - Drive - A2", "AmalgamAudio", "amp-cab", "t3k", 68510, 1, true, false, ago(24 * 33).toRawUTF8())};
    images_.assign(tones_.size(), juce::Image());
    for (size_t i = 0; i < tones_.size(); ++i) requests_.push_back(std::make_unique<ui::ImageLoader::Request>());
    total_ = 18452;
    totalPages_ = 923;
    t3k::Model m1, m2, m3;
    m1.name = "Marshall JVM 01 - clean";
    m2.name = "Marshall JVM 04 - crunch";
    m3.name = "Marshall JVM 07 - overdrive";
    modelList_ = {m1, m2, m3};
    selectedTone_ = 2;
    models_.updateContent();
    models_.selectRow(1);
  } else {
    t3k::client().addChangeListener(this);
  }
  applyTargetDefaults();
  updateOverlay();
  if (!demo_ && connected()) scheduleSearch();
}

SelectToneComponent::~SelectToneComponent()
{
  stopTimer();
  requests_.clear();
  if (!demo_) t3k::client().removeChangeListener(this);
}

bool SelectToneComponent::connected() const { return demo_ || t3k::client().isConnected(); }
void SelectToneComponent::openFor(int block)
{
  if (block != kCab && !isNamBlock(block)) block = kAmp;
  const bool changed = block != target_;
  target_ = block;
  if (changed) applyTargetDefaults();
  setVisible(true);
  toFront(true);
  grabKeyboardFocus();
  if (!demo_ && (changed || tones_.empty())) scheduleSearch();
  relayout();
  repaint();
}

void SelectToneComponent::applyTargetDefaults()
{
  // Categories are preselected for the chosen position (the user can still toggle any chip). NAM and IR
  // are never filtered: both kinds are listed, so e.g. "Cabinet" brings the IR cabs and "Spaces" brings
  // reverbs and delays of either kind.
  std::set<juce::String> on;
  if (target_ == kCab) on = {t3k::gear::cab};
  else if (target_ == kAmp) on = {t3k::gear::ampCab, t3k::gear::amp};
  else on = {t3k::gear::pedal, t3k::gear::outboard, t3k::gear::space};
  for (auto& c : chips_) c.on = on.count(c.gear) > 0;
}

void SelectToneComponent::changeListenerCallback(juce::ChangeBroadcaster*)
{
  updateOverlay();
  if (connected()) scheduleSearch();
}

void SelectToneComponent::updateOverlay()
{
  const bool needKey = !demo_ && t3k::config::publishableKey().isEmpty();
  const bool needConnect = !connected() && !needKey;
  const bool usable = !needKey && !needConnect;
  overlayText_.setVisible(!usable);
  connectButton_.setVisible(needConnect);
  keyBox_.setVisible(needKey);
  keySave_.setVisible(needKey);
  searchBox_.setVisible(usable);
  sortBox_.setVisible(usable);
  if (needKey)
    overlayText_.setText("To browse TONE3000 sounds, paste your publishable key (TONE3000 settings > API Keys). Never paste the secret key.", juce::dontSendNotification);
  else if (needConnect)
    overlayText_.setText("Connect your TONE3000 account to search, use favourites and load sounds.", juce::dontSendNotification);
  relayout();
  repaint();
}

void SelectToneComponent::startConnect()
{
  authFlow_ = t3k::makeAuthFlow(t3k::FlowMode::systemBrowser, this);
  t3k::FlowRequest req;
  req.kind = t3k::FlowRequest::Kind::login;
  message_ = "Approve access in your browser...";
  repaint();
  authFlow_->start(req, scope_.wrap([this](t3k::FlowResult r) {
    message_ = r.connected() ? "" : (r.canceled() ? "Connection canceled" : "Could not connect: " + r.error);
    updateOverlay();
    if (r.connected()) scheduleSearch();
  }));
}

// --- search ------------------------------------------------------------------

void SelectToneComponent::scheduleSearch()
{
  if (demo_) return;
  page_ = 1;
  startTimer(420);  // debounce typing
}

void SelectToneComponent::timerCallback()
{
  stopTimer();
  runSearch();
}

void SelectToneComponent::runSearch()
{
  if (demo_ || !connected()) return;
  const int id = ++requestId_;
  loadingList_ = true;
  message_.clear();
  repaint();

  juce::StringArray gears;
  for (auto& c : chips_)
    if (c.on) gears.add(c.gear);

  if (!favoritesOnly_) {
    t3k::SearchTonesParams p;
    p.query = searchBox_.getText().trim();
    // no `format`: the API then returns NAM and IR together (it only accepts one format at a time otherwise)
    p.gears = gears;
    p.page = page_;
    p.pageSize = kPageSize;
    p.architecture = t3k::config::demoArchitecture;
    static const char* sorts[] = {t3k::tonesSort::bestMatch, t3k::tonesSort::trending, t3k::tonesSort::newest, t3k::tonesSort::downloadsAllTime};
    p.sort = sorts[juce::jlimit(1, 4, sortBox_.getSelectedId()) - 1];
    t3k::client().searchTones(p, scope_.wrap([this, id](t3k::Result<t3k::Page<t3k::Tone>> r) {
      if (id != requestId_) return;
      loadingList_ = false;
      if (!r.ok()) { message_ = r.error.userMessage("Search"); tones_.clear(); repaint(); return; }
      onPage(*r);
    }));
  } else {
    t3k::ListLibraryParams p;
    p.query = searchBox_.getText().trim();
    p.gear = gears.size() == 1 ? gears[0] : juce::String();
    p.page = page_;
    p.pageSize = 100;
    t3k::client().listFavoritedTones(p, scope_.wrap([this, id, gears](t3k::Result<t3k::Page<t3k::Tone>> r) {
      if (id != requestId_) return;
      loadingList_ = false;
      if (!r.ok()) { message_ = r.error.userMessage("Favourites"); tones_.clear(); repaint(); return; }
      t3k::Page<t3k::Tone> page = *r;
      juce::Array<t3k::Tone> kept;
      for (auto& t : page.data)
        if (playable(t) && (gears.isEmpty() || gears.contains(t.gear))) kept.add(t);
      page.data = kept;
      onPage(page);
    }));
  }
}

void SelectToneComponent::onPage(const t3k::Page<t3k::Tone>& page)
{
  requests_.clear();
  tones_.clear();
  images_.clear();
  selectedTone_ = -1;
  modelList_.clear();
  models_.updateContent();
  for (auto& t : page.data)
    if (playable(t)) tones_.push_back(t);  // a few results are aida-x / proteus / snapshot formats the engine cannot play
  images_.assign(tones_.size(), juce::Image());
  page_ = page.page;
  totalPages_ = page.totalPages;
  total_ = page.total;
  scrollY_ = 0.0f;
  if (tones_.empty()) message_ = favoritesOnly_ ? "No favourites of this kind yet" : "Nothing found";
  loadImages();
  relayout();
  repaint();
}

void SelectToneComponent::loadImages()
{
  requests_.clear();
  for (size_t i = 0; i < tones_.size(); ++i) {
    requests_.push_back(std::make_unique<ui::ImageLoader::Request>());
    const auto& imgs = tones_[i].images;
    if (imgs.isEmpty()) continue;
    ui::imageLoader().load(imgs[0], 256, *requests_.back(), scope_.wrap([this, i](const juce::Image& img) {
      if (i < images_.size()) {
        images_[i] = img;
        repaint();
      }
    }));
  }
}

void SelectToneComponent::selectTone(int index)
{
  if (index < 0 || index >= static_cast<int>(tones_.size())) return;
  selectedTone_ = index;
  modelList_.clear();
  models_.updateContent();
  relayout();
  repaint();
  if (demo_) return;
  const auto& tone = tones_[static_cast<size_t>(index)];
  const int id = ++modelRequestId_;
  loadingModels_ = true;
  t3k::client().listModels(tone.id, scope_.wrap([this, id](t3k::Result<juce::Array<t3k::Model>> r) {
    if (id != modelRequestId_) return;
    loadingModels_ = false;
    if (r.ok()) modelList_ = *r;
    else message_ = r.error.userMessage("Models");
    if (r.ok() && modelList_.isEmpty()) message_ = "This sound has no model the app can run (it needs an A2 NAM model or an IR)";
    models_.updateContent();
    if (modelList_.size() > 0) models_.selectRow(0);
    repaint();
  }), tone.format != "ir");
}

void SelectToneComponent::toggleFavorite(int index)
{
  if (demo_ || index < 0 || index >= static_cast<int>(tones_.size())) return;
  auto& t = tones_[static_cast<size_t>(index)];
  const bool wasFav = t.isFavorite;
  const int toneId = t.id;
  t.isFavorite = !wasFav;  // optimistic; reverted if the call fails
  repaint();
  auto done = scope_.wrap([this, toneId, wasFav](t3k::Result<t3k::Nothing> r) {
    if (r.ok()) return;
    for (auto& t2 : tones_)
      if (t2.id == toneId) t2.isFavorite = wasFav;
    message_ = r.error.userMessage("Favourite");
    repaint();
  });
  if (wasFav) t3k::client().unfavoriteTone(toneId, done);
  else t3k::client().favoriteTone(toneId, done);
}

void SelectToneComponent::useSelected()
{
  if (selectedTone_ < 0 || selectedTone_ >= static_cast<int>(tones_.size())) return;
  const int m = models_.getSelectedRow();
  if (m < 0 || m >= modelList_.size()) return;
  const auto& tone = tones_[static_cast<size_t>(selectedTone_)];
  session_.assignModel(target_, tone, modelList_[m]);  // NAM or IR: the session loads it by the sound's own kind
  if (onClose) onClose();
}

// --- layout & hit testing ------------------------------------------------------

void SelectToneComponent::relayout()
{
  const int W = getWidth(), H = getHeight();
  if (W <= 0 || H <= 0) return;
  const bool showDetail = selectedTone_ >= 0;
  const int contentR = W - (showDetail ? kDetailW : 0);

  backRect_ = {kPad, 18, 44, 40};
  titleArea_ = {kPad + 56, 18, 520, 40};
  sortBox_.setBounds(contentR - kPad - 190, 22, 190, 34);

  searchBox_.setBounds(kPad, 72, contentR - 2 * kPad, 46);

  // chips: favourites first, then the categories
  int x = kPad;
  const int cy = 130, ch = 36;
  const auto font = theme::ui(13.0f);
  favChip_ = {x, cy, 112, ch};
  x += favChip_.getWidth() + 12;
  for (auto& c : chips_) {
    const int w = static_cast<int>(textWidth(font, c.label)) + 34;
    c.r = {x, cy, w, ch};
    x += w + 10;
  }
  countRect_ = {contentR - kPad - 200, cy, 200, ch};

  gridRect_ = {kPad, 182, contentR - 2 * kPad, H - 182 - 58};
  cols_ = juce::jmax(1, (gridRect_.getWidth() + kCardGap) / (kMinCardW + kCardGap));

  detailRect_ = showDetail ? juce::Rectangle<int>(W - kDetailW, 0, kDetailW, H) : juce::Rectangle<int>();
  if (showDetail) {
    auto d = detailRect_.reduced(28, 0);
    d.removeFromTop(20);
    d.removeFromTop(268);  // image, title block, stats, description (painted)
    auto buttons = d.removeFromBottom(44).withTrimmedBottom(4);
    d.removeFromBottom(14);
    openButton_.setBounds(buttons.removeFromRight(170));
    buttons.removeFromRight(10);
    useButton_.setBounds(buttons);
    models_.setBounds(d);
  }
  models_.setVisible(showDetail && searchBox_.isVisible());
  useButton_.setVisible(showDetail && searchBox_.isVisible());
  openButton_.setVisible(showDetail && searchBox_.isVisible());
  poweredBy_.setBounds(kPad, H - 38, 180, 24);  // credit stays bottom-left of the grid
  poweredBy_.setVisible(true);

  auto ov = getLocalBounds().withTrimmedTop(80).reduced(W / 4, 0).withHeight(300);
  overlayText_.setBounds(ov.removeFromTop(90));
  connectButton_.setBounds(ov.removeFromTop(42).withSizeKeepingCentre(240, 42));
  keyBox_.setBounds(ov.removeFromTop(38));
  ov.removeFromTop(10);
  keySave_.setBounds(ov.removeFromTop(34).withSizeKeepingCentre(130, 34));
  clampScroll();
}

void SelectToneComponent::resized() { relayout(); }

juce::Rectangle<int> SelectToneComponent::cardRect(int index) const
{
  const int cardW = (gridRect_.getWidth() - (cols_ - 1) * kCardGap) / cols_;
  const int row = index / cols_, col = index % cols_;
  return {gridRect_.getX() + col * (cardW + kCardGap), gridRect_.getY() + row * (kCardH + kCardGap) - static_cast<int>(scrollY_), cardW, kCardH};
}

int SelectToneComponent::cardAt(juce::Point<int> p) const
{
  if (!gridRect_.contains(p)) return -1;
  for (int i = 0; i < static_cast<int>(tones_.size()); ++i)
    if (cardRect(i).contains(p)) return i;
  return -1;
}

void SelectToneComponent::clampScroll()
{
  const int rows = (static_cast<int>(tones_.size()) + cols_ - 1) / juce::jmax(1, cols_);
  const float content = static_cast<float>(rows * (kCardH + kCardGap));
  scrollY_ = juce::jlimit(0.0f, std::max(0.0f, content - static_cast<float>(gridRect_.getHeight())), scrollY_);
}

void SelectToneComponent::mouseWheelMove(const juce::MouseEvent& e, const juce::MouseWheelDetails& d)
{
  if (!gridRect_.contains(e.getPosition())) return;
  scrollY_ -= d.deltaY * 420.0f;
  clampScroll();
  repaint();
}

void SelectToneComponent::mouseMove(const juce::MouseEvent& e)
{
  const auto p = e.getPosition();
  bool hand = backRect_.contains(p) || favChip_.contains(p) || nextRect_.contains(p) || cardAt(p) >= 0;
  for (auto& c : chips_) hand = hand || c.r.contains(p);
  for (auto& h : pageHits_) hand = hand || h.r.contains(p);
  setMouseCursor(hand ? juce::MouseCursor::PointingHandCursor : juce::MouseCursor::NormalCursor);
}

void SelectToneComponent::mouseDown(const juce::MouseEvent& e)
{
  const auto p = e.getPosition();
  if (backRect_.contains(p)) { if (onClose) onClose(); return; }
  if (!searchBox_.isVisible()) return;

  if (favChip_.contains(p)) {
    favoritesOnly_ = !favoritesOnly_;
    scheduleSearch();
    repaint();
    return;
  }
  for (auto& c : chips_)
    if (c.r.contains(p)) {
      c.on = !c.on;
      scheduleSearch();
      repaint();
      return;
    }
  for (auto& h : pageHits_)
    if (h.r.contains(p)) {
      page_ = h.page;
      runSearch();
      return;
    }
  if (nextRect_.contains(p) && page_ < totalPages_) {
    ++page_;
    runSearch();
    return;
  }
  const int i = cardAt(p);
  if (i >= 0) {
    const auto r = cardRect(i);
    if (p.x > r.getRight() - 44 && p.y < r.getY() + 44) toggleFavorite(i);
    else selectTone(i);
  }
}

void SelectToneComponent::mouseDoubleClick(const juce::MouseEvent& e)
{
  const int i = cardAt(e.getPosition());
  if (i >= 0) {
    selectTone(i);
    if (!modelList_.isEmpty()) useSelected();
  }
}

bool SelectToneComponent::keyPressed(const juce::KeyPress& k)
{
  if (k == juce::KeyPress::escapeKey) {
    if (onClose) onClose();
    return true;
  }
  return false;
}

// --- painting --------------------------------------------------------------------

void SelectToneComponent::paintCard(juce::Graphics& g, int index, juce::Rectangle<int> r)
{
  const auto& t = tones_[static_cast<size_t>(index)];
  const auto rf = r.toFloat();
  const bool selected = index == selectedTone_;
  g.setColour(theme::card);
  g.fillRoundedRectangle(rf, 12.0f);
  g.setColour(selected ? theme::accent : theme::line);
  g.drawRoundedRectangle(rf.reduced(0.5f), 12.0f, selected ? 2.0f : 1.0f);

  // cover
  const juce::Rectangle<float> art(rf.getX() + 14.0f, rf.getY() + 14.0f, 122.0f, 122.0f);
  juce::Path clip;
  clip.addRoundedRectangle(art, 9.0f);
  g.saveState();
  g.reduceClipRegion(clip);
  const auto& img = images_[static_cast<size_t>(index)];
  if (img.isValid()) {
    g.drawImage(img, art, juce::RectanglePlacement::fillDestination);
  } else {
    const auto hue = static_cast<float>((t.id * 37) % 360) / 360.0f;
    g.setGradientFill(juce::ColourGradient(juce::Colour::fromHSV(hue, 0.35f, 0.42f, 1.0f), art.getX(), art.getY(),
                                           juce::Colour::fromHSV(hue, 0.45f, 0.20f, 1.0f), art.getRight(), art.getBottom(), false));
    g.fillRect(art);
    g.setColour(juce::Colours::white.withAlpha(0.35f));
    g.setFont(theme::ui(34.0f, true));
    g.drawText(t3k::gearLabel(t.gear).substring(0, 1).toUpperCase(), art, juce::Justification::centred);
  }
  g.restoreState();

  const float tx = rf.getX() + 152.0f;
  const float tw = rf.getWidth() - 152.0f - 40.0f;
  g.setColour(theme::text);
  g.setFont(theme::ui(14.5f, true));
  g.drawFittedText(t.title, juce::Rectangle<float>(tx, rf.getY() + 12.0f, tw, 40.0f).toNearestInt(), juce::Justification::topLeft, 2, 0.9f);

  float y = rf.getY() + 60.0f;
  g.setColour(theme::muted);
  g.setFont(theme::ui(12.5f));
  const auto gearText = t3k::gearLabel(t.gear);
  g.drawText(gearText, juce::Rectangle<float>(tx, y, 130.0f, 19.0f), juce::Justification::centredLeft);
  float bx = tx + std::min(textWidth(theme::ui(12.5f), gearText), 130.0f) + 10.0f, bw = 0.0f;
  drawBadge(g, bx, y, t.format == "ir" ? "IR" : "NAM", bw);
  bx += bw + 6.0f;
  if (t.format != "ir") drawBadge(g, bx, y, "A2", bw);

  y += 28.0f;
  drawDownloadIcon(g, tx, y + 2.0f);
  g.setColour(theme::muted);
  g.setFont(theme::ui(12.5f));
  const auto dl = compactCount(t.downloadsCount);
  g.drawText(dl, juce::Rectangle<float>(tx + 17.0f, y, 80.0f, 17.0f), juce::Justification::centredLeft);
  const float fx = tx + 17.0f + textWidth(theme::ui(12.5f), dl) + 18.0f;
  drawFolderIcon(g, fx, y + 2.0f);
  g.drawText(juce::String(t.format == "ir" ? t.irsCount : t.modelsCount), juce::Rectangle<float>(fx + 17.0f, y, 50.0f, 17.0f), juce::Justification::centredLeft);

  y += 26.0f;
  const auto creator = t.user.creatorName();
  g.setColour(juce::Colour(0xff3a342d));
  g.fillEllipse(tx, y, 20.0f, 20.0f);
  g.setColour(theme::text);
  g.setFont(theme::ui(11.0f, true));
  g.drawText(creator.substring(0, 1).toUpperCase(), juce::Rectangle<float>(tx, y, 20.0f, 20.0f), juce::Justification::centred);
  g.setFont(theme::ui(12.5f));
  const float nameW = std::min(textWidth(theme::ui(12.5f), creator), tw - 90.0f);
  g.drawText(creator, juce::Rectangle<float>(tx + 28.0f, y, nameW + 2.0f, 20.0f), juce::Justification::centredLeft);
  float cx = tx + 28.0f + nameW + 8.0f;
  if (t.user.isVerified) {
    drawCheck(g, cx, y + 4.0f);
    cx += 18.0f;
  }
  g.setColour(theme::muted);
  g.drawText(ageText(t.publishedAt), juce::Rectangle<float>(cx, y, 50.0f, 20.0f), juce::Justification::centredLeft);

  // favourite heart
  const auto hp = heartPath({rf.getRight() - 34.0f, rf.getY() + 14.0f, 18.0f, 16.0f});
  if (t.isFavorite) {
    g.setColour(theme::danger);
    g.fillPath(hp);
  } else {
    g.setColour(theme::muted.withAlpha(0.7f));
    g.strokePath(hp, juce::PathStrokeType(1.3f));
  }
}

void SelectToneComponent::paintPagination(juce::Graphics& g)
{
  pageHits_.clear();
  nextRect_ = {};
  if (totalPages_ <= 1 || tones_.empty()) return;

  std::set<int> pages{1, totalPages_};
  for (int p = page_ - 1; p <= page_ + 1; ++p)
    if (p >= 1 && p <= totalPages_) pages.insert(p);
  if (page_ <= 3)
    for (int p = 1; p <= std::min(4, totalPages_); ++p) pages.insert(p);
  if (page_ >= totalPages_ - 2)
    for (int p = std::max(1, totalPages_ - 3); p <= totalPages_; ++p) pages.insert(p);

  const int contentR = gridRect_.getRight();
  const int y = getHeight() - 52, h = 34;
  std::vector<std::pair<int, int>> items;  // page (0 = ellipsis), width
  int prev = 0;
  int total = 0;
  for (int p : pages) {
    if (prev != 0 && p - prev > 1) { items.push_back({0, 22}); total += 28; }
    const int w = juce::jmax(38, static_cast<int>(textWidth(theme::ui(13.0f), juce::String(p))) + 22);
    items.push_back({p, w});
    total += w + 6;
    prev = p;
  }
  total += 44;
  int x = contentR - total;
  g.setFont(theme::ui(13.0f));
  for (auto& it : items) {
    if (it.first == 0) {
      g.setColour(theme::muted);
      g.drawText("...", x, y, it.second, h, juce::Justification::centred);
      x += it.second + 6;
      continue;
    }
    const juce::Rectangle<int> r(x, y, it.second, h);
    const bool cur = it.first == page_;
    g.setColour(cur ? theme::accent : theme::line);
    g.drawRoundedRectangle(r.toFloat().reduced(0.5f), 7.0f, cur ? 1.8f : 1.0f);
    g.setColour(cur ? theme::text : theme::muted);
    g.drawText(juce::String(it.first), r, juce::Justification::centred);
    pageHits_.push_back({it.first, r});
    x += it.second + 6;
  }
  nextRect_ = {x + 4, y, 34, h};
  g.setColour(page_ < totalPages_ ? theme::text : theme::muted.withAlpha(0.4f));
  juce::Path arrow;
  arrow.startNewSubPath(nextRect_.getX() + 8.0f, nextRect_.getCentreY());
  arrow.lineTo(nextRect_.getRight() - 8.0f, nextRect_.getCentreY());
  arrow.startNewSubPath(nextRect_.getRight() - 15.0f, nextRect_.getCentreY() - 6.0f);
  arrow.lineTo(nextRect_.getRight() - 8.0f, nextRect_.getCentreY());
  arrow.lineTo(nextRect_.getRight() - 15.0f, nextRect_.getCentreY() + 6.0f);
  g.strokePath(arrow, juce::PathStrokeType(1.6f));
}

void SelectToneComponent::paintDetail(juce::Graphics& g)
{
  if (detailRect_.isEmpty() || selectedTone_ < 0 || selectedTone_ >= static_cast<int>(tones_.size())) return;
  const auto& t = tones_[static_cast<size_t>(selectedTone_)];
  g.setColour(theme::topbar);
  g.fillRect(detailRect_);
  g.setColour(theme::line);
  g.drawVerticalLine(detailRect_.getX(), 0.0f, static_cast<float>(getHeight()));

  auto d = detailRect_.reduced(28, 0);
  d.removeFromTop(20);
  const juce::Rectangle<float> art(static_cast<float>(d.getX()), static_cast<float>(d.getY()), 128.0f, 128.0f);
  juce::Path clip;
  clip.addRoundedRectangle(art, 10.0f);
  g.saveState();
  g.reduceClipRegion(clip);
  const auto& img = images_[static_cast<size_t>(selectedTone_)];
  if (img.isValid()) {
    g.drawImage(img, art, juce::RectanglePlacement::fillDestination);
  } else {
    const auto hue = static_cast<float>((t.id * 37) % 360) / 360.0f;
    g.setGradientFill(juce::ColourGradient(juce::Colour::fromHSV(hue, 0.35f, 0.42f, 1.0f), art.getX(), art.getY(),
                                           juce::Colour::fromHSV(hue, 0.45f, 0.20f, 1.0f), art.getRight(), art.getBottom(), false));
    g.fillRect(art);
  }
  g.restoreState();

  auto txt = juce::Rectangle<int>(d.getX() + 144, d.getY(), d.getWidth() - 144, 128);
  g.setColour(theme::text);
  g.setFont(theme::ui(16.0f, true));
  g.drawFittedText(t.title, txt.removeFromTop(60), juce::Justification::topLeft, 3, 0.9f);
  g.setColour(theme::muted);
  g.setFont(theme::ui(12.5f));
  g.drawFittedText("by " + t.user.creatorName() + (t.user.isVerified ? "  (verified)" : ""), txt.removeFromTop(20), juce::Justification::centredLeft, 1);
  g.drawFittedText(t3k::licenseLabel(t.license), txt.removeFromTop(20), juce::Justification::centredLeft, 1);
  g.drawFittedText(t3k::gearLabel(t.gear) + "  -  " + ageText(t.publishedAt), txt.removeFromTop(20), juce::Justification::centredLeft, 1);

  g.setFont(theme::ui(12.5f));
  g.setColour(theme::muted);
  g.drawText(compactCount(t.downloadsCount) + " downloads   -   " + t.modelCountLabel() + "   -   " + compactCount(t.favoritesCount) + " favourites",
             d.getX(), d.getY() + 140, d.getWidth(), 22, juce::Justification::centredLeft);
  g.drawFittedText(t.description, juce::Rectangle<int>(d.getX(), d.getY() + 168, d.getWidth(), 80), juce::Justification::topLeft, 4, 1.0f);

  if (loadingModels_) {
    g.setColour(theme::accent);
    g.drawText("Loading models...", models_.getBounds(), juce::Justification::centred);
  }
}

void SelectToneComponent::paint(juce::Graphics& g)
{
  g.fillAll(theme::app);
  const bool usable = searchBox_.isVisible();

  // header
  g.setColour(theme::text);
  juce::Path back;
  back.startNewSubPath(static_cast<float>(backRect_.getX() + 26), static_cast<float>(backRect_.getCentreY()));
  back.lineTo(static_cast<float>(backRect_.getX() + 8), static_cast<float>(backRect_.getCentreY()));
  back.startNewSubPath(static_cast<float>(backRect_.getX() + 16), static_cast<float>(backRect_.getCentreY() - 8));
  back.lineTo(static_cast<float>(backRect_.getX() + 8), static_cast<float>(backRect_.getCentreY()));
  back.lineTo(static_cast<float>(backRect_.getX() + 16), static_cast<float>(backRect_.getCentreY() + 8));
  g.strokePath(back, juce::PathStrokeType(2.0f, juce::PathStrokeType::curved, juce::PathStrokeType::rounded));
  g.setFont(theme::ui(22.0f, true));
  g.drawText("SELECT TONE", titleArea_.withWidth(190), juce::Justification::centredLeft);
  g.setColour(juce::Colour(0xff2a2520));
  const auto chipText = juce::String(blockTitle(target_));
  const int chipW = static_cast<int>(textWidth(theme::ui(12.5f, true), chipText)) + 26;
  const juce::Rectangle<float> tag(static_cast<float>(titleArea_.getX() + 200), 28.0f, static_cast<float>(chipW), 24.0f);
  g.fillRoundedRectangle(tag, 12.0f);
  g.setColour(theme::accent);
  g.setFont(theme::ui(12.5f, true));
  g.drawText(chipText, tag, juce::Justification::centred);

  if (!usable) {
    if (message_.isNotEmpty()) {
      g.setColour(theme::accent);
      g.setFont(theme::ui(13.0f));
      g.drawFittedText(message_, getLocalBounds().withTrimmedTop(420).reduced(getWidth() / 4, 0).withHeight(60), juce::Justification::centred, 3);
    }
    return;
  }

  // chips
  auto drawChip = [&g](juce::Rectangle<int> r, const juce::String& label, bool on, bool heart) {
    const auto rf = r.toFloat();
    g.setColour(on ? theme::accent.withAlpha(0.16f) : juce::Colour(0xff1d1a16));
    g.fillRoundedRectangle(rf, rf.getHeight() * 0.5f);
    g.setColour(on ? theme::accent : theme::line);
    g.drawRoundedRectangle(rf.reduced(0.5f), rf.getHeight() * 0.5f, on ? 1.6f : 1.0f);
    g.setColour(on ? theme::text : theme::muted);
    g.setFont(theme::ui(13.0f));
    auto textR = r;
    if (heart) {
      const auto hp = heartPath({rf.getX() + 16.0f, rf.getCentreY() - 7.0f, 15.0f, 14.0f});
      if (on) g.fillPath(hp); else g.strokePath(hp, juce::PathStrokeType(1.3f));
      textR = textR.withTrimmedLeft(24);
    }
    g.drawText(label, textR, juce::Justification::centred);
  };
  drawChip(favChip_, "Favourites", favoritesOnly_, true);
  for (auto& c : chips_) drawChip(c.r, c.label, c.on, false);
  g.setColour(theme::muted);
  g.setFont(theme::ui(12.5f));
  if (total_ > 0 && !tones_.empty()) g.drawText(compactCount(total_) + " sounds", countRect_, juce::Justification::centredRight);

  // grid
  g.saveState();
  g.reduceClipRegion(gridRect_);
  for (int i = 0; i < static_cast<int>(tones_.size()); ++i) {
    const auto r = cardRect(i);
    if (r.getBottom() < gridRect_.getY() || r.getY() > gridRect_.getBottom()) continue;
    paintCard(g, i, r);
  }
  g.restoreState();

  if (loadingList_ && tones_.empty()) {
    g.setColour(theme::muted);
    g.setFont(theme::ui(14.0f));
    g.drawText("Loading...", gridRect_, juce::Justification::centred);
  } else if (message_.isNotEmpty() && tones_.empty()) {
    g.setColour(theme::accent);
    g.setFont(theme::ui(14.0f));
    g.drawFittedText(message_, gridRect_.reduced(40), juce::Justification::centred, 3);
  }

  paintPagination(g);
  paintDetail(g);
}
