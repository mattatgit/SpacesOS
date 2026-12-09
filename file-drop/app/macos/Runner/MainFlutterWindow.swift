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

    let desktop = FlutterMethodChannel(name: "file-drop/desktop", binaryMessenger: flutterViewController.engine.binaryMessenger)
    desktop.setMethodCallHandler { call, result in
      if call.method == "computerName" {
        result(Host.current().localizedName)
      } else {
        result(FlutterMethodNotImplemented)
      }
    }
    RegisterGeneratedPlugins(registry: flutterViewController)
    super.awakeFromNib()
  }
}
