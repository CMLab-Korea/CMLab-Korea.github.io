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

test('new Registry records render through the same card, fallback and timeline routes', {timeout: 30_000}, async () => {
  const {execFileSync, spawn, spawnSync} = require('node:child_process');
  const {existsSync, mkdtempSync, readFileSync, rmSync} = require('node:fs');
  const {once} = require('node:events');
  const {setTimeout: delay} = require('node:timers/promises');
  const {tmpdir} = require('node:os');
  const {join, resolve} = require('node:path');
  const root = resolve(__dirname, '..');
  const read = file => readFileSync(join(root, file), 'utf8');
  const base = {role: 'L', support_type: 'Funding', start: '2030-01', end: '2030-12', organizations: []};
  const fixture = {
    organizations: {lab: {name: 'Synthetic Research Lab', logo: 'assets/img/project-orgs/moe.webp'},
      center: {name: 'Synthetic Computing Center'}},
    projects: [
      {...base, id: 'L901', title: '독립 연구과제'},
      {...base, id: 'L902', title: '장기간의 복합 연구 환경에서 동작하는 데이터 기반 영상 처리 및 가상 장면 복원 기술 개발과 성능 검증',
        topic: '영상 처리', lectures: '장면 복원', organizations: ['lab']},
      {...base, id: 'P901', role: 'P', title: '협력 연구과제', programs: ['상위 연구 프로그램']},
      {...base, id: 'P902', role: 'P', title: '2030년도 GPU 지원 (시험대학)', topic: '학습 실험',
        support_type: 'Compute support', programs: ['GPU 지원', '학습 실험', '공용 컴퓨팅', '공용 컴퓨팅'],
        organizations: ['center'], url: 'https://example.org/program',
        research_keywords: [{en: 'Scene reconstruction', ko: '장면 복원'}]}
    ]
  };
  const expected = fixture.projects.map((project, i) => ({
    id: 'project-' + project.id.toLowerCase(), title: project.title,
    topics: [[], ['영상 처리', '장면 복원'], [], ['학습 실험']][i],
    program: ['', '', '상위 연구 프로그램', '공용 컴퓨팅'][i]
  }));
  const fallback = execFileSync('python3', ['-B', '-c', [
    'import json, sys', 'from scripts.stage_discoverability import project_list',
    'print(project_list(json.load(sys.stdin)))'
  ].join('\n')], {cwd: root, input: JSON.stringify(fixture), encoding: 'utf8'});
  const chromium = [process.env.CHROME_BIN, 'google-chrome', 'chromium'].filter(Boolean)
    .find(command => spawnSync(command, ['--version']).status === 0);
  assert.ok(chromium, 'Install Chromium or set CHROME_BIN to run the project rendering regression.');

  // Materialize only the public page, its production scripts and isolated in-memory data.
  const dir = mkdtempSync(join(tmpdir(), 'cmlab-project-render-'));
  let browser, socket;
  try {
    const setup = `Date.now = () => Date.parse('2030-06-15T12:00:00Z');
      window.fetch = async () => ({ok:true, json:async () => (${JSON.stringify(fixture)})});`;
    const verify = `
      const equal = (actual, expected) => {
        if (JSON.stringify(actual) !== JSON.stringify(expected)) throw Error(JSON.stringify({actual,expected}));
      };
      const capture = selector => [...document.querySelectorAll(selector)].map(card => ({
        id: card.id, title: card.querySelector('.project-title').textContent,
        topics: [...card.querySelectorAll('.project-topic')].map(node => node.textContent),
        program: card.querySelector('.project-program')?.textContent || ''
      }));
      const staticRows = capture('#catalog-static li[id]');
      window.addEventListener('load', () => setTimeout(() => {
        try {
          const cards = capture('article.project-card');
          equal(staticRows, ${JSON.stringify(expected)});
          equal(cards, staticRows);
          const funding = document.querySelector('#project-l902');
          const compute = document.querySelector('#project-p902');
          equal(funding.querySelector('img.project-logo').alt, 'Synthetic Research Lab');
          equal(compute.querySelector('.project-organization-name').textContent, 'Synthetic Computing Center');
          equal(compute.querySelector('img.project-logo'), null);
          equal(compute.querySelector('.project-keyword-chips li').textContent, 'Scene reconstruction');
          equal(compute.querySelector('.project-research-keywords p[lang="ko"]').textContent, '장면 복원');
          equal(compute.querySelector('.project-link').href, 'https://example.org/program');
          const filters = document.querySelectorAll('.timeline-filters select');
          filters[1].value = 'P';
          filters[2].value = 'Compute support';
          filters[2].dispatchEvent(new Event('change'));
          equal([...document.querySelectorAll('.timeline-row[data-project]')].map(row => row.dataset.project), ['P902']);
          equal(document.querySelector('.timeline-project-id').getAttribute('href'), '#project-p902');
          equal(compute.closest('section').id, 'ongoing-projects');
          document.body.dataset.fixtureResult = 'passed';
        } catch (error) { document.body.dataset.fixtureResult = error.message + ' · ' + document.querySelector('#projects-status')?.textContent; }
      }, 0));
    `;
    const template = read('projects.html').replace(/<script[^>]* src="[^"]+"[^>]*><\/script>/g, '')
      .replace(/<link\b[^>]*>/g, '')
      .replace('</body>', () => '<div id="catalog-static">' + fallback + '</div><script>' + setup + '</script><script>' +
        verify + '</script><script>' + read('assets/js/project-timeline.js') + '</script><script>' +
        read('assets/js/site.js') + '</script></body>');
    browser = spawn(chromium, ['--headless', '--no-sandbox', '--disable-dev-shm-usage',
      '--disable-background-networking', '--host-resolver-rules=MAP * ~NOTFOUND',
      '--remote-debugging-port=0', '--user-data-dir=' + join(dir, 'browser'), 'about:blank'],
    {stdio: 'ignore'});
    const activePort = join(dir, 'browser', 'DevToolsActivePort');
    for (let attempt = 0; attempt < 100 && !existsSync(activePort); attempt++) await delay(50);
    const port = readFileSync(activePort, 'utf8').split('\n')[0];
    const endpoint = await fetch('http://127.0.0.1:' + port + '/json/list', {signal: AbortSignal.timeout(5000)});
    const target = (await endpoint.json()).find(item => item.type === 'page');
    socket = new WebSocket(target.webSocketDebuggerUrl);
    await once(socket, 'open');
    let sequence = 0;
    const send = (method, params) => new Promise((resolve, reject) => {
      const id = ++sequence;
      const timeout = setTimeout(() => reject(Error('Chrome command timed out: ' + method)), 5000);
      const receive = event => {
        const reply = JSON.parse(event.data);
        if (reply.id !== id) return;
        socket.removeEventListener('message', receive);
        clearTimeout(timeout);
        if (reply.error) reject(Error(reply.error.message));
        else resolve(reply.result);
      };
      socket.addEventListener('message', receive);
      socket.send(JSON.stringify({id, method, params}));
    });
    const {frameTree} = await send('Page.getFrameTree', {});
    await send('Page.setDocumentContent', {frameId: frameTree.frame.id, html: template});
    let status;
    for (let attempt = 0; attempt < 100 && !status; attempt++) {
      const result = await send('Runtime.evaluate', {expression: 'document.body?.dataset.fixtureResult'});
      status = result.result.value;
      if (!status) await delay(50);
    }
    if (!status) {
      const debug = await send('Runtime.evaluate', {expression: 'JSON.stringify([document.readyState, location.href, document.scripts.length, document.querySelectorAll(".project-card").length, document.querySelector("#projects-status")?.textContent])'});
      assert.fail(debug.result.value);
    }
    assert.equal(status, 'passed');
  } finally {
    socket?.close();
    if (browser && browser.exitCode === null && browser.signalCode === null) {
      const exited = once(browser, 'exit');
      browser.kill();
      await exited;
    }
    rmSync(dir, {recursive: true, force: true});
  }
});
