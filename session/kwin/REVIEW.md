# KWin 1 integration review · #56

This branch integrates the everyday shell from #57 with the candidate work from #36 and #37. Review it as a nested experiment. The everyday system remains on labwc. Never run the everyday finish command on this branch. See the [walkthrough, checks and exit commands](README.md).

## Architecture and Design

- The same Quickshell components draw both environments. The everyday bridge remains responsible for labwc. The KWin bridge confirms a desktop before exposing Home, restores focus to an eligible window after transient layers close and routes window operations by compositor ID. The launch adapter checks process and desktop identity. An application name is only a label.
- Controlled Notes supports title dragging, corner resize, title-only Fold, fullscreen, pointer and keyboard restore, a transient details dialog and a verified Edit action. A dialog suppresses the menu temporarily. A second document in the same process disables process-wide actions for that instance. The independent document, late launch, reassignment, identity reuse and missing-destination checks remain in the suite. Desktop loss is simulated against the real bridge script.
- The app grid and Tools share the private catalogue. The live Files surface and its sidebar share a model. There are separate guest histories for Home and Ithos Studio. Search, recent images, shortcuts, menus, controls and pending Arlo activity must clear or narrow on a switch. All examples are disposable. A closed guest leaves no documents or conversations for the next one.
- The native bar, rounded dock, changing composer, separate prompt and reply regions, interactive Files shelf and Quick Settings request KWin blur. Space between the rows remains sharp and passes pointer input. A native popup has no supported Quickshell blur target here and uses an opaque material. Blur strength and saturation affect the entire guest. Studio's inset samples are a design tool, with no live chat service.
- At 150%, inspect the Inter Tight headings and labels, Inter privacy text, baseline of the status group, app indicators, selected tabs and disabled states. Candidate chrome waits for the first confirmed desktop and material, with a bounded fallback. Light bars use dark controls and a reversed charging bolt. Cross-fades respect reduced motion. Capture the transition and resting frames, including a changing background and both light and dark appearances.
- Notes has a client-owned GTK header. The modal and Colour study show KWin's own decoration. A generic Spaces frame, accessible button semantics across arbitrary clients, and a compositor-wide Fold convention still need design and engineering work. Keep client-owned headers intact.

## Measurement boundary

The two measurement commands use fresh headless parents and a fixed logical size of 1280 × 800 at 150%. Startup runs from launching the guest compositor to a confirmed Home with materials and offline Arlo ready. It includes initial scaling and excludes Nix, the parent and physical scanout. After two seconds of settling, sample eight idle seconds with no launched study. CPU is the fraction of one core consumed by the stable guest processes. Sum the resident sizes of KWin, the shell, their helpers and private bus. Shared pages can be counted more than once. The parent is excluded. Compare the two runs locally. These samples cannot establish presentation latency, frame pacing, GPU cost, power consumption or battery life.

## KWin 2 proposal

Offer a separately named login for opt-in testing only after a review of these gates.

1. Verify a crash-safe compositor lock, authentication, failed unlock, lid close, suspend, wake and recovery without revealing content.
2. Establish the session bus, keyring, policy agent and portal lifetimes. Review file pickers, clipboard, screen sharing, screenshots, capture exclusion and privacy on output changes and in transition frames.
3. Test real input, physical click and two-finger right click, reversible tapping, keyboard navigation, pointer visibility, external displays, fractional scale, hotplug and rendering under load.
4. Specify how normal apps, existing processes, launch tokens, transient dialogs, multiple documents and activation are bound to a Space. Preserve unsaved documents through destination loss. Review native decorations separately.
5. Give Install a pinned Nix package and a separate login entry, an independently tested exit path, startup health check and rollback. Retain the known-good everyday login, GNOME and Development VM. Coordinate physical tests with the person at the machine.

No login package, host activation or system integration is required for this review.
