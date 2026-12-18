# Wormhole

A standalone macOS and NixOS app based on LocalSend 1.17.0.

## Framework

Run these commands in Terminal on this Framework. The two firewall commands allow discovery and incoming files until the next firewall reload.

```sh
sudo nixos-firewall-tool open udp 53318
sudo nixos-firewall-tool open tcp 53318
cd /home/matt/Projects/SpacesOS
nix --extra-experimental-features 'nix-command flakes' run path:.#wormhole
```

For permanent access on this Framework, add the following to the NixOS configuration and rebuild. Replace the interface name when using another machine.

```nix
networking.firewall.interfaces.wlp192s0 = {
  allowedUDPPorts = [ 53318 ];
  allowedTCPPorts = [ 53318 ];
};
```

## Mac

Download the **Wormhole-macOS** artifact from the green **Wormhole macOS** Actions run for the same Git revision. Unzip the artifact and its inner ZIP, move **Wormhole.app** to Applications, then open it. Allow local network access when macOS prompts. This development build uses ad hoc signing. If macOS requires individual approval, use **System Settings → Privacy & Security → Open Anyway** for this app.

With Xcode, CocoaPods and rustup installed, double-click **Build Wormhole.command** in the source folder to build and open the app locally. It downloads the pinned Flutter 3.29.3 SDK on first launch. The resulting bundle is in `app/build/macos/Build/Products/Release/Wormhole.app`.

## Pair and send

Open Wormhole on both computers on the same Wi-Fi. Choose **Pair a computer** on either screen, click the other computer’s name, compare all four groups of characters and click **Approve** on both screens. Drop one or more files onto either window. **Sent** follows the receiver’s confirmation. Open Downloads with **Show in folder**. Existing names gain a numbered suffix.

Focus the paired window and paste or type up to 100,000 Unicode characters. Press Enter or click **Send**. Shift+Enter inserts a line break. The receiving window shows a short preview and **Copy** puts the entire original message on the clipboard. Each arrival resets **Copied** to **Copy**, even for identical text. The latest received text stays in memory while Wormhole is running, including when the window is closed. If a draft is open, it returns after copying the message. Typing also resumes the draft. Both computers need the Wormhole update for text.

The dot is green when the peer is online and red when it is offline. Hover over the dot and click the X to hide the window and keep receiving. Reopen from the Dock on Mac or repeat the launch command on the Framework. Quit with ⌘Q on Mac or Ctrl+Q on Linux. Click the paired computer’s name for **Forget device**. An offline peer learns about revocation on its next authenticated connection.

## Check the handoff

1. Send a small file in each direction and compare its contents. Send the same filename again and check both copies.
2. Close the receiving window, send a file, reopen and choose **Show in folder**.
3. Sleep and wake one machine, wait for the green dot, then send again.
4. Interrupt Wi-Fi during a large transfer. Restore Wi-Fi and click **Retry**. Check the finished file and the existing downloads.
5. Forget on one screen and verify both return to **Pair a computer**. Another send requires fresh approval on both.

## Integration

The Flutter drop window uses `app/lib/file_drop/real_connection.dart`. The reusable Dart service in `app/lib/file_drop/lan/` owns discovery, identity, acceptance, retries and delivery. Each installation stores its LocalSend TLS identity and one agreement in its private application-support directory. The LocalSend favourite contains the pinned certificate fingerprint and last known endpoint. Advertised names and addresses are discovery hints. Both approvals bind a fresh shared grant to the two certificates, and each outgoing control request and upload checks the actual TLS peer. The receiver validates the grant before accepting a LocalSend v2 session and acknowledges only after publishing the completed file.

With dependencies installed in `file-drop/app`, run `dart tool/lan_check.dart` on a multicast-capable interface that permits local multicast loopback. The check creates temporary identities, files and ports. The development simulation remains available separately through the `file-drop-demo` Nix target or Flutter entry point `lib/file_drop_demo.dart`.
