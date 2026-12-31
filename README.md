# SpacesOS

SpacesOS is an experimental desktop for NixOS, built around the places you work and the people you work with. Each **Space** has its own windows. In a shared Space, two people can work on the same canvas while looking at different parts of it.

## Try multiplayer on one computer

The [Open Studio preview](session/kwin/openstudio/NETWORK.md) runs two desktops in windows inside your current session. Each has its own Home, pointer and view of a shared print studio called **Ithos**. Both connect to a temporary service on your computer. The preview uses sample data and leaves your login settings alone.

You’ll need **x86-64 Linux**, Git, Nix with flakes available, and a graphical Wayland session with working EGL. From a terminal in that session, run

```sh
git clone --single-branch https://github.com/mattatgit/SpacesOS.git
cd SpacesOS
scripts/spaces-kwin --open-studio-network
```

The first launch downloads or builds the desktop dependencies. Keep the terminal open.

1. On one desktop, choose **All** and pick up the pink **Folds** print.
2. Switch to the other window, edit the sleeve title and press Return. Place the print on the first desktop. Both changes should appear for both people.
3. Click the other person’s portrait in **All** to visit them once. Pan away again. Each person keeps their own view.

Choose **Exit both desktops** or close either window to discard the session. To stop a stuck preview, run `scripts/spaces-kwin --stop` in a second terminal from the same checkout.

For a single desktop, run `scripts/spaces-kwin`. The [KWin guide](session/kwin/README.md) covers the available previews. Use sample content only. The nested desktop is a development environment and provides no security isolation.

## Other ways to test

- **Linux without a desktop** — Run the [Core network and service tests](core/openstudio/NETWORK.md#reproduce-the-checks) with Python 3.11+ and `cryptography` 40+. These checks use local processes.
- **ARM64 Linux** — The nested preview also has experimental `aarch64-linux` packages. Follow the [Linux guest build checks](core/openstudio/TWO-MACHINE.md#packaging-decision-for-architecture--design) before trying graphics. Rendering on an Apple Silicon Mac’s Linux VM still needs verification.
- **Separate computers** — The [private network trial](session/kwin/openstudio/NETWORK.md#install--one-desktop-per-participant) requires manually verified devices and a private route. The local demo does not invite remote participants.

## Explore the desktop

The native Wayland shell uses Quickshell and Qt Quick. [Files](docs/files.md) brings recent documents and favourites into the sidebar. [Arlo](docs/arlo.md) can adjust settings from the dock. The preview uses a simulated assistant. [My Devices](docs/messaging.md) uses an encrypted Matrix chat to share files and text between your own devices.

When [reporting a problem](https://github.com/mattatgit/SpacesOS/issues), include the result of `git rev-parse --short HEAD`, the preview command, what you tried and what happened. Remove private information from any screenshots or logs.
