const test = require('node:test');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {mkdtempSync, readFileSync, rmSync} = require('node:fs');
const {tmpdir} = require('node:os');
const {join, resolve} = require('node:path');
const {withChromium} = require('./chromium-fixture.cjs');
const network = require('../assets/js/research-network.js');
require('../assets/js/journal-metrics.js');
const {summarize} = globalThis.CMLabJournalMetrics;

const root = resolve(__dirname, '..');
const read = file => readFileSync(file, 'utf8');
const presentation = read(join(root, 'assets/js/presentation.js'));
const site = read(join(root, 'assets/js/site.js'));
const metrics = read(join(root, 'assets/js/journal-metrics.js'));
const helpers = Function(['authorNames', 'identityNames', 'identityKey']
  .map(name => site.match(new RegExp(`^  function ${name}\\(.*?^  }`, 'ms'))[0]).join('\n') +
  ';return {authorNames,identityNames,identityKey};')();

async function waitFor(expression) {
  for (let attempt = 0; attempt < 30; attempt++) {
    if (expression()) return;
    await new Promise(resolve => setTimeout(resolve, 20));
  }
  throw Error('Publication fixture did not render');
}

test('publication lifecycle feeds cards, JCR, statistics, news and staged outputs', {timeout: 60_000}, async () => {
  const dir = mkdtempSync(join(tmpdir(), 'cmlab-publication-lifecycle-'));
  try {
    execFileSync('python3', ['-B', 'tests/fixtures/publication_lifecycle.py', dir], {cwd: root});
    await withChromium(async render => {
      for (const state of ['accepted', 'published']) {
        const folder = join(dir, state);
        const json = Object.fromEntries(['publications', 'news', 'journals', 'research-output'].map(key =>
          [key, JSON.parse(read(join(folder, 'data', key + '.json')))]));
        json.news.push({date: '2026-12-17', category: 'Service', headline: 'Synthetic service announcement'});
        const papers = json.publications;
        const journal = papers.find(p => p.id === 101);
        assert.equal(journal.status, state === 'accepted' ? 'Accepted' : 'Published');
        assert.equal(journal.year, state === 'accepted' ? 2026 : 2027);
        assert.equal(journal.venue_short, 'Synth');
        assert.equal(papers.find(p => p.id === 102).venue_short, "SConf'26");
        const review = summarize(papers, json.journals);
        assert.deepEqual([...review.metricsByPaper.keys()], [101]);
        assert.equal(review.counts.total, 2);
        assert.equal(review.counts.scieVerified, Number(state === 'published'));
        assert.deepEqual(review.review.map(entry => [entry.paper.id, entry.status]), [[103, 'no-verified-common-edition']]);

        const snapshot = items => network.snapshot(network.build(
          [{person:'Synthetic Collaborator', organization:'lab', category:'Academia'}],
          {lab:{country:'KR'}}, [], items, helpers).entries);
        const original = papers.map(p => ({...p, type:'Preprint', status:'Preprint / Under Review'}));
        assert.deepEqual([snapshot(original).total.accepted, snapshot(original).total.early], [0,4]);
        assert.deepEqual([snapshot(papers).total.accepted, snapshot(papers).total.early], [3,1]);

        const page = path => read(join(folder, path))
          .replace(/<script[^>]* src="[^"]+"[^>]*><\/script>/g, '')
          .replace(/<link\b[^>]*>/g, '')
          .replace('</body>', () => `<script>
            window.fetch = async url => {
              const key = url.match(/data\\/([\\w-]+)\\.json$/)?.[1];
              const data = (${JSON.stringify(json)})[key];
              return {ok: data !== undefined, json: async () => data};
            };
            </script><script>${metrics}</script><script>${presentation}</script><script>${site}</script></body>`);
        const publication = page('publications.html');
        const fallback = publication.split('id="paper-101"')[1].split('</li>')[0];
        assert.match(fallback, /2025 JCR Data \/ 2026 Release/);
        assert.match(fallback, / · Journal · /);
        assert.doesNotMatch(fallback, / · (Accepted|Published)\b/);
        const conference = publication.split('id="paper-102"')[1].split('</li>')[0];
        assert.match(conference, / · Conference/);
        assert.doesNotMatch(conference, / · (Accepted|Published)\b/);
        assert(!publication.split('id="paper-103"')[1].split('</li>')[0].includes('JCR Data'));

        assert.equal(await render(publication, `(async()=>{
          await (${waitFor})(()=>document.querySelector('article#paper-101 .journal-metric-badge'));
          const badge=document.querySelector('article#paper-101 .journal-metric-badge');
          badge.scrollIntoView({block:'center'});
          badge.click();
          const panel=document.getElementById(badge.getAttribute('aria-controls'));
          const open=badge.getAttribute('aria-expanded')==='true' && panel.textContent.includes('JCR Subject Categories');
          document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));
          return open && badge.getAttribute('aria-expanded')==='false'
            && document.querySelector('article#paper-102 .venue-kind').textContent==='Conference'
            && document.querySelector('article#paper-101 .venue-kind').textContent==='Journal'
            && document.querySelectorAll('.journal-metric-badge').length===1
            && document.querySelector('#journal-coverage').textContent.includes('1/2 Accepted / Published')
            && document.querySelector('#journal-metrics-rows tr').lastElementChild.textContent==='1'
            && document.querySelector('[data-stat="total"]').textContent==='3';
        })()`), true);

        if(state==='accepted'){
          assert.equal(await render(page('index.html'), `(async()=>{
            const list = document.querySelector('#news-list');
            await (${waitFor})(()=>list.textContent.includes('Synthetic service announcement'));
            const filter = [...document.querySelectorAll('#news-filters button')].find(button => button.textContent === 'Service');
            filter.click();
            return list.querySelector('.news-headline').textContent === 'Synthetic service announcement'
              && list.querySelector('time').textContent === 'Dec 2026';
          })()`), true);
          for (const [path, headline] of [['index.html','Synthetic acceptance'],['ko/index.html','가상 게재 승인']]){
            const html=page(path);
            if(path==='index.html') {
              assert(html.includes('<time datetime="2026-12-17">Dec 2026</time>'));
              assert(html.includes(headline));
            } else {
              assert(!html.includes('id="ko-updates"'));
            }
            assert.equal(await render(html, `(async()=>{
              await (${waitFor})(()=>document.querySelector('#featured-work .feature-card'));
              return [...document.querySelectorAll('[data-stat="total"],[data-stat="journal"],[data-stat="conference"],[data-stat="preprint"]')]
                .every(e=>e.textContent===({total:'3',journal:'2',conference:'1',preprint:'1'})[e.dataset.stat])
                && document.body.innerText.includes(${JSON.stringify(headline)}) === ${path==='index.html'};
            })()`), true);
          }
        }
      }
    });
  } finally {
    rmSync(dir, {recursive: true, force: true});
  }
});
