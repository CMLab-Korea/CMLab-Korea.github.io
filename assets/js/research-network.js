const researchNetwork = (() => {
  const types = ['Academia', 'Industry', 'Research Institute'];
  const regions = ['International', 'Domestic', 'Unknown'];
  const stages = {
    accepted: 'Accepted / Published', early: 'Preprints / Manuscripts', unclassified: 'Unclassified'
  };

  function stage(paper) {
    if (paper.type === 'Preprint') return 'early';
    if (['Conference', 'Journal'].includes(paper.type) && /^(accepted|published)$/i.test(paper.status)) return 'accepted';
    return 'unclassified';
  }

  function build(collaborators, institutions, people, papers, {identityKey, identityNames, authorNames}) {
    const internal = new Set([...people.flatMap(identityNames), identityKey('Jihyong Oh')]);
    const records = new Map();
    const owners = new Map();
    for (const person of collaborators) {
      const key = identityKey(person.person);
      const names = identityNames(person).filter(name => !internal.has(name));
      if (internal.has(key) || !key || !names.length) continue;
      const organization = institutions[person.organization];
      const canonical = organization?.canonical_organization || person.organization;
      const country = person.affiliation_country || organization?.country || institutions[canonical]?.country;
      const verifiedCountry = /^[A-Z]{2}$/.test(country || '') ? country : null;
      if (!records.has(key)) records.set(key, {
        person, institution: canonical, country: verifiedCountry,
        region: !verifiedCountry ? 'Unknown' : verifiedCountry === 'KR' ? 'Domestic' : 'International',
        papers: new Map()
      });
      for (const name of names) {
        if (!owners.has(name)) owners.set(name, new Set());
        owners.get(name).add(key);
      }
    }
    const ambiguousNames = [...owners].filter(([, keys]) => keys.size > 1).map(([name]) => name);
    for (const paper of papers) {
      for (const author of authorNames(paper.authors)) {
        const keys = owners.get(identityKey(author));
        if (keys?.size !== 1) continue;
        const record = records.get(keys.values().next().value);
        if (!record.person.exclude_paper_ids?.includes(paper.id)) record.papers.set(paper.id, paper);
      }
    }
    return {entries: [...records.values()], ambiguousNames};
  }

  function summarize(entries) {
    const institutions = new Set();
    const activeInstitutions = new Set();
    const countries = new Set();
    const papers = new Map();
    let active = 0;
    for (const entry of entries) {
      if (entry.institution) institutions.add(entry.institution);
      if (entry.country) countries.add(entry.country);
      if (entry.person.ongoing === true) {
        active++;
        if (entry.institution) activeInstitutions.add(entry.institution);
      }
      for (const [id, paper] of entry.papers) papers.set(id, paper);
    }
    const counts = {accepted: 0, early: 0, unclassified: 0, preprints: 0, manuscripts: 0};
    for (const paper of papers.values()) {
      counts[stage(paper)]++;
      if (stage(paper) === 'early' && /^preprint$/i.test(paper.venue_short)) counts.preprints++;
      if (stage(paper) === 'early' && /^manuscript$/i.test(paper.venue_short)) counts.manuscripts++;
    }
    return {
      collaborators: entries.length, institutions: institutions.size, activeCollaborators: active,
      activeInstitutions: activeInstitutions.size, papers: papers.size, countries: [...countries].sort(),
      publicationIds: [...papers.keys()].sort((a, b) => a - b),
      institutionIds: [...institutions].sort(),
      ...counts
    };
  }

  function snapshot(entries, now = new Date(), catalog = []) {
    const total = summarize(entries);
    const uniqueCatalog = new Map(catalog.map(paper => [paper.id, paper]));
    const denominators = {papers: uniqueCatalog.size, accepted: 0, early: 0, unclassified: 0};
    for (const paper of uniqueCatalog.values()) denominators[stage(paper)]++;
    const coverage = Object.fromEntries(['papers', 'accepted', 'early'].map(key => {
      const n = denominators[key];
      return [key, {numerator: total[key], denominator: n, percent: n ? Math.round(1000 * total[key] / n) / 10 : null}];
    }));
    const group = (region, type) => summarize(entries.filter(entry =>
      (!region || entry.region === region) && (!type || entry.person.category === type)));
    return {
      generatedAt: now.toISOString(),
      scope: 'Public Website collaborator registry and canonical Publication Catalog. Current affiliations.',
      counting: 'Collaborators by normalized identity, institutions by canonical ID, papers by Publication ID. Subgroups may overlap. Missing affiliation countries remain unverified. Active refers to collaborators.',
      sources: Object.fromEntries(['collaborators', 'institutions', 'people', 'publications'].map(key =>
        [key, `https://cmlab-korea.github.io/data/${key}.json`])),
      total, coverage,
      regions: Object.fromEntries(regions.map(region => [region, group(region)])),
      types: Object.fromEntries(types.map(type => [type, group(null, type)])),
      matrix: Object.fromEntries(regions.map(region => [region, Object.fromEntries(types.map(type => [type, group(region, type)]))]))
    };
  }

  function coverageLabel(metric) {
    if (metric.percent === null) return '—';
    return `${metric.numerator} / ${metric.denominator} (${metric.percent.toFixed(1)}%)`;
  }

  function figure(data) {
    const {total, regions: region, types: type} = data;
    const rows = [
      ['People and institutions', [
        ['Collaborators', total.collaborators], ['Unique institutions', total.institutions],
        ['International / Domestic', `${region.International.collaborators} / ${region.Domestic.collaborators}`],
        ['Active collaborators', total.activeCollaborators]
      ]],
      ['Collaboration by institution type', [
        ['Academia', type.Academia.collaborators], ['Industry', type.Industry.collaborators],
        ['Research institute', type['Research Institute'].collaborators], ['Unverified region', region.Unknown.collaborators]
      ]],
      ['Unique collaborative papers', [
        ['Total', total.papers], ['Accepted / Published', total.accepted],
        ['Preprint', total.preprints], ['Manuscript', total.manuscripts]
      ]]
    ];
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 685" width="1200" height="685" role="img">
<title>CMLab Research Network</title>
<rect width="1200" height="685" fill="white"/>
<g font-family="Arial, sans-serif" fill="#122044">
<text x="48" y="67" font-size="36" font-weight="700">CMLab Research Network</text>
<text x="48" y="99" font-size="17">Registered collaborators and linked publications · Snapshot ${data.generatedAt.slice(0, 10)} UTC</text>
${rows.map(([heading, cards], row) => {
  const y = 141 + 143 * row;
  return `<text x="48" y="${y}" font-size="18" font-weight="700">${heading}</text>` +
    cards.map(([label, value], col) => {
      const x = 48 + col * 278;
      return `<rect x="${x}" y="${y+15}" width="265" height="100" rx="8" fill="#eef3fc"/>
<text x="${x+16}" y="${y+62}" font-size="30" font-weight="700" fill="#1c4392">${value}</text>
<text x="${x+16}" y="${y+89}" font-size="16">${label}</text>`;
    }).join('');
}).join('')}
<text x="48" y="585" font-size="17" font-weight="700">Catalog coverage  ${coverageLabel(data.coverage.papers)}</text>
<text x="48" y="614" font-size="14">Sources: cmlab-korea.github.io/data/{collaborators,institutions,people,publications}.json</text>
<text x="48" y="639" font-size="14">Current workplace determines region. Counts deduplicate institution IDs and Publication IDs.</text>
</g></svg>`;
  }

  function summary(data, language) {
    const t = data.total;
    const international = data.regions.International;
    const unknown = data.regions.Unknown.collaborators;
    const other = t.unclassified || t.early - t.preprints - t.manuscripts;
    if (language === 'ko') {
      return `CMLab 공동연구 네트워크 · ${data.generatedAt} (UTC)
공개 Registry 기준 협력자 ${t.collaborators}명, 소속 기관 ${t.institutions}곳, 고유 공동논문 ${t.papers}편입니다. 정식 채택·게재 ${t.accepted}편, Preprint·Manuscript ${t.early}편(Preprint ${t.preprints}, Manuscript ${t.manuscripts})${other ? ', 세부 상태 미분류 포함' : ''}입니다.
진행 중 표시 협력자는 ${t.activeCollaborators}명(${t.activeInstitutions}개 기관)입니다. 확인된 해외 소속은 ${international.collaborators}명(${international.institutions}개 기관)이며 ${unknown ? `${unknown}명의 근무 소속 지역이 미확인입니다.` : `확인된 국가·지역은 ${t.countries.length}곳입니다.`}
전체 Catalog 대비 등록 협력자 논문 비율은 ${coverageLabel(data.coverage.papers)}이며, 채택·게재 ${coverageLabel(data.coverage.accepted)}, Preprint·Manuscript ${coverageLabel(data.coverage.early)}입니다.
협력자는 정규화한 등록 인물, 기관은 대표 기관 ID, 논문은 Publication ID로 중복 제거했습니다. 지역은 현재 근무 소속 기준이며, 하위 그룹별 논문 수는 서로 겹칠 수 있습니다.`;
    }
    return `CMLab Research Network · ${data.generatedAt} (UTC)
The public registry records ${t.collaborators} collaborators, ${t.institutions} affiliated institutions and ${t.papers} unique collaborative papers. This includes ${t.accepted} accepted or published papers and ${t.early} preprints or manuscripts (${t.preprints} preprints and ${t.manuscripts} manuscripts)${other ? ', with additional status details in the statistics export' : ''}.
The registry flags ${t.activeCollaborators} active collaborators at ${t.activeInstitutions} institutions. Verified international affiliations cover ${international.collaborators} collaborators at ${international.institutions} institutions. ${unknown ? `Affiliation region is unverified for ${unknown} collaborators.` : `The registry covers ${t.countries.length} verified countries or regions.`}
Registered-collaborator coverage of the full Catalog is ${coverageLabel(data.coverage.papers)} overall, ${coverageLabel(data.coverage.accepted)} accepted/published and ${coverageLabel(data.coverage.early)} preprints/manuscripts.
Counts deduplicate registered identities, canonical institution IDs and Publication IDs. Geography reflects current affiliations. Papers can appear in multiple subgroups.`;
  }

  function mount(root, entries, papers, grid, node) {
    const controls = root.querySelector('form');
    const filters = Object.fromEntries([...controls.querySelectorAll('select')].map(select => [select.name, select]));
    const matrix = root.querySelector('.network-matrix tbody');
    const notice = root.querySelector('.network-notice');
    const results = root.querySelector('.network-results');
    const feedback = root.querySelector('.network-feedback');
    const data = snapshot(entries, new Date(), papers);
    const t = data.total;
    const international = data.regions.International;
    const unknown = data.regions.Unknown.collaborators;

    function apply() {
      let shown = 0;
      for (const entry of entries) {
        const selectedStage = filters.stage.value;
        const links = entry.card.querySelectorAll('[data-network-stage]');
        const matchesStage = !selectedStage || [...entry.papers.values()].some(paper => stage(paper) === selectedStage);
        const visible = matchesStage && (!filters.type.value || entry.person.category === filters.type.value)
          && (!filters.region.value || entry.region === filters.region.value)
          && (!filters.active.value || entry.person.ongoing === true);
        entry.card.hidden = !visible;
        links.forEach(link => { link.hidden = !!selectedStage && link.dataset.networkStage !== selectedStage; });
        if (visible) shown++;
      }
      for (const group of grid.querySelectorAll('.collab-cards')) {
        group.hidden = !group.querySelector('.collab-card:not([hidden])');
        group.previousElementSibling.hidden = group.hidden;
      }
      results.textContent = `Showing ${shown} of ${entries.length} collaborators`;
    }

    function filterButton(label, assignments, className = '') {
      const button = node('button', className, label);
      button.type = 'button';
      button.addEventListener('click', () => {
        for (const [name, value] of Object.entries(assignments)) filters[name].value = value;
        apply();
      });
      return button;
    }

    const keyMetrics = root.querySelector('.network-metrics');
    for (const [name, value, filter] of [
      ['Research Collaborators', t.collaborators, null],
      ['Affiliated Institutions', t.institutions, null],
      ['Verified International Institutions', international.institutions, {region: 'International'}],
      ['Unique Collaborative Papers', t.papers, null]
    ]) {
      const metric = filter ? filterButton(undefined, filter, 'stat network-metric') : node('div', 'stat network-metric');
      metric.append(node('strong', '', value), node('span', '', name));
      keyMetrics.append(metric);
    }
    const breakdown = root.querySelector('.network-breakdown');
    for (const key of ['accepted', 'early', 'unclassified']) {
      if (key === 'unclassified' && !t[key]) continue;
      breakdown.append(filterButton(`${t[key]} ${stages[key]}`, {stage: key}));
    }
    breakdown.append(filterButton(`${t.activeCollaborators} Active Collaborators`, {active: 'yes'}));
    breakdown.append(node('span', '', `${t.activeInstitutions} Institutions with Active Collaborators`));
    root.querySelector('.network-paper-bar').replaceChildren(...['accepted', 'early', 'unclassified'].map(key => {
      const segment = node('span', `network-segment-${key}`);
      segment.style.flexGrow = t[key];
      segment.style.display = t[key] ? '' : 'none';
      return segment;
    }));
    notice.textContent = `${international.collaborators} collaborators have verified international affiliations. ${t.countries.length} verified countries or regions · ${unknown} unverified affiliations. Groups use current affiliations. Papers may appear in multiple groups.`;

    root.querySelector('.network-coverage').textContent = `Registered collaborators’ share of the publication catalog: ${coverageLabel(data.coverage.papers)} overall · ${coverageLabel(data.coverage.accepted)} accepted/published · ${coverageLabel(data.coverage.early)} preprints/manuscripts.`;

    for (const heading of root.querySelectorAll('[data-network-type]')) {
      const type = heading.dataset.networkType;
      heading.append(filterButton(type, {type, region: ''}));
    }
    for (const region of regions) {
      if (region === 'Unknown' && !unknown) continue;
      const row = node('tr');
      const heading = node('th');
      heading.scope = 'row';
      heading.append(filterButton(region === 'Unknown' ? 'Unverified' : region, {region, type: ''}));
      row.append(heading);
      for (const type of types) {
        const cell = node('td');
        const stats = data.matrix[region][type];
        const details = node('details');
        details.append(node('summary', '', `${stats.papers} papers`),
          node('p', '', `${stats.collaborators} collaborators · ${stats.institutions} institutions`),
          node('p', '', `${stats.accepted} accepted/published · ${stats.early} preprints/manuscripts · ${stats.activeCollaborators} active`),
          filterButton('Filter cards', {region, type}));
        cell.append(details);
        row.append(cell);
      }
      matrix.append(row);
    }

    controls.addEventListener('change', apply);
    controls.addEventListener('reset', event => {
      event.preventDefault();
      for (const filter of Object.values(filters)) filter.value = '';
      apply();
    });
    controls.addEventListener('submit', event => event.preventDefault());
    for (const button of root.querySelectorAll('[data-network-copy]')) {
      button.addEventListener('click', async () => {
        const value = summary(data, button.dataset.networkCopy);
        try {
          await navigator.clipboard.writeText(value);
          feedback.textContent = 'Summary copied.';
        } catch {
          const fallback = root.querySelector('.network-copy-fallback');
          fallback.hidden = false;
          fallback.value = value;
          fallback.focus();
          fallback.select();
          feedback.textContent = 'Select and copy the summary below.';
        }
      });
    }
    for (const button of root.querySelectorAll('[data-network-download]')) {
      button.addEventListener('click', () => {
        const format = button.dataset.networkDownload;
        const svg = format === 'svg';
        const content = svg ? figure(data) : JSON.stringify(data, null, 2);
        const url = URL.createObjectURL(new Blob([content], {type: svg ? 'image/svg+xml' : 'application/json'}));
        const link = node('a');
        link.href = url;
        link.download = `cmlab-network-${data.generatedAt.slice(0, 10)}.${format}`;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        feedback.textContent = svg ? 'Figure downloaded.' : 'Statistics downloaded.';
      });
    }
    apply();
    root.hidden = false;
  }

  return {build, stage, snapshot, summary, figure, mount};
})();
if (typeof module !== 'undefined') module.exports = researchNetwork;
