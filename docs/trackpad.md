# Physical click trial · #17

The everyday labwc login selects one of two immutable configurations. [rc.xml](../session/rc.xml) sets clickfinger, tap off, tap-drag off and disable-while-typing on for the exact internal clickpad name. [The tapping variant](../session/tapping.nix) changes only the two tap settings. The per-user preference is the presence of `SpacesOS/trackpad-tapping` under the XDG configuration directory. No system input rules or GNOME settings change.

In labwc 0.9.7, Desktop and Root are synonyms. The imported mouse defaults bind all three press events to ShowMenu. The left override unfocuses. Right and middle use None to clear their bindings. A missing root menu definition alone makes labwc supply its own menu. Leave the window menu in place.

## Verification

Run `python3 -B session/test_trackpad.py` in the Nix development shell. In a disposable desktop, focus Notes and use all three buttons on empty wallpaper. Check that right and middle leave focus alone, left restores the Space menus and the next click works immediately. Drag-select text, right-click the selection, drag the title, repeat the Spaces menu and dock actions, and check Sign out is still present in the login menu.

In the real login, try lower-right and central one-finger presses, two close fingers pressing together in a document, light taps while repositioning, a held drag and two-finger scrolling. Compare a single finger with a resting thumb, including while typing. Disable-while-typing and thumb detection do not guarantee that a second contact will be ignored. Test the [tap preference](daily-session.md#trackpad) independently of the wallpaper behaviour.

If a click still appears without a deliberate press, compare one isolated physical press with the application's observed action. With consent, limit any local instrumentation to button events from the specific pointer. Distinguish multiple device transitions from multiple shell activations before changing input handling. Avoid global timing filters.

## Standalone KWin login

Retain the confirmed physical behaviour and the same per-user tap choice when introducing the standalone login. Nested KWin receives pointer events from its parent. Do not configure the host through Studio.

For the pinned KWin 6.8.4 libinput backend, use the Spaces login's own `kcminputrc` device group under `Libinput`, decimal vendor, decimal product and exact device name. Derive these from the detected internal device and verify clickfinger support. For this model the physical trial maps to

```ini
[Libinput][2362][4931][PIXA3854:00 093A:1343 Touchpad]
ClickMethod=2
TapToClick=false
TapAndDrag=false
DisableWhileTyping=true
```

With tapping enabled set both tap keys to true. Preserve other groups and unrelated device settings. Verify the effective method against the installed KWin and libinput versions at migration time. Repeat the hardware checks above and keep secondary and middle wallpaper presses inert. Do not promote this trial to other hardware without checking its capabilities.
