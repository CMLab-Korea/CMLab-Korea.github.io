/* Academic Horizon uses the Projects Timeline pattern: one proportional day
   scale, shared monthly ticks, and a sticky label beside each scrolling lane. */
(() => {
  const DAY = 86400000;
  const korea = 'Asia/Seoul';
  const kstClock = new Intl.DateTimeFormat('sv-SE', {
    timeZone: korea, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23'
  });
  const monthLabel = new Intl.DateTimeFormat('en', {year: 'numeric', month: 'short', timeZone: 'UTC'});
  const dayLabel = new Intl.DateTimeFormat('en', {dateStyle: 'medium', timeZone: 'UTC'});
  const kstLabel = new Intl.DateTimeFormat('en-GB', {timeZone: korea, dateStyle: 'medium', timeStyle: 'short'});
  const kinds = {submission: 'Submission and deadlines', decision: 'Decision and release',
    rebuttal: 'Rebuttal and discussion', meeting: 'Conference and workshops'};

  function civilPosition(instant, official, useKst) {
    const timed = instant.includes('T');
    const label = timed && useKst ? kstClock.format(new Date(instant)).replace(' ', 'T') : official;
    return Date.parse(label + (label.includes('T') ? 'Z' : 'T00:00:00Z')) / DAY;
  }

  function monthBoundary(anchor, offset = 0) {
    const date = new Date(anchor * DAY);
    return Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + offset, 1) / DAY;
  }

  function clip(start, end, first, last) {
    if (end === null) return start >= first && start < last ? [start, start] : null;
    return start < last && end > first ? [Math.max(start, first), Math.min(end, last)] : null;
  }

  if (typeof module !== 'undefined') module.exports = {civilPosition, monthBoundary, clip};
  if (typeof document === 'undefined') return;

  const horizon = document.querySelector('#academic-horizon');
  const chart = horizon?.querySelector('.horizon-chart');
  if (!chart) return;
  const make = (type, className = '', text = '') => {
    const element = document.createElement(type);
    element.className = className;
    element.textContent = text;
    return element;
  };
  const button = (text, className = '') => {
    const control = make('button', className, text);
    control.type = 'button';
    return control;
  };

  const zone = horizon.querySelector('.horizon-zone');
  const zoneSelect = zone.querySelector('select');
  const list = horizon.querySelector('.horizon-mobile');
  const editions = [...horizon.querySelectorAll('.horizon-lanes > section')].map(section => ({
    section, label: section.querySelector('h3').textContent,
    rows: [...section.querySelectorAll('li[data-order]')]
  }));
  const all = editions.flatMap(edition => edition.rows.map(row => ({edition, row})));
  const readPosition = (row, end = false) => civilPosition(
    end ? row.dataset.end : row.dataset.order, end ? row.dataset.endDay : row.dataset.day,
    zoneSelect.value === 'kst'
  );
  const todayDay = () => Math.floor(civilPosition(new Date().toISOString(), '', true));
  let first = monthBoundary(todayDay());
  const compact = matchMedia('(max-width: 620px)');
  const controls = make('div', 'horizon-tools');
  const previous = button('Previous');
  const next = button('Next');
  const today = button('Today');
  const rangeLabel = make('label', '', 'Range ');
  const range = make('select');
  for (const [value, text] of [[3, '3 months'], [6, '6 months'], [12, '1 year']]) {
    range.add(new Option(text, value));
  }
  range.value = compact.matches ? 3 : 12;
  rangeLabel.append(range);
  controls.append(previous, today, next, rangeLabel, zone);
  zone.hidden = false;
  const windowLabel = make('p', 'horizon-window');
  windowLabel.setAttribute('aria-live', 'polite');
  const legend = make('ul', 'horizon-legend');
  legend.setAttribute('aria-label', 'Schedule types');
  for (const [kind, title] of Object.entries(kinds)) {
    const item = make('li', '', title);
    item.dataset.kind = kind;
    legend.append(item);
  }
  const scroller = make('div', 'horizon-scroll');
  scroller.tabIndex = 0;
  scroller.setAttribute('role', 'region');
  scroller.setAttribute('aria-label', 'Conference timeline, horizontally scrollable');
  const grid = make('div', 'horizon-grid');
  scroller.append(grid);

  const dialog = make('dialog', 'horizon-milestone-dialog');
  const close = button('Close');
  const detailTitle = make('h3');
  detailTitle.id = 'horizon-milestone-title';
  dialog.setAttribute('aria-labelledby', detailTitle.id);
  const detailBody = make('div');
  dialog.append(close, detailTitle, detailBody);
  close.addEventListener('click', () => dialog.close());

  function showDetail(edition, row, trigger) {
    detailTitle.textContent = row.querySelector('a').textContent;
    const dates = [...row.querySelectorAll('time')];
    const source = row.querySelector('a').cloneNode(true);
    source.textContent = 'Official milestone source';
    const official = make('p', '', 'Official: ' + dates.map(t => t.dataset.official).join(' – '));
    const times = dates.filter(t => t.dateTime.includes('T'));
    const koreaDate = make('p', '', times.length
      ? 'KST: ' + times.map(t => kstLabel.format(new Date(t.dateTime))).join(' – ')
      : 'Exact KST time not published; official date labels are preserved.');
    const provenance = make('p');
    provenance.append(source, ' · ', row.querySelector('small').textContent);
    detailBody.replaceChildren(make('p', '', edition.label), official, koreaDate,
      edition.section.querySelector('.horizon-place').cloneNode(true), provenance);
    const policies = [...edition.section.querySelectorAll('.horizon-policy-fact')];
    const papers = edition.section.querySelector('.horizon-papers');
    const policyList = make('ul');
    for (const item of policies) policyList.append(item.cloneNode(true));
    detailBody.append(make('h4', '', 'Author policy'), policies.length ? policyList : make('p', '', 'Official policy pending.'),
      make('h4', '', 'CMLab publications'), papers ? papers.cloneNode(true) : make('p', '', 'No linked publications.'));
    detailBody.querySelectorAll('a[href^="#paper-"]').forEach(link => link.addEventListener('click', () => dialog.close()));
    dialog.addEventListener('close', () => trigger.focus({preventScroll: true}), {once: true});
    dialog.showModal();
    close.focus();
  }

  const nextSummary = horizon.querySelector('.horizon-next');
  const upcoming = all.filter(({row}) => {
    if (row.dataset.status !== 'scheduled') return false;
    const {order, end, basis} = row.dataset;
    if (order.includes('T')) return end ? Date.parse(end) > Date.now() : Date.parse(order) >= Date.now();
    const day = basis === 'AoE' ? Math.floor((Date.now() - DAY / 2) / DAY) : todayDay();
    return end ? Date.parse(end) / DAY > day : Date.parse(order) / DAY >= day;
  }).sort((a, b) => a.row.dataset.order.localeCompare(b.row.dataset.order))[0];
  if (upcoming) {
    const times = [...upcoming.row.querySelectorAll('time')].map(t => t.cloneNode(true));
    nextSummary.replaceChildren('Next · ' + upcoming.edition.label + ' · '
      + upcoming.row.querySelector('a').textContent + ' · ', times[0]);
    if (times[1]) nextSummary.append(' – ', times[1]);
  } else {
    nextSummary.textContent = 'Official milestones pending';
  }

  const originals = [...horizon.querySelectorAll('time')];
  originals.forEach(t => { t.dataset.official = t.textContent; });
  const copies = new Map(all.map(({edition, row}) => {
    const copy = row.cloneNode(true);
    copy.prepend(make('strong', '', edition.label + ' · '));
    return [row, copy];
  }));
  function refreshLabels() {
    for (const t of [...originals, ...[...copies.values()].flatMap(row => [...row.querySelectorAll('time')])]) {
      t.textContent = zoneSelect.value === 'kst' && t.dateTime.includes('T')
        ? kstLabel.format(new Date(t.dateTime)) + ' KST' : t.dataset.official;
    }
    list.replaceChildren(...[...all].sort((a, b) => readPosition(a.row) - readPosition(b.row))
      .map(({row}) => copies.get(row)));
  }

  function draw() {
    const months = Number(range.value);
    const last = monthBoundary(first, months);
    const position = day => 100 * (day - first) / (last - first);
    const nowDay = todayDay();
    const tick = (track, day, className, text = '') => {
      const mark = make('span', className, text);
      mark.style.left = position(day) + '%';
      mark.setAttribute('aria-hidden', 'true');
      track.append(mark);
    };
    const lane = (label, axis = false) => {
      const row = make('div', 'horizon-lane' + (axis ? ' horizon-axis' : ''));
      const key = make(axis ? 'span' : 'a', 'horizon-lane-label', axis ? label : label.label);
      if (!axis) key.href = '#' + label.section.id;
      const track = make('div', 'horizon-track');
      for (let i = 0; i < months; i++) {
        const day = monthBoundary(first, i);
        tick(track, day, 'horizon-tick', axis ? monthLabel.format(day * DAY) : '');
      }
      if (nowDay >= first && nowDay < last) tick(track, nowDay, 'horizon-now', axis ? 'Today' : '');
      row.append(key, track);
      return {row, track};
    };

    const heading = lane('Conference', true);
    grid.replaceChildren(heading.row);
    const minimumTrack = Math.max(560, months * 72);
    grid.style.setProperty('--horizon-track-min', minimumTrack + 'px');
    for (const edition of editions) {
      const {row, track} = lane(edition);
      grid.append(row);
      const ends = [];
      for (const event of [...edition.rows].sort((a, b) => readPosition(a) - readPosition(b))) {
        const start = readPosition(event);
        const end = event.dataset.end ? readPosition(event, true) : null;
        const visible = clip(start, end, first, last);
        if (!visible) continue;
        const [left, right] = visible.map(position);
        // Reserve space around each marker for a 44px touch target, even at minimum width.
        const margin = 5200 / minimumTrack;
        let level = ends.findIndex(edge => edge <= left - margin / 2);
        if (level < 0) level = ends.length;
        ends[level] = right + margin / 2;
        const marker = make('span', 'horizon-marker' + (end === null ? ' horizon-point' : ' horizon-bar'));
        marker.dataset.kind = event.dataset.kind;
        marker.dataset.start = start;
        if (end !== null) marker.dataset.end = end;
        marker.style.left = left + '%';
        marker.style.width = (right - left) + '%';
        marker.style.top = (level * 46) + 'px';
        const trigger = button('', 'horizon-marker-trigger');
        trigger.setAttribute('aria-label', edition.label + ': ' + event.textContent);
        trigger.title = trigger.getAttribute('aria-label');
        trigger.addEventListener('click', () => showDetail(edition, event, trigger));
        marker.append(trigger);
        track.append(marker);
      }
      track.style.minHeight = Math.max(1, ends.length) * 46 + 'px';
    }
    windowLabel.textContent = dayLabel.format(first * DAY) + ' – ' + dayLabel.format((last - 1) * DAY)
      + ' · Today: ' + dayLabel.format(nowDay * DAY) + ' (KST)';
  }

  for (const [control, direction] of [[previous, -1], [next, 1]]) {
    control.addEventListener('click', () => {
      first = monthBoundary(first, direction * Number(range.value));
      scroller.scrollLeft = 0;
      draw();
    });
  }
  today.addEventListener('click', () => {
    first = monthBoundary(todayDay());
    draw();
    const line = grid.querySelector('.horizon-axis .horizon-now');
    if (line) {
      const label = grid.querySelector('.horizon-lane-label').offsetWidth;
      scroller.scrollLeft = Math.max(0, line.getBoundingClientRect().left - scroller.getBoundingClientRect().left
        + scroller.scrollLeft - label - 12);
    }
  });
  range.addEventListener('change', draw);
  zoneSelect.addEventListener('change', () => { refreshLabels(); draw(); });
  chart.append(controls, windowLabel, legend, scroller, dialog);
  chart.hidden = false;
  list.hidden = false;
  horizon.classList.add('horizon-timeline-ready');
  refreshLabels();
  draw();
})();
