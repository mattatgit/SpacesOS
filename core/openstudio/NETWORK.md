# Open Studio 03 · Ithos over a private network

A Linux host owns the Space. Each person runs one client against a manually supplied private IPv4 address and port. The host serializes the same room operations, memberships and SQLite commits as [Open Studio 02](README.md#interface-for-build). Each client owns its camera and Home. This PR supplies a headless client for Build.

## Build interface

Run from the repository root with Python 3.11+ and PyCA cryptography 40+. On Nix, the [pinned shell](shell.nix) supplies both. Start one child process per connection, with pipes for stdin and stdout.

```sh
python3 -B -m core.openstudio.network client "$profile" "$host_ip" "$port"
```

| Step | Contract |
| --- | --- |
| Connect | TLS 1.3 verifies the provisioned host certificate using the fixed service name `ithos.test`, even when the address changes. The client's only trust anchor is its copy of that host leaf certificate. The host requires a client certificate issued by its disposable device CA. Its Ed25519 public key maps directly to the device key stored by #112. The host checks current device authorization before emitting `{"ready":true}`. Certificate subjects and display names have no authority. |
| Enter | After ready, send `{"seq":1,"op":"status"}` to read the person's membership. A registered device can inspect its invitation inbox before joining. Use the existing invite/accept flow, then send `{"seq":2,"space":"ithos","op":"enter"}`. Replace the client model with the returned snapshot event. |
| Read and write | Send one JSON object per line. Use unique positive integer sequence numbers for outstanding requests. Replies carry the same `seq` and a `result` or `error`. An unsolicited `event` can arrive first. Send only explicit shared commands. The adapter selects shared fields and reconstructs the pointer before sending. Keep local drafts, files, focus and Home in their originating client. |
| Edit and presence | Owner and Editor can move prints and commit `title` or `tone`. Use the current title revision. Viewer can enter and publish a view. Each presence has its own camera centre, scale and optional pointer. `pose` is provisional. `settled` and `design` carry authoritative values. The adapter sends an internal heartbeat every two seconds. It keeps an idle subscription present. During a held drag, the UI must still send `move` or `ping` with the object ID within the five-second hold lease. |
| Home | Switch the local UI to Home immediately and send `home` for Ithos if connected. The host stops all active subscriptions on that device and releases their holds. Each gets `away`. Clear peer pointers, following and tentative poses. The same person's other authorized device keeps working. Returning to Ithos requires an explicit `enter`. |
| Errors and reconnect | An unknown host, invalid certificate or unreachable endpoint produces no ready frame. A valid certificate with an unregistered or revoked key receives `device_denied`. A removed member receives `membership_required` on entry. Treat stdout EOF, process exit or heartbeat timeout as disconnection. Discard live state and keep Home usable. Reopen the child with the verified profile and address, read `status`, and enter only if the user is still in Ithos. Refresh the snapshot before offering edits. |
| Interrupted operation | If a connection ends before a receipt, the host may already have committed the operation. Compare the snapshot or invitation receipt before retry. Invitation retries retain their request ID. Do not replay drag previews, unacknowledged edits or draft text automatically. |

A host restart requires the same disposable host profile and database. Shared work pauses while it is unavailable. The host publishes committed changes only after SQLite accepts them. Live presence and holds start empty. Device revocation and membership removal survive restart. Read the [operation and role table](README.md#interface-for-build) for the full vocabulary.

## Reproduce the checks

From the repository root, in a disposable Linux environment:

```sh
python3 -B -m unittest -v core.openstudio.test_network core.openstudio.test_service
python3 -B session/kwin/openstudio/test_room.py
```

The default network test runs over TCP loopback with separate host and client processes. To repeat the split-network test, use a fresh disposable Linux VM with no external NIC and run the following **inside the guest** as guest root with iproute2. The veth pair connects its two private network stacks. The host and first client run on one side. The second client, viewer and spare device run on the other. Deleting the guest discards the entire topology.

```sh
ip link set lo up
ip netns add trial-client
ip link add studio0 type veth peer name studio1
ip link set studio1 netns trial-client
ip addr add 10.77.0.1/30 dev studio0
ip link set studio0 up
ip -n trial-client addr add 10.77.0.2/30 dev studio1
ip -n trial-client link set studio1 up
ip -n trial-client link set lo up
STUDIO_TEST_HOST=10.77.0.1 STUDIO_TEST_NETNS=trial-client \
  python3 -B -m unittest -v core.openstudio.test_network
```

The suite checks distinct cameras, a shared move and sleeve commit, all three roles, device-wide Home, abandoned holds, host interruption, and reconnect after removal and revocation. It also checks host replacement and an unknown client issuer. Those negative cases intentionally produce connection errors. Namespace tests share one guest kernel and test filesystem. They provide no physical LAN or Mac hypervisor measurements.

## Install · later Linux guest on a Mac trial

For the proposed Framework and Apple Silicon setup, see the [two-machine plan](TWO-MACHINE.md) for ARM packaging, UTM graphics, routing and the desktop walkthrough.

1. **Prepare two disposable Linux environments.** Use the same reviewed revision and dependencies on each, including a Linux guest on the Mac. Use a private route where the guest can initiate TCP to the Linux host. Choose a free unprivileged port and the host's specific private IP. Both clocks must be current. Use an already permitted private test network. The listener needs no public endpoint, discovery, port forwarding or system service.
2. **Make the guest key locally.** Create a private temporary working directory on each side. On the guest run `python3 -B -m core.openstudio.trial device "$scratch/remote"`. Transfer only the public `remote/device-id` to the host. Compare its full value with the one printed on the guest over a trusted separate channel.
3. **Provision the host.** Run `python3 -B -m core.openstudio.trial init "$scratch/trial" --second-key "$scratch/guest-device-id"` on the host. Use a fresh output directory. Return only `trial/second/identity.pem` and `trial/second/host.pem` to `remote/` on the guest. Verify `openssl x509 -in "$scratch/remote/host.pem" -noout -sha256 -fingerprint` against the host's printed fingerprint (ignore case and colons). The guest private key stays on the guest. Certificates expire after two days. The trial issuer's signing key is never saved.
4. **Start the host and clients.** On Linux run `python3 -B -m core.openstudio.network serve "$scratch/trial/host" "$host_ip" "$port"` and wait for `ready PORT`. Start the client command above on both sides with profiles `trial/first` and `remote` respectively. Keep stdin open. Start with `status` on both. Use the guest's person ID from its status to prepare the owner's invite. Compare the two person IDs even if the display names match.
5. **Join and edit.** Send owner `invite` with the guest person ID, `role:"editor"` and a fresh 32-character lowercase UUID hex `request_id`. On the guest, `invitations` lists the returned invitation ID. Send `accept` with that ID in `invitation`. Enter on both clients. The owner can paste the following three lines together. The guest should see the settled print. From the guest send a title commit using the snapshot's current revision. The owner should see its design event.

   ```jsonl
   {"seq":10,"space":"ithos","op":"begin","id":"fold"}
   {"seq":11,"space":"ithos","op":"move","id":"fold","x":6800,"y":4000}
   {"seq":12,"space":"ithos","op":"commit","id":"fold","x":6800,"y":4000}
   ```

6. **Interrupt and return.** Go Home on the guest and re-enter. Drop its client during another drag and reconnect with the same profile. Check that the original committed position returns. Stop and restart the host with the same profile, address and port. Check the print and sleeve, then remove the guest using its current membership ID and verify fresh entry is refused. Record pass/fail, connection recovery and any interaction delay using synthetic work only.
7. **Clean up.** Stop the child processes and listener, then discard both disposable profiles, the two temporary working directories and any copied public exchange files. Destroy the test guest or revert its snapshot. Last-device recovery, host migration, discovery, offline edits and desktop integration are later work.
