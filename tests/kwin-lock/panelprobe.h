// SPDX-License-Identifier: GPL-2.0-or-later
// VM only. This empty scene item has no image, size or repaint loop.
// In the pinned KWin compositor, scene->frame() follows output->present().
// Tag the actual OutputFrame there, then match it to the render loop's
// presentation timestamp. A draw timestamp alone cannot date submission.
namespace KWin {
class PanelProbe final : public Item {
    struct Submission final : PresentationFeedback {
        const std::chrono::steady_clock::time_point submitted = std::chrono::steady_clock::now();

        void presented(OutputFrame *, std::chrono::nanoseconds flip, PresentationMode,
                       PresentationFeedbackFlags) override
        {
            if (ScreenLocker::KSldApp::self()->lockState() == ScreenLocker::KSldApp::Unlocked) return;
            qWarning() << "TEST outstanding frame" << flip.count()
                << std::chrono::duration_cast<std::chrono::microseconds>(submitted.time_since_epoch()).count();
        }
    };

    void handleFramePainted(SceneView *, LogicalOutput *output, OutputFrame *frame,
                            std::chrono::milliseconds) override
    {
        if (frame && output && output->backendOutput()
            && output->backendOutput()->name() == QStringLiteral("Virtual-1")
            && ScreenLocker::KSldApp::self()->lockState() == ScreenLocker::KSldApp::Unlocked)
            frame->addFeedback(std::make_shared<Submission>(), {});
    }

public:
    PanelProbe() : Item(kwinApp()->scene()->overlayItem()) {}
};
}
