# File Drop

File Drop is a standalone desktop app based on [LocalSend v1.17.0](https://github.com/localsend/localsend/releases/tag/v1.17.0). This preview uses the LocalSend release packaged for the repository’s NixOS revision and inherits its downstream patches.

## Try it on NixOS

From the SpacesOS checkout:

```sh
nix --extra-experimental-features 'nix-command flakes' run path:.#file-drop-demo
```

Drag one or more files from Files onto the window. The native file drop is real and the app reads file metadata through LocalSend’s converter. The demo shows a four-second simulated send with progress and a result. It calls the Framework’s simulated peer **MacBook**. Set `FILE_DROP_PEER_NAME` to preview another name.

Closing the window keeps the process alive. Run the launch command again to bring it back. Quit with `Ctrl+Q` while the window is focused before changing the demo scenario.

| Environment variable | Preview |
| --- | --- |
| `FILE_DROP_DEMO=unpaired` | Starts at **Pair a computer**. Pairing lasts for the demo process. |
| `FILE_DROP_DEMO=offline` | Shows the peer offline on launch. |
| `FILE_DROP_DEMO=failure` | A file drop shows progress before displaying **Couldn’t send**. |

Run `path:.#file-drop` with the same Nix command for the normal, unpaired entry point. Real pairing, network transfer, and background receiving are Task 2.

## macOS

With Flutter 3.29.3, Xcode, and CocoaPods installed, open a terminal in `file-drop/app` and run:

```sh
flutter pub get
flutter run -d macos -t lib/file_drop_demo.dart
```

The Mac demo displays **Framework** by default. Use `Command+Q` to quit. The Mac runner is prepared for this preview and needs verification on a Mac.

## Task 2 integration

Replace `UnpairedConnection` in [`app/lib/main.dart`](app/lib/main.dart) with an app-owned implementation of [`FileDropConnection`](app/lib/file_drop/connection.dart). Store the paired device’s identity, resolve it to a LocalSend `Device`, and report reachability changes through the connection. The window hands `send` a batch of LocalSend `CrossFile` objects that are ready for the transfer layer.

Reuse [`SendNotifier.startSession`](app/lib/provider/network/send_provider.dart), [`progressProvider`](app/lib/provider/progress_provider.dart), and [`serverProvider`](app/lib/provider/network/server/server_provider.dart). Map session completion and errors to the connection’s progress stream. Start the receive server with the connection and keep it running while the native window is hidden. The compact app needs a receive policy scoped to the paired identity and a destination for saved files.
