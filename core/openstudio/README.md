# Open Studio 02 · one shared Space

Two people can return to the same prints and sleeve from independent client processes. The host owns one Space, `ithos`. Each client has a private pair of pipes. The runner starts them under the same OS user. This proves service behaviour in isolation. Desktop integration belongs to Build.

For the network transport, Build client interface and later Mac guest trial, see [Open Studio 03](NETWORK.md).

## Reproduce

From the repository root with Python 3.11+ and PyCA cryptography 40+:

```sh
python3 -B -m unittest -v core.openstudio.test_service
```

For Nix, the following uses the root project's pinned nixpkgs:

```sh
nix-shell --extra-experimental-features flakes core/openstudio/shell.nix --run 'python3 -B -m unittest -v core.openstudio.test_service'
```

The tests create temporary profiles, launch a host and separate clients, move the Folds print, commit a sleeve edit from the other client, kill the host during another drag and reopen its database. They also exercise simultaneous invites, guest permissions, Home across concurrent connections on one device, lost connections, withdrawal, removal and revoking one of two devices.

## What establishes trust

| Record | Authority and lifetime |
| --- | --- |
| Person | A fixture registrar assigns an opaque ID and first device. Two people in the tests have the same display name. The ID survives device changes and service restarts. |
| Device | Each device has a disposable Ed25519 key. The host verifies a fresh challenge with PyCA and looks up the active public key. A signed-in device can authorize another public key for its own person after an out-of-band comparison. Revocation is durable and closes every session using that key. |
| Contact | Each person confirms the other person's card in their own private People database. The fixture simulates card exchange and human verification. Only the chosen recipient and role travel in an invitation. |
| Invitation and membership | The host stores the invitation and its decision. Acceptance creates a membership with its own ID. A subsequent invitation creates a new membership ID after a departure. |
| Presence | Each connection has a temporary presence ID, linked to its person's ID and name while sharing. Two devices of one person can have independent views and holds. |

Possession of a registered device key is authenticated. Initial identity proofing, verified exchange of a new device key, and contact-card delivery are simulated. The host trusts the launcher to supply private pipes. The protocol provides no network encryption or host authentication. The fixture directory and keys are disposable. Account recovery, OS credential storage and hostile local processes are outside this proof.

## Interface for Build

[The client probe](probe.py) demonstrates the handshake and bidirectional stream. The client sends `{"op":"hello"}` and receives a hex challenge. It checks the login domain and challenge length, signs the decoded bytes and returns hex `key` and `signature`. The host returns `{"ready":true}` after verification. Each connection authenticates afresh.

Send one JSON object per line with an integer `seq`. Space operations also require `"space":"ithos"`. Replies carry the same `seq` and either `result` or `error`. Unsolicited `{"event":{…}}` frames may precede the reply. An access denial includes no snapshot. On stream loss, discard live state and reauthenticate before entering again.

| Operation | Inputs and result |
| --- | --- |
| `status` | Own person `{id,name}` and current membership `{id,role}` or null. |
| `authorize_device`, `revoke_device` | `key` is the other device's raw public key in hex. Authority comes from the authenticated connection. Revoking the current device closes it after the receipt. After the last authorized device is revoked, the person has no device that can authorize a replacement. |
| Local `People.prepare_invite(recipient, role)` | Both avatar drag and People → Invite use this call. It returns `outside_clan_warning` for the existing warning UI, plus a prepared request. In the proof a locally verified contact stands in for a trusted Clan contact. Editor is preselected for a contact. Viewer is preselected for a guest. The owner can explicitly choose Editor for a guest. Dismissing the warning discards the prepared request. |
| `invite` | Owner sends `recipient`, `role` and `request_id`. Retain the request ID on retry. Either entry route resolves to the same pending invitation. A conflicting pending role requires withdrawal and a fresh invitation. |
| `invitations` | Poll when opening People or refreshing the recipient's inbox. Only the sender's or recipient's invitations appear, with IDs, names, role and status. |
| `accept`, `decline`, `withdraw` | Send `invitation` ID. The recipient can accept or decline. The sender can withdraw. The result is an invitation receipt. Use `status` for current access, including after retrying an old acceptance. |
| `enter`, `members` | Members receive their own board snapshot on entry or can request the roster. The snapshot's `people` map resolves presence IDs to `{id,name}`. Use its `presence_id` for the local view and handle `arrived` and `gone` for peers. |
| `view` | An entered member publishes a logical camera centre, scale and optional pointer. Periodic views renew presence, including while stationary. Build keeps its viewport, focus, draft text and hover previews local. |
| `begin`, `move`, `ping`, `commit`, `cancel`, `title`, `tone` | An entered Editor or Owner uses the [study's room fields](../../session/kwin/openstudio/room.py). The request receipt means the command was processed. Apply `pose`, `settled`, `design` or `denied` events for the result. Invalid geometry and stale hold updates are ignored. Persisted edits are published after SQLite commits. |
| `home` | End every active subscription for the authenticated device in the specified Space. Each affected connection receives `away` with reason `home` and must explicitly `enter` to resume. Its pointers disappear and its unfinished moves return to their last committed positions. Other authorized devices keep their presence and holds. On `away`, clear peer data, holds and following. Contacts, Home content, chats, device lists and key material have no room payload. |
| `leave`, `remove` | Supply the current `membership` ID. A member can leave. An owner can remove a named `person`. All of that person's subscriptions end. An old removal retry cannot remove a later membership. The sole owner stays with the Space. |

The service serializes decisions and commits in one process, with an exclusive host lock. SQLite stores grants, device revocations, invitation receipts, final print geometry and stacking, and committed sleeve values. A database error stops service before it acknowledges the failed write. Pending, declined or withdrawn invitations confer no access. Accepted invitations remain historical receipts after removal. The secure-session check runs on every request. Membership changes invalidate active subscriptions before broadcasting abandoned moves.

**Deferred decision · last-device recovery.** Architecture & Design still needs to decide how a person can prove their identity and authorize a replacement after losing or revoking their last device. The proof has no recovery flow.

## Smallest next trial for review

Use one disposable Linux host on the first machine and one Linux guest on a Mac on the same private LAN. Give each person one full desktop and an independent client. Add a reviewed, mutually authenticated transport and manually supply the host endpoint. Verify the same move, edit, Home, device revocation and reconnect sequence before adding discovery or a relay.

If the host is unavailable, the Space is unavailable for shared reads, edits and membership changes. Drop live pointers and holds. Keep each person's Home usable. Reconnect to the same authority and reload committed work. There is no offline edit queue, replica or host migration in this proof.

[My Devices](../../docs/messaging.md) already exercises Matrix account and device verification, encrypted delivery and reconnect. Its profile/keyring separation and temporary-account tests are useful for a future invitation carrier. The private self-chat stays separate from Space membership. [Wormhole](../../file-drop/app/lib/file_drop/lan) supplies precedents for human-confirmed pairing, certificate pinning and rediscovery when addresses change. Neither an existing file-transfer grant nor a Matrix room automatically grants Space access. Build can adapt its existing room events and invitation UI following review of the revised Home behaviour.
