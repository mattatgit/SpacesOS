// Run with Node.js. Both studies stay standalone and require no browser driver.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

function engine(file, uiMarker) {
  const html = fs.readFileSync(path.join(__dirname, file), 'utf8');
  const script = html.split('<script>')[1].split('</script>')[0];
  assert.ok(script.includes(uiMarker), 'Cannot locate UI boundary in ' + file);
  new Function(script); // Check the full script for syntax errors before isolating the renderer.
  return script.slice(0, script.indexOf(uiMarker));
}
const study = engine('index.html', 'const $=id');
const original = engine('../Moyo-Ridgeline.html', 'const get=id');
const landscape = new Function(study + '\nreturn landscape;')();
const reference = new Function(original + '\nreturn terrainEngine;')();

function recorder() {
  return {
    x: [], y: [], opacity: [], moves: [],
    fillRect() {}, beginPath() {},
    stroke() { this.opacity.push(this.globalAlpha); },
    moveTo(x, y) { this.moves.push(this.x.length); this.lineTo(x, y); },
    lineTo(x, y) { this.x.push(x); this.y.push(y); },
  };
}

function maxDifference(a, b) {
  assert.equal(a.length, b.length);
  assert.ok(a.length > 0);
  let delta = 0;
  for (let i = 0; i < a.length; i++) delta = Math.max(delta, Math.abs(a[i] - b[i]));
  return delta;
}

// The Original toggle should still draw the first study's Range geometry.
for (const [seed, w, h, t] of [
  [17, 1350, 900, 4], [365, 1920, 1080, 49], [0, 2520, 1080, 112], [4294967295, 450, 900, 80],
]) {
  const actual = recorder(), expected = recorder();
  landscape(seed).draw(actual, w, h, t, true);
  reference(expected)(w, h, 0, {seed, rows: 62, height: 100, grain: 54, weight: 1.38}, t);
  for (const axis of ['x', 'y']) assert.ok(maxDifference(actual[axis], expected[axis]) < 1e-8);
  assert.deepEqual(actual.moves, expected.moves);
  assert.deepEqual(actual.opacity, expected.opacity);
}
console.log('Original Range matches the browser reference at four sizes.');

for (const seed of [0, 17, 24681, 4294967295]) {
  const run = landscape(seed), replay = landscape(seed);
  const keys = new Set(), pairs = new Set(), durations = new Set();
  for (let i = 0; i < 10000; i++) {
    const cycle = run.feature(i), next = run.feature(i + 1);
    assert.ok(cycle.kind >= 0 && cycle.kind < 5);
    assert.notEqual(cycle.kind, next.kind);
    assert.equal(cycle.end, next.start);
    assert.equal(run.at(cycle.end), next);
    assert.equal(run.at(cycle.end - .01), cycle);
    assert.equal(run.at(cycle.start), cycle);
    assert.ok(cycle.transition > cycle.start && cycle.transition < cycle.end);
    const duration = cycle.end - cycle.start;
    assert.ok(duration >= 50 && duration <= 70);
    keys.add(cycle.seed);
    pairs.add(5 * cycle.kind + next.kind);
    durations.add(duration);
  }
  assert.equal(keys.size, 10000);
  assert.equal(pairs.size, 20);
  assert.equal(durations.size, 21);

  // Seek in both directions, including after switching back from Original.
  for (const t of [0, 25, 40, 75, 125, 220, 1976, 8793, 85, 15]) {
    const a = recorder(), b = recorder();
    run.draw(a, 1350, 900, t);
    replay.draw(recorder(), 480, 300, t, true);
    replay.draw(b, 1350, 900, t);
    assert.equal(maxDifference(a.x, b.x), 0);
    assert.equal(maxDifference(a.y, b.y), 0);
    assert.equal(a.opacity.length, 62);
    assert.ok(a.x[0] < 0 && a.x.some(x => x > 1350));
    assert.ok(a.y.every(y => y >= 230 && y < 910));
  }
  console.log('Run', seed, 'passed sequence, replay and coverage checks.');
}

// Sample raw heights before occlusion, since visible segment counts can
// legitimately change when a ridge passes in front of another.
const sampled = study.replace('ctx.beginPath();', 'ctx.sample(profile);ctx.beginPath();');
assert.notEqual(sampled, study);
const probe = new Function(sampled + '\nreturn landscape(17);')();
function heights(t) {
  const ctx = recorder(), rows = [];
  ctx.sample = row => rows.push(...row);
  probe.draw(ctx, 1350, 900, t, false, true);
  return rows;
}
let worst = 0;
for (let i = 0; i < 50; i++) {
  const cycle = probe.feature(i);
  for (const t of [cycle.transition, cycle.end]) {
    worst = Math.max(worst, maxDifference(heights(t - .00001), heights(t + .00001)));
  }
}
assert.ok(worst < .01);
console.log('Maximum movement across 100 sampled boundaries in 20 microseconds (px)', worst);
