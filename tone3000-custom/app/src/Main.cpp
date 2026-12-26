#include <JuceHeader.h>

#include "MainComponent.h"
#include "SelfTest.h"
#include "t3k/Client.h"
#include "t3k/ImageLoader.h"

// Command line:
//   --demo               fake preset and library, no audio, no network (for screenshots)
//   --snapshot <png>     write a picture of the main window to <png> and quit
class Tone3000CustomApp : public juce::JUCEApplication {
public:
  const juce::String getApplicationName() override { return JUCE_APPLICATION_NAME_STRING; }
  const juce::String getApplicationVersion() override { return JUCE_APPLICATION_VERSION_STRING; }
  bool moreThanOneInstanceAllowed() override { return false; }

  void initialise(const juce::String& commandLine) override
  {
    const auto args = juce::StringArray::fromTokens(commandLine, true);
    client_ = std::make_unique<t3k::Client>();  // the shared TONE3000 client (t3k::client())

    const int t = args.indexOf("--selftest");
    if (t >= 0 && t + 3 < args.size()) {
      runSelfTest(juce::File(args[t + 1]), juce::File(args[t + 2]), juce::File(args[t + 3]), [this](bool ok) {
        setApplicationReturnValue(ok ? 0 : 1);
        quit();
      });
      return;
    }

    const int ka = args.indexOf("--knobaudit");
    if (ka >= 0 && ka + 3 < args.size()) {
      runKnobAudit(juce::File(args[ka + 1]), juce::File(args[ka + 2]), juce::File(args[ka + 3]), [this](bool ok) {
        setApplicationReturnValue(ok ? 0 : 1);
        quit();
      });
      return;
    }

    const int fp = args.indexOf("--formatprobe");
    if (fp >= 0 && fp + 1 < args.size()) {
      runFormatProbe(juce::File(args[fp + 1]), [this](bool) {
        setApplicationReturnValue(0);
        quit();
      });
      return;
    }

    const int a = args.indexOf("--apitest");
    if (a >= 0 && a + 1 < args.size()) {
      runApiTest(juce::File(args[a + 1]), [this](bool ok) {
        setApplicationReturnValue(ok ? 0 : 1);
        quit();
      });
      return;
    }

    imageLoader_ = std::make_unique<ui::ImageLoader>();  // cover art for the Select tone page
    window_ = std::make_unique<MainWindow>(getApplicationName(), args);

    const int i = args.indexOf("--snapshot");
    if (i >= 0 && i + 1 < args.size()) {
      const juce::File out(args[i + 1]);
      int delay = 900;
      for (auto& a : args)
        if (a.startsWith("--snapshot-delay=")) delay = a.fromFirstOccurrenceOf("=", false, false).getIntValue();
      juce::Timer::callAfterDelay(delay, [this, out] {
        if (auto* c = window_->getContentComponent()) {
          const auto img = c->createComponentSnapshot(c->getLocalBounds());
          out.getParentDirectory().createDirectory();
          juce::FileOutputStream stream(out);
          if (stream.openedOk()) {
            stream.setPosition(0);
            stream.truncate();
            juce::PNGImageFormat().writeImageToStream(img, stream);
          }
        }
        quit();
      });
    }
  }

  void shutdown() override
  {
    window_ = nullptr;
    imageLoader_ = nullptr;
    client_ = nullptr;
  }
  void systemRequestedQuit() override { quit(); }

private:
  class MainWindow : public juce::DocumentWindow {
  public:
    MainWindow(const juce::String& name, const juce::StringArray& args)
        : DocumentWindow(name, juce::Colour(0xff12100e), DocumentWindow::allButtons)
    {
      setUsingNativeTitleBar(true);
      setContentOwned(new MainComponent(args), true);
      setResizable(true, false);
      setResizeLimits(1280, 720, 4000, 3000);
      centreWithSize(getWidth(), getHeight());
      setVisible(true);
    }
    void closeButtonPressed() override { juce::JUCEApplication::getInstance()->systemRequestedQuit(); }
  };

  std::unique_ptr<t3k::Client> client_;
  std::unique_ptr<ui::ImageLoader> imageLoader_;
  std::unique_ptr<MainWindow> window_;
};

START_JUCE_APPLICATION(Tone3000CustomApp)
