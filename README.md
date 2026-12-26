# Spaces OS

Spaces OS is an experimental desktop for NixOS, organised around the different places you work and the people you work with.

A **Space** is a workspace with its own windows. Open Notes in **Home**, switch to a project Space and open Notes there too. Each window stays in the Space where you opened it. Switch back to Home and your first note is where you left it.

The longer-term goal is to let people work together in a Space, with control over what other people, apps and AI assistants can see and do there.

## The desktop today

The native Wayland desktop uses Quickshell and Qt Quick. You can switch Spaces from the dock, launch installed apps and adjust system settings from the menu bar.

- [Files](https://github.com/mattatgit/SpacesOS/blob/fcf0194aa9739c5cbc5e93c4dba7ee8d74f65f91/docs/files.md) brings recent files and favourites into the sidebar. Expand it to a full window and keep your selection and scroll position.
- [Arlo](https://github.com/mattatgit/SpacesOS/blob/fcf0194aa9739c5cbc5e93c4dba7ee8d74f65f91/docs/arlo.md) is a local assistant you can open from the dock. In Home, try “Add Firefox to Tools” or “Undo Tools”.
- [My Devices](https://github.com/mattatgit/SpacesOS/blob/fcf0194aa9739c5cbc5e93c4dba7ee8d74f65f91/docs/messaging.md) uses an encrypted Matrix chat to send text, images and documents between your own devices.

## Explore the prototype

Spaces OS is in active development. The `main` branch contains the original design and architecture documents. The [working desktop](https://github.com/mattatgit/SpacesOS/tree/fcf0194aa9739c5cbc5e93c4dba7ee8d74f65f91) is available on development branches.

Start with the [KWin preview](https://github.com/mattatgit/SpacesOS/blob/fcf0194aa9739c5cbc5e93c4dba7ee8d74f65f91/session/kwin/README.md) to run Spaces OS in a window inside an existing Wayland session. It uses sample apps and a simulated Arlo, and leaves your login settings unchanged.

The [desktop guide](https://github.com/mattatgit/SpacesOS/blob/fcf0194aa9739c5cbc5e93c4dba7ee8d74f65f91/docs/desktop-shell.md) covers the GNOME launcher and standalone login. Follow the [open pull requests](https://github.com/mattatgit/SpacesOS/pulls) for ongoing work.
