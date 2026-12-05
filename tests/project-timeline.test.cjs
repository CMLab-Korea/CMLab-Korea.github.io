const test = require('node:test');
const assert = require('node:assert/strict');
const {koreaToday, duration, durationNote} = require('../assets/js/project-timeline.js');
const {projects} = require('../data/projects.json');

const day = iso => koreaToday(Date.parse(iso + 'T12:00:00Z'));

test('current Registry snapshot uses the same phase policy as duration meters', () => {
  const counts = {ongoing: 0, completed: 0, upcoming: 0};
  for (const project of projects) counts[duration(project, day('2026-12-05')).phase]++;
  // Validate every record against the existing month/day comparison.
  for (const project of projects) {
    const date = '2026-12-05';
    const expected = project.start > date ? 'upcoming'
      : project.end < date.slice(0, project.end.length) ? 'completed' : 'ongoing';
    assert.equal(duration(project, day(date)).phase, expected, project.id);
  }
  assert.equal(Object.values(counts).reduce((a, b) => a + b), projects.length);
});

test('Seoul midnight on leap day and after the inclusive end', () => {
  const project = {start: '2028-02-29', end: '2028-02'};
  for (const [iso, phase, percent] of [
    ['2028-02-28T14:59:59Z', 'upcoming', 0],
    ['2028-02-28T15:00:00Z', 'ongoing', 0],
    ['2028-02-29T14:59:59Z', 'ongoing', 0],
    ['2028-02-29T15:00:00Z', 'completed', 100]
  ]) {
    const result = duration(project, koreaToday(Date.parse(iso)));
    assert.equal(result.phase, phase);
    assert.equal(result.percent, percent);
    assert.equal(result.end - result.start, 1);
  }
});

test('month precision, year rollover, explicit end and project extension', () => {
  const project = {start: '2026-12', end: '2027-01-02'};
  assert.equal(duration(project, day('2026-12-01')).percent, 0);
  assert.equal(duration(project, day('2027-01-01')).elapsed, 31);
  assert.equal(duration(project, day('2027-01-02')).phase, 'ongoing');
  assert.equal(duration(project, day('2027-01-03')).percent, 100);
  assert.equal(duration({...project, end: '2027-02'}, day('2027-01-03')).phase, 'ongoing');
  assert.equal(duration({start: '2026-01', end: '2031-12'}, day('2031-12-31')).percent, 99);
});

test('duration notes preserve source precision and count calendar days', () => {
  const project = {start: '2026-12-14', end: '2027-12'};
  for (const [date, text] of [
    ['2026-12-05', 'Starts in 9 days · Start: 2026-12-14'],
    ['2026-12-13', 'Starts in 1 day · Start: 2026-12-14'],
    ['2027-12-31', '1 day remaining · Scheduled end: 2027-12'],
    ['2028-01-01', 'Project period ended · End: 2027-12']
  ]) {
    const today = day(date);
    assert.equal(durationNote(project, duration(project, today), today), text);
  }
});
