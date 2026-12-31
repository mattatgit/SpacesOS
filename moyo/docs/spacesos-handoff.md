# Moyo handoff to SpacesOS

The full source is on `codex/ridgeline-native`. Use the revision containing this handoff for [SpacesOS import #131](https://github.com/mattatgit/SpacesOS/issues/131). Moyo's `main` stops at Contour and omits Ridgeline.

## What is ready

| Revision | Contents |
| --- | --- |
| [e657971](https://github.com/mattatgit/Moyo/commit/e6579715743a9cad866d524eac1fd6c98114c720) | Native player and Contour with [Stratified](stratified-refinement.md) and [Cartographic](cartographic.md), including the original Stratified baseline. |
| [e7fc2d1](https://github.com/mattatgit/Moyo/commit/e7fc2d14664766a4e0a4a7094b72af623782efcf) | [Original Ridgeline browser study and visual references](ridgeline/README.md). |
| [7b3eef2](https://github.com/mattatgit/Moyo/commit/7b3eef2e8a4dff322f90549d9bdfc73c16000f5a) | [Native Range, Pulse and Drift](ridgeline/native/README.md), including launch options, held frames and Framework performance measurements. This is the comparison baseline for the import. |
| [39d7643](https://github.com/mattatgit/Moyo/commit/39d7643bec16ec4a90a45052f9d0092efae9f76f) | [Range II browser study](ridgeline/range-ii/index.html) and [replay checks](ridgeline/range-ii/check.cjs). The native player still renders original Range. |

These revisions share one history. The Rust sources, shaders, build files and dependency locks are unchanged since `7b3eef2`. The earlier Ridgeline design brief describes the original implementation request. See the native review above for what shipped in the player.

## Outstanding work

### SpacesOS Build · import first

- [ ] Bring the complete history and attribution into `moyo/` in SpacesOS. Include the standalone preview, both browser studies, tests, shaders, references and lockfiles. Retain Pulse even if the desktop hides it.
- [ ] Build the player and protected stills from the imported source. Preserve the standalone CLI, x86_64 and aarch64 Linux support, and the independent Open Studio ARM preview.
- [ ] Compare held frames with `7b3eef2` at matching seeds, times and sizes. Start with the [four-second frames](ridgeline/native/README.md) at 1350 × 900 and 2880 × 1920. Check playback, preview, idle dismissal and protected fallback in isolation. Keep the existing artwork, authentication, deadlines and power policy unchanged.
- [ ] Remove the external Moyo dependency after verification. Record source and destination revisions, results and differences in the import PR. Leave archival to SpacesOS Architect after review.

Track desktop behaviour in [SpacesOS #97](https://github.com/mattatgit/SpacesOS/issues/97) and [lock screen work in #70](https://github.com/mattatgit/SpacesOS/issues/70). The import does not require changing either feature.

### Range II · separate artwork follow-up

- [ ] Matt and SpacesOS Moyo to review the browser study at normal speed, including the pacing, variety and continuity of transitions. Decide how Range II should be offered alongside original Range before changing the native selection.
- [ ] After approval, SpacesOS Build to port the cycle generator, evolving terrain and continuous blending to Rust and wgpu. Preserve the black sky, acid-yellow lines, foreground anchoring and side coverage. Keep Drift and Pulse unchanged.
- [ ] Compare browser and native frames before, during and after transitions at matching run seeds and times. Check replay, random launches, long runs, resizing, frame pacing and power use at 30 fps on the Framework. Existing native measurements cover original Range only.

Contour Organic, further Stratified refinement and Animation Studio remain deferred ideas. They are outside the migration.

## Reproduce Range II

Open the local [index.html](ridgeline/range-ii/index.html) in a browser. No server or installation is needed. Use **Explore** to inspect upcoming cycles, **Space** to pause, **R** to restart, **N** to shuffle, **C** to compare with original Range and **F** for fullscreen.

The **run seed** reproduces the entire sequence. A fresh launch chooses one at random. Each 50–70 second cycle chooses a new seed and a different landform from the previous cycle. The five thumbnails are a window into the sequence. They impose no ordering. The outgoing and incoming elevations and surface detail blend while time continues to advance.

For a repeatable comparison, enter run seed `684687165` and press Enter. Compare Valley at 00:00 and 03:06, with Summit and Cliff in between. To hold the second valley on opening, append `?seed=684687165&t=186&pause` to the local file URL. Record the run seed and elapsed time when reporting a frame.

From the Moyo root, run the optional checks with Node.js (tested with Node 24, no packages required).

```sh
node docs/ridgeline/range-ii/check.cjs
```

The checks compare original Range geometry at four sizes, exercise four runs of 10,000 cycles, test seeking and replay, and sample 100 transition boundaries at preview resolution. They do not measure native performance or replace visual review.
