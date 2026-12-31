# Display transition tracing in the disposable KWin guest

This variant of the two-head test traces the KWin 6.8.4 atomic DRM backend and the x86-64 guest kernel. It only changes the test package. The normal two-head test, login, compositor policy, password worker and display guard still work without tracing.

From the repository root on a KVM-capable Nix builder, run the following command. Building the instrumented compositor takes longer than the normal monitor check. Let other builds finish before comparing timings.

```sh
nix build --no-link --print-out-paths -L --impure --expr 'import ./tests/kwin-lock { monitors = true; drmTrace = true; spaces = builtins.getFlake ("path:" + toString ./.); }'
```

Omit `drmTrace = true;` for the control. Run `python3 -B tests/kwin-lock/drm/check.py` to replay synthetic cases, including a late callback for a completed flip, a submission straddling the guard and a failed syscall. The VM creates a private graphical seat with two virtio connectors and a disposable account. The helper requires the guest marker and runs only on the guest. There is no need for host tracing, a cable, a console switch or real input. The existing test still checks the changing editor marker, camera gaps, inactive external output, cover feedback, same-console panel loss and return, repair denial, authentication, focus, caret and exact edits.

## Reading a run

The test output contains one `*-drm.json` per change, plus the existing synthetic test images. All timeline values use **microseconds relative to creation of the privacy cover**. Negative means earlier. The helper reads a single guest monotonic clock for the compositor and both kernel trace buffers. The separate camera uses the existing bracketing probes. Keep the raw test output private.

- `request` is the connector write or launch of the external-only command. `notice.emit` bounds the explicit guest card change write immediately after the connector write. This is a forced virtual connector event. `notice.raw` is receipt by a second listener on the kernel uevent group. Scheduling can delay the listener. `udev-ready` is entry into KWin’s socket handler, followed by udev receipt, validation of the device and connector detection. The layout command uses the first enable request and the subsequent apply request. `secure` is entry into the guard before the focus check. `restore` records return of the internal connector.
- `frames` lists every outstanding presentation followed by the covered presentation. `before_guard` lists frames completed between request and guard. `unpresented` tracks pre-guard handoffs outside the normal feedback path, including retired outputs. Inspect `attempts` to distinguish a final plane submission from a frame that only reached the queue. A queued frame can be superseded. Its presence alone does not prove it was displayed. `other_commits` retains otherwise unattributed real submissions during the transition. Frame identities come from the actual output handoff. The normal queue and the final plane set retain those identities across commit merges. The plane entries are frame, plane and framebuffer IDs. Framebuffer IDs alone are reusable.
- `queue` and `dequeue` bound the wait for selection. `entry` and `accepted` are Linux syscall entry and successful exit, matched by thread inside KWin’s own measured call. Test-only atomic checks are excluded. A successful exit proves acceptance by that time. If a boundary falls inside the call, the exact point of acceptance is unknown.
- For an asynchronous commit, `done` is the kernel event timestamp matched by its page-flip cookie and `receipt` is KWin’s callback entry. `delivered` lists kernel delivery events within the interval. `flip` is the timestamp supplied to KWin presentation feedback and `callback` is when KWin actually dispatches that feedback. These can differ significantly.
- A modeset waits in the GPU’s pending map and scheduled timer. The blocking atomic call has no page-flip event. `done` is then the successful ioctl return and `receipt` is null. KWin synthesises the later presentation timestamp. `modesets` also includes real modesets with no output frame, such as disabling the last connector.
- `gpu` lists virtual GPU commands in the submission interval with their queue time, type (259 for set scanout or 260 for flush), sequence, matching response time and status. Do not infer a unique command from overlapping time windows. A device response does not prove that an image was visible.
- `marker` rows give the draw timestamp, earliest possible pixel change and latest possible pixel change. `clear` brackets the first observed concealment. `marker_candidates` gives zero-based indices into `marker` for each overlapping successful virtual flush interval. `clear_candidate` records overlap with concealment. These are timing correlations. A sample may miss a short presentation, capture multiple candidates in its time window or see a change after the virtual device has responded. No inference about a physical display follows from an isolated VM run.

## Ownership at each boundary

Read `at_notice`, `at_raw_or_apply`, `at_secure` and `at_guard` separately. A frame can cross several stages during notification handling.

| State | What the test establishes |
| --- | --- |
| `not-queued` | The frame has yet to enter this queue. |
| `kwin` | Queued inside KWin. A possible intervention would require coordination with the commit thread or the modeset path. |
| `selected` | The submitter already selected the work. No kernel entry observed yet. The current shell has no cancellation primitive here. |
| `in-call` | The syscall or its timestamp uncertainty overlaps the boundary. Ownership is unresolved. |
| `linux` | Linux already returned success. Withholding a later KWin callback cannot retract the accepted work. |
| `completed` | The kernel’s flip timestamp already passed. KWin may still be waiting to dispatch feedback. |

The result describes observed ownership only. It does not add a cancellation policy or relax any privacy assertion.
