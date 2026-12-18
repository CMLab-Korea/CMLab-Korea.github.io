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
