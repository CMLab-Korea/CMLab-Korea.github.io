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
      ...counts
    };
  }

  function snapshot(entries, now = new Date()) {
    const group = (region, type) => summarize(entries.filter(entry =>
      (!region || entry.region === region) && (!type || entry.person.category === type)));
    return {
      generatedAt: now.toISOString(),
      scope: 'Public Website collaborator registry and canonical Publication Catalog. Current affiliations.',
      counting: 'Collaborators by normalized identity, institutions by canonical ID, papers by Publication ID. Subgroups may overlap. Missing affiliation countries remain unverified. Active refers to collaborators.',
      total: summarize(entries),
      regions: Object.fromEntries(regions.map(region => [region, group(region)])),
      types: Object.fromEntries(types.map(type => [type, group(null, type)])),
      matrix: Object.fromEntries(regions.map(region => [region, Object.fromEntries(types.map(type => [type, group(region, type)]))]))
    };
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
협력자는 정규화한 등록 인물, 기관은 대표 기관 ID, 논문은 Publication ID로 중복 제거했습니다. 지역은 현재 근무 소속 기준이며, 하위 그룹별 논문 수는 서로 겹칠 수 있습니다.`;
    }
    return `CMLab Research Network · ${data.generatedAt} (UTC)
The public registry records ${t.collaborators} collaborators, ${t.institutions} affiliated institutions and ${t.papers} unique collaborative papers. This includes ${t.accepted} accepted or published papers and ${t.early} preprints or manuscripts (${t.preprints} preprints and ${t.manuscripts} manuscripts)${other ? ', with additional status details in the statistics export' : ''}.
The registry flags ${t.activeCollaborators} active collaborators at ${t.activeInstitutions} institutions. Verified international affiliations cover ${international.collaborators} collaborators at ${international.institutions} institutions. ${unknown ? `Affiliation region is unverified for ${unknown} collaborators.` : `The registry covers ${t.countries.length} verified countries or regions.`}
Counts deduplicate registered identities, canonical institution IDs and Publication IDs. Geography reflects current affiliations. Papers can appear in multiple subgroups.`;
  }

  function mount(root, entries, grid, node) {
    const controls = root.querySelector('form');
    const filters = Object.fromEntries([...controls.querySelectorAll('select')].map(select => [select.name, select]));
    const matrix = root.querySelector('.network-matrix tbody');
    const notice = root.querySelector('.network-notice');
    const results = root.querySelector('.network-results');
    const feedback = root.querySelector('.network-feedback');
    const data = snapshot(entries);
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
    notice.textContent = `${international.collaborators} collaborators have verified international affiliations. ${unknown ? `${unknown} collaborators have an unverified region.` : `${t.countries.length} verified countries or regions.`} Groups use current affiliations. Papers may appear in multiple groups.`;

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
    root.querySelector('[data-network-download]').addEventListener('click', () => {
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'}));
      const link = node('a');
      link.href = url;
      link.download = `cmlab-network-${data.generatedAt.slice(0, 10)}.json`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      feedback.textContent = 'Statistics downloaded.';
    });
    apply();
    root.hidden = false;
  }

  return {build, stage, snapshot, summary, mount};
})();
if (typeof module !== 'undefined') module.exports = researchNetwork;
