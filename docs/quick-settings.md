# Quick Settings

In a Spaces login, open the sliders immediately left of the clock in Home. Click again, click away or press Escape to return to the previous app. Personal identifiers and controls are withheld outside Home. Switching Spaces closes the panel and leaves the hardware state alone.

- Select Wi-Fi to see connected, saved and other access points. Click a connected network to disconnect. Select a saved profile to reconnect or enter a new personal network’s password. Use Wi-Fi settings for enterprise networks or complex credentials.
- Select Bluetooth to discover nearby devices, connect, disconnect or pair. Compare codes on both devices before accepting. Stop ends this client’s discovery. Battery readings depend on the device.
- Click Sound for outputs. Selecting an output changes the WirePlumber default. The shipped policy moves active default-following streams. Apps with an explicit route can stay on their chosen device. Use Sound settings for those. Mute is independent of the volume slider. Display opens advanced display settings. The brightness slider updates the backlight during a drag, with a 1% floor, at least 75 ms between writes and a final commit on release. Volume keys adjust by two percentage points.

On a new paired audio connection in Home a separate BlueZ event listener allows ordinary negotiation first, requests the stereo profile at most once if needed and selects only a matching live sink. It finishes with the panel closed. Disconnect, a new device, leaving Home or a manual output choice cancels pending routing. If no output appears, open Quick Settings and choose Retry. The listener never scans, pairs or restarts services. Existing connections on entry are left alone so returning to Home does not reset a manual choice.

## Menu bar status

The login tracks the default PipeWire sink and the UPower display battery directly through Quickshell. The two neutral indicators can remain visible when leaving Home. The panel worker, network names, Bluetooth device names and credentials stay out of the persistent bar. Outside Home, private controls need an independently local surface excluded from guest and broadcast views, with host ownership checks on each action and a policy for screen sharing and lock transitions.

## Integration

SystemControls exposes typed properties and methods to QML. Its private child worker reads NetworkManager, BlueZ, WirePlumber and backlight status while the panel is open. The same underlying controls serve the existing hardware shortcuts. The panel refreshes every 1.1 seconds. Sound and backlight each have an independent slot with at most one command in flight, a latest pending slider value and a 1.5 second timeout per subprocess. A held volume key cannot stack blocked commands. Opening the panel can reuse disabled snapshots for 30 seconds while fetching new targets. A failed read disables the affected controls until a new snapshot arrives. A successful graph with no default sink is distinct from a timeout. Sink selection rechecks the server cookie, node, serial and name. Requests are finite operations with bounded levels and current device IDs. The worker has no public command endpoint. No Arlo permissions changed.

NetworkManager manages credentials. New personal profiles are restricted to the local user and do not automatically reconnect. The temporary BlueZ agent is registered only for a pairing request, verifies the service sender and checks the selected device. It never becomes the system default agent. Password and PIN input goes over the child’s private input stream. The worker discards command diagnostics and never writes credentials to shell preferences or logs. Closing the panel releases the process and its discovery session. A local workspace is not an OS security boundary.

Existing advanced tools remain available through the menu. NetworkManager’s editor runs in Console, sound uses pavucontrol, displays use wdisplays and Bluetooth uses the host GNOME Bluetooth panel if installed. The latter fallback needs a physical check on labwc. Control icons use the installed symbolic theme and existing artwork. Dark mode, discovery, errors, credential prompts, output choice, disabled states and details of the temporary modal interaction are provisional.

## Safe checks

Run `python3 -B session/test_controls.py` in the development shell. Use `SPACES_CONTROLS_FIXTURE=1 scripts/spaces-session nested --disposable` for a simulated desktop. Open the panel, drag each slider, toggle mute, select Sound, join a simulated network and pair a simulated speaker. The fixture never constructs host service clients. Confirm app typing after dismissal and privacy after switching Spaces. Leave the fixture variable unset in daily use.

Coordinate real connection changes with the person at the machine. Verify the hardware keys update the open panel, restore prior brightness and sound, then test a spare network and headphones when safe. Avoid disconnecting the active network during remote work.
