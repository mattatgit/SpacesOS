# Arlo in Spaces

## Offline controls in Spaces · KWin

In an unlocked Home, open Arlo and ask **What can you change?** Availability comes from the current catalogue, session and service readings. Use one request at a time. Local conversations stay on the device. History also holds drafts, outcomes and cancelled requests.

| Control | What to try | Boundary |
| --- | --- | --- |
| Home → Tools | “Add Firefox to my Home dock”, “Put Inkpad before Firefox”, “Unpin Firefox from Tools” | Edits the saved shortcut order only. It never starts or quits an app. Choose a number for duplicate names. |
| Dock size | “Make the dock 72 pixels high” | 56 or 64–80 px, with stale divider edits rejected. |
| Clock and animation | “Use a 24-hour clock”, “Reduce motion”, “Restore motion” | An explicit session override takes priority. |
| Volume | “Set volume to 35%” | 0–100% on the current default sink. Mute stays as it was. |
| Panel backlight | “Make the display a little brighter” | 1–100%. Small steps change the level by five percentage points, bounded at each end. |
| Quick Settings | “Open Wi-Fi settings”, “Open sound settings”, “Open Bluetooth settings”, “Open Quick Settings” | Opens the native panel and hands over the keyboard. Wi-Fi can stay off. No radio, discovery, network or pairing action. Escape dismisses the panel. |
| Direct controls only | Mute, output selection, network and device management, trackpad, material editing, file and application actions | Use the relevant controls yourself. Arlo has no route to authentication, lock policy, power, session commands, advanced display settings or other Spaces in this login. |

“Undo that” restores an eligible change in this conversation. If there is no eligible change, the layout and revision stay untouched. Only an explicit “Undo Tools” or direct Tools undo can restore the previous Home layout across conversations. Sound and brightness use the same readers and bounded setters as the sliders. Arlo reports the service reading, which can differ from the requested percentage. Undo checks the saved level and output before writing. Device changes, unavailable services and stale selections require a fresh request. No opaque device names are kept in activity.

[Run the disposable KWin checks](../session/kwin/LOGIN.md#reproduce-in-isolation) with `--arlo` to type into the compact composer. This uses the packaged Qwen model, temporary application entries and simulated levels and radios. No physical device is adjusted.

## Edit Home → Tools

Open **Tools → Apps**. Drag an installed app from the grid or list towards the bottom of the screen. The Tools dock appears above Apps. Release in the gap to pin the app and return to Tools. Drag an existing pin horizontally to move it, or onto the highlighted Bin to remove just its shortcut. Press Escape or release outside a target to cancel. Ctrl+Z with Tools focused or “Undo Tools” in local Arlo restores the previous order. Removing a shortcut leaves open windows and their files alone.

In Home, click Arlo. Use History → Local settings to return to local requests if you were chatting with ChatGPT. Try these requests one at a time.

- “What’s in Tools?” or “Add Firefox to Tools.” Use **Show Tools** to inspect the result.
- “Move Firefox before Console.” Reply with a number if Arlo asks which app you meant.
- “Remove Firefox from Tools.” or “Undo Tools.”
- “What can I change?”, “Use a 24-hour clock” or “Go back to 12-hour time.”
- “Reduce motion” or “Restore motion” changes shell animations when the session has no explicit override.

The shell provides eligible desktop IDs and display names from the same installed catalogue used by Apps. Dragging and Arlo share one saved Home order and one previous layout. Unavailable pins retain their positions. An empty layout stays empty, and dropping an existing app moves its pin. Activity Undo checks the revision for that specific setting. Changing the clock or dock height leaves the layout Undo available.

In the labwc login only, ask “How long before my screen locks?” or “Lock my screen after 30 minutes of inactivity.” A longer delay needs confirmation, even when restoring an earlier value. “Keep my screen awake for the next hour” requests display power only. “Cancel keep awake” stops it. Locking ends the request. “Lock my screen now” uses the existing [session lock](lock-screen.md). Enter passwords only on the lock screen. Preview and nested desktops have no lock control.

## Chat in Home

Click Arlo to resume the current conversation. Click the stationary Arlo icon again or press Ctrl+H to see the choices. **Continue with ChatGPT** opens the browser for [OpenAI’s local app sign-in](https://developers.openai.com/siwc/token-sharing-open-source/sign-in). Your workspace must allow the connection. Choose **New ChatGPT chat** and check the ChatGPT label before pressing Enter. Connecting alone sends no messages. Local and ChatGPT conversations keep separate drafts. Changing modes starts a blank conversation. History → Conversations reopens a draft or an earlier exchange.

Eligible requests use the selected ChatGPT plan. Arlo picks the first listed model in the account catalog. Each [streaming Responses request](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference) sends the new text and at most four completed turns in this Home conversation, with storage disabled and no tools. Chat accepts up to 64,000 characters. Limits are checked on send. Cancel stops adding text and keeps the partial answer. An interrupted stream requires explicit Retry. Closing the composer leaves accepted work running. Disconnect cancels pending chat, removes local credentials and attempts remote revocation. Existing conversations remain readable. Reconnect the original registration to continue them.

The settings worker alone can propose changes. Cloud output is plain text. The service keeps registration and rotating credentials in owner-only files under the profile’s private Arlo accounts directory. The activity database holds an opaque account reference, separate from tokens. Migration preserves original task and thread IDs. Message metadata links to canonical task content, with unknown legacy dates left empty.

For an offline desktop check use a temporary profile with the separate fixture package. Its simulated provider has no network path. Never select this package for login.

```sh
"$(nix build --no-link --print-out-paths .#arlo-test)/bin/spaces-session" nested --disposable
python3 -B arlo/test_chat.py
```


## Try it in Home

In Home, drag a dock divider up to 80 px. Click **Arlo**, the first dock item, type **Can you change the dock height to 64px?** and press Enter. The request moves up while Arlo works. The confirmed reply moves up as the composer returns. Ask **What size is it now?** and click **Undo** to restore 80 px. Shift+Enter adds a line.

Each follow-up joins the same conversation. Use the trackpad, mouse wheel or Page Up and Page Down to read earlier messages, including long replies. Ctrl+Home and Ctrl+End jump to the beginning and end. Typing or receiving a reply while reading leaves the view in place. Return to the bottom or send a request to follow new messages again.

Press Escape or click the wallpaper to return to your previous application. Reopen Arlo in Home to resume at the latest exchange with your draft intact. Use **New** or Ctrl+N for a fresh conversation with its own Undo context. Switching Spaces hides the conversation and its draft outside Home.

Click the Arlo icon or press Ctrl+H, then choose **Conversations** in History to resume an earlier chat or unsent draft. Your messages use a local portrait or a neutral silhouette. A draft without a sent request appears with a **Draft** prefix. Empty inputs stay out of History. Working requests offer **Cancel** and failed, cancelled or interrupted requests offer **Retry**. Human messaging remains in the upper-right Sidebar. The main dock opens Files in the shared Files & Apps manager.

A divider drag operates on the same setting. The authored sizes are 56, 64 and 80 logical pixels, with integer interpolation from 64 through 80. If you resize the dock after a change, that activity loses its Undo action. Returning to the same number by dragging also counts as a later edit.

## Scope and persistence

Arlo operates from Home. Dock height belongs to the personal shell and applies across Spaces. When the compositor leaves Home, the shell immediately hides Arlo and its history. Leaving Home or changing conversations cancels unfinished local inference. Dismissing the compact composer in KWin also cancels unfinished local inference. Confirmed changes persist.

The shell launches a private standard-input/output service. It supplies the confirmed context on this channel, separately from the model's output. The Python service validates operations and parameters, records the initiating context and resource, and compares preference revisions before committing. The service handles explicit Tools, clock and screen requests with bounded phrase matching. Qwen proposes a single typed operation. The service checks the request wording, exact arguments, current Home, conversation, preference revisions, installed catalogue generation and applicable capability before dispatch. Only the direct labwc shortcuts can call the lock supervisor. The inference worker receives a bounded conversation excerpt and current height. It has no tools, shell commands, filesystem API or Matrix access.

SQLite keeps the Tools and clock revisions alongside activity without changing legacy height records. The lock supervisor owns its own timeout file and checks the expected version before applying a change. A shell restart recovers completed records, conversations, drafts and height. Pending work from an exited process becomes **Interrupted** and requires an explicit retry. A cancellation committed before the result prevents a late model response from applying anything. The service uses the user's private state directory at `$XDG_STATE_HOME/SpacesOS/arlo` (normally `~/.local/state/SpacesOS/arlo`). GNOME stores the test desktop’s corresponding files under its persistent test home. The developer option `nested --disposable` uses a temporary home. [Test profiles](desktop-shell.md).

Workspaces share a Unix user, filesystem and credentials today. Home-only controls and service validation establish the feature's permission boundary within the trusted shell. Protection against another process running as the same user requires stronger isolation.

## Provider and design

The first adapter runs Qwen2.5-1.5B-Instruct Q4_K_M locally through llama.cpp. The Nix package pins the weights and checksum. The first build downloads about 1.1 GB of weights. Installed inference runs offline without credentials, a listening server or another app's login. Model input is passed through a private temporary file descriptor and its diagnostic output is discarded. Natural-language interpretation can be imperfect. The settings service generates every success message from its own committed result. [Model and licence](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF).

The [2027 Home frame](https://www.figma.com/design/1NHgrkC2SAVS75XnPHl28N/SpacesOS-2027?node-id=1-160439) sets the 500 × 80 rows, 16 px gap and radius, 8 px inset and 13 px Inter Medium. Short exchanges use 424 × 64 and 384 × 56 in the compact profiles. Messages wrap and scroll together. A short fade below the menu bar marks the top edge during scrollback. The session bundles Inter and uses a local portrait with a packaged fallback. The dock samples the shell wallpaper for blur on an unobstructed desktop. With application windows it uses the translucent material alone. Motion timings are provisional and respect reduced motion.

## Build and update

Develop from GNOME with `scripts/spaces-session nested`. The following commands run the focused service tests and build the complete login package.

```sh
nix --extra-experimental-features 'nix-command flakes' develop --command python3 -B arlo/test_settings.py
nix --extra-experimental-features 'nix-command flakes' develop --command python3 -B arlo/test_service.py
nix --extra-experimental-features 'nix-command flakes' develop --command python3 -B -m unittest discover -s arlo -p test_native.py
nix --extra-experimental-features 'nix-command flakes' develop --command python3 -B arlo/test_live.py
nix --extra-experimental-features 'nix-command flakes' build .#session
./result/bin/spaces-session nested --disposable
```

This test uses a temporary profile. Close it with **Return to GNOME** or **Return to Spaces**. Host installation and activation stay with SpacesOS Install. [Desktop recovery](daily-session.md).
