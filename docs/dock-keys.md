# Disposable dock keyboard experiment · #46

From this review branch on a Wayland desktop, run

```sh
SPACES_DOCK_KEYS=1 scripts/spaces-session nested --disposable
```

Start in Home with a scratch document and the caret inside a word. Super+Right starts at Arlo, Super+Left starts at the Bin. Continue in either direction and cross both ends. Arlo, Spaces and Tools open on traversal. Other stops only show keyboard focus. Stepping never launches a file, confirms a choice, changes Space or empties the Bin. Press Escape, type and check the original caret. Check plain arrows in the text and the usual numbered Space shortcuts.

This trial overrides labwc's left and right window snapping only in the temporary configuration. The outer desktop can intercept those shortcuts before the nested compositor sees them. Keep snapping in the everyday build pending a shortcut decision. The persistent preview and login keep the shared configuration. Exit via the normal Return control. The disposable profile is removed on exit.
