import Cocoa
import FlutterMacOS

class MainFlutterWindow: NSWindow {
  override var canBecomeKey: Bool { true }
  override var canBecomeMain: Bool { true }

  override func awakeFromNib() {
    let flutterViewController = FlutterViewController()
    flutterViewController.backgroundColor = .clear
    contentViewController = flutterViewController
    styleMask = .borderless
    isOpaque = false
    backgroundColor = .clear
    hasShadow = true
    setContentSize(NSSize(width: 408, height: 248))
    center()

    RegisterGeneratedPlugins(registry: flutterViewController)
    super.awakeFromNib()
  }
}
