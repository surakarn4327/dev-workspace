#pragma once

#include <JuceHeader.h>

#include <memory>
#include <vector>

#include "Session.h"
#include "Theme.h"
#include "t3k/AuthFlow.h"
#include "t3k/Client.h"
#include "t3k/ImageLoader.h"

// Full-screen "Select tone" page: search, gear categories, a grid of cards with cover art,
// download and model counts, creator and age, page numbers. Pick a card to see its models, then
// Use. Sounds are downloaded only when you press Use (TONE3000 API terms).
class SelectToneComponent : public juce::Component, private juce::ChangeListener, private juce::Timer {
public:
  SelectToneComponent(Session& session, bool demo);
  ~SelectToneComponent() override;

  void openFor(int block);  // block that "Use" loads into (a NAM pedal/amp or the cab)
  std::function<void()> onClose;

  void paint(juce::Graphics&) override;
  void resized() override;
  void mouseDown(const juce::MouseEvent&) override;
  void mouseMove(const juce::MouseEvent&) override;
  void mouseWheelMove(const juce::MouseEvent&, const juce::MouseWheelDetails&) override;
  void mouseDoubleClick(const juce::MouseEvent&) override;
  bool keyPressed(const juce::KeyPress&) override;

private:
  struct Chip {
    juce::String label, gear;
    bool on = false;
    juce::Rectangle<int> r;
  };
  class ModelsModel;

  void changeListenerCallback(juce::ChangeBroadcaster*) override;
  void timerCallback() override;

  bool connected() const;
  static bool playable(const t3k::Tone& t) { return t.format == "nam" || t.format == "ir"; }  // the engine runs NAM and IR only
  void applyTargetDefaults();
  void relayout();
  void updateOverlay();
  void scheduleSearch();
  void runSearch();
  void onPage(const t3k::Page<t3k::Tone>& page);
  void selectTone(int index);
  void useSelected();
  void toggleFavorite(int index);
  void startConnect();
  void loadImages();
  void clampScroll();
  int cardAt(juce::Point<int> p) const;
  juce::Rectangle<int> cardRect(int index) const;
  void paintCard(juce::Graphics&, int index, juce::Rectangle<int> r);
  void paintDetail(juce::Graphics&);
  void paintPagination(juce::Graphics&);

  Session& session_;
  bool demo_;
  int target_ = kAmp;  // every position accepts NAM and IR, so the list always shows both
  bool favoritesOnly_ = false;

  std::vector<Chip> chips_;
  juce::Rectangle<int> backRect_, favChip_, titleArea_, gridRect_, detailRect_, countRect_;
  struct PageHit { int page; juce::Rectangle<int> r; };
  std::vector<PageHit> pageHits_;
  juce::Rectangle<int> nextRect_;

  juce::TextEditor searchBox_;
  juce::ComboBox sortBox_;
  juce::ListBox models_{"models"};
  std::unique_ptr<ModelsModel> modelsModel_;
  juce::TextButton useButton_{"Use"}, openButton_{"Open on TONE3000"}, connectButton_{"Connect to TONE3000"}, keySave_{"Save key"};
  juce::TextEditor keyBox_;
  juce::Label overlayText_;
  juce::HyperlinkButton poweredBy_{"Powered by TONE3000", juce::URL("https://www.tone3000.com")};

  std::vector<t3k::Tone> tones_;
  std::vector<juce::Image> images_;
  std::vector<std::unique_ptr<ui::ImageLoader::Request>> requests_;
  juce::Array<t3k::Model> modelList_;
  int page_ = 1, totalPages_ = 0, total_ = 0, selectedTone_ = -1, cols_ = 1;
  float scrollY_ = 0.0f;
  bool loadingList_ = false, loadingModels_ = false;
  int requestId_ = 0, modelRequestId_ = 0;
  juce::String message_;

  std::unique_ptr<t3k::AuthFlow> authFlow_;
  t3k::AsyncScope scope_;
  friend class ModelsModel;
};
