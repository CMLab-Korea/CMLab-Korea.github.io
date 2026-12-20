const test = require('node:test');
const assert = require('node:assert/strict');
const {civilPosition, monthBoundary, clip} = require('../assets/js/horizon-timeline.js');

test('Horizon timeline uses proportional civil days and an exclusive range end', () => {
  const start = civilPosition('2027-04-26', '2027-04-26', false);
  const end = civilPosition('2027-04-29', '2027-04-29', true);
  const first = monthBoundary(start);
  const last = monthBoundary(first, 3);
  assert.equal(end - start, 3);
  assert.equal(last - first, 91);
  assert.deepEqual(clip(start, end, first, last), [start, end]);
  assert.deepEqual(clip(start, end, start + 1, last), [start + 1, end]);
  assert.equal(clip(start, end, end, last), null);
  assert.equal(clip(last, null, first, last), null);
});

test('Horizon switches timed points to KST and preserves civil date labels', () => {
  const instant = '2027-01-21T22:00:00+00:00';
  const official = civilPosition(instant, '2027-01-21T22:00', false);
  const kst = civilPosition(instant, '2027-01-21T22:00', true);
  assert.equal(Math.floor(kst) - Math.floor(official), 1);
  assert.equal(Math.round((kst - official) * 24), 9);
  const aoe = civilPosition('2027-02-01', '2027-02-01', false);
  assert.equal(civilPosition('2027-02-01', '2027-02-01', true), aoe);
});

test('Horizon hit targets stay separate for adjacent dates and a same-date point and bar', async () => {
  const {spawnSync} = require('node:child_process');
  const {readFileSync} = require('node:fs');
  const {join} = require('node:path');
  const {withChromium} = require('./chromium-fixture.cjs');
  const root = join(__dirname, '..');
  const fixture = spawnSync('python3', ['-B', '-c', `
from datetime import datetime
from pathlib import Path
import json
from scripts.academic_horizon import horizon
from scripts.academic_registry import load

data = Path("data")
papers = json.loads((data / "publications.json").read_text())
print(horizon(*load(data, papers), papers, now=datetime.fromisoformat("2026-12-19T03:00:00+00:00")))
`], {cwd: root, encoding: 'utf8'});
  assert.equal(fixture.status, 0, fixture.stderr);
  const css = readFileSync(join(root, 'assets/css/publications.css'), 'utf8');
  const js = ['presentation', 'horizon-timeline'].map(name =>
    readFileSync(join(root, 'assets/js', name + '.js'), 'utf8')).join('\n');
  await withChromium(async evaluate => {
    const overlaps = await evaluate(`<style>${css}</style>${fixture.stdout}`, `(() => {
      const RealDate = Date;
      const fixed = RealDate.parse('2026-12-19T03:00:00Z');
      window.Date = class extends RealDate {
        constructor(...args) { super(...(args.length ? args : [fixed])); }
        static now() { return fixed; }
      };
      document.getElementById('academic-horizon').open = true;
      ${js}
      const targets = [...document.querySelectorAll('.horizon-marker-trigger')];
      const box = (name) => targets.find(target => target.getAttribute('aria-label').startsWith(name)).getBoundingClientRect();
      return [
        ['SIGGRAPH 2027: Paper and Supplement Submission', 'SIGGRAPH 2027: Upload, COI'],
        ['CVPR 2027: Reviews Released', 'CVPR 2027: Author Rebuttal']
      ].map(([first, second]) => {
        const a = box(first), b = box(second);
        return Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0
          && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0;
      });
    })()`);
    assert.deepEqual(overlaps, [false, false]);
  });
});
