/* Calendar days are represented as UTC day numbers after selecting the Seoul date.
   The timeline and duration meters use half-open ranges [start, end + 1 day). */
const projectTimeline = (() => {
  const DAY = 86400000;
  const presentation = typeof module !== 'undefined' ? require('./presentation.js') : null;
  const formatting = () => presentation || window.CMLabPresentation;
  const dayNumber = (year, month, date = 1) => Date.UTC(year, month - 1, date) / DAY;
  const label = day => new Date(day * DAY).toISOString().slice(0, 10);
  const parts = day => label(day).split('-').map(Number);
  const phaseLabels = {ongoing: 'Ongoing', completed: 'Completed', upcoming: 'Upcoming'};
  const dateFormat = new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit'
  });
  const koreaToday = now => dayNumber(...dateFormat.format(now).split('-').map(Number));
  const between = (n, lo, hi) => Math.min(hi, Math.max(lo, n));

  function duration(project, today) {
    const start = dayNumber(...project.start.split('-').map(Number));
    const [year, month, date] = project.end.split('-').map(Number);
    const end = date ? dayNumber(year, month, date + 1) : dayNumber(year, month + 1);
    const phase = today < start ? 'upcoming' : today >= end ? 'completed' : 'ongoing';
    const elapsed = between(today - start, 0, end - start);
    const percent = phase === 'completed' ? 100 : Math.min(99, Math.round(100 * elapsed / (end - start)));
    return {start, end, phase, elapsed, percent};
  }

  function durationNote(project, dates, today) {
    const days = n => `${n} ${n === 1 ? 'day' : 'days'}`;
    if (dates.phase === 'upcoming') return `Starts in ${days(dates.start - today)} · Start: ${formatting().dateLabel(project.start)}`;
    if (dates.phase === 'completed') return `Project period ended · End: ${formatting().dateLabel(project.end)}`;
    return `${days(dates.end - today)} remaining · Scheduled end: ${formatting().dateLabel(project.end)}`;
  }

  function renderDashboard(root, projects, organizations, cards, roles) {
    const find = selector => root.querySelector(selector);
    const scroller = find('.timeline-scroll');
    const grid = find('.timeline-grid');
    const tooltip = find('[role="tooltip"]');
    const summary = find('.timeline-window');
    const panel = find('#timeline-panel');
    const toggle = find('.timeline-toggle');
    const statusToggle = find('.timeline-status-toggle');
    const filters = [...root.querySelectorAll('.timeline-filters select')];
    const [phaseFilter, roleFilter, supportFilter] = filters;
    const scale = find('.timeline-scale');
    const previous = find('[data-step="-1"]');
    const next = find('[data-step="1"]');
    const rows = new Map();
    const records = new Map();
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    let today, anchor, current, first, last;
    let highlightTimer, spotlight;

    const element = (tag, className, text) => {
      const item = document.createElement(tag);
      item.className = className;
      if (text !== undefined) item.textContent = text;
      return item;
    };
    const focus = (item, block = 'nearest', inline = 'nearest') => {
      item.focus({preventScroll: true});
      item.scrollIntoView({block, inline, behavior: reduced.matches ? 'instant' : 'smooth'});
    };
    const highlight = id => {
      if (id === current) return;
      for (const collection of [rows, cards]) {
        collection.get(current)?.classList.remove('project-linked');
        collection.get(id)?.classList.add('project-linked');
      }
      current = id;
    };
    const clearTooltip = () => { tooltip.hidden = true; };
    function setExpanded(expanded) {
      panel.hidden = !expanded;
      toggle.setAttribute('aria-expanded', String(expanded));
      toggle.textContent = expanded ? 'Collapse timeline' : 'Expand timeline';
      clearTooltip();
    }
    toggle.addEventListener('click', () => setExpanded(panel.hidden));

    function showTooltip(project, target) {
      const dates = records.get(project.id);
      tooltip.replaceChildren(
        element('strong', '', project.title),
        element('span', '', [roles[project.role], ...project.organizations.map(key => organizations[key]?.name).filter(Boolean)].join(' · ')),
        element('span', '', `${formatting().dateRange(project.start, project.end)} · ${phaseLabels[dates.phase]} · ${dates.percent}% elapsed`)
      );
      tooltip.hidden = false;
      const box = target.getBoundingClientRect();
      const tip = tooltip.getBoundingClientRect();
      tooltip.style.left = `${between(box.left, 8, innerWidth - tip.width - 8)}px`;
      tooltip.style.top = `${box.bottom + tip.height + 10 <= innerHeight ? box.bottom + 6 : Math.max(8, box.top - tip.height - 6)}px`;
    }

    const matchesPhase = phase => phaseFilter.value === 'active'
      ? phase !== 'completed'
      : !phaseFilter.value || phase === phaseFilter.value;

    function draw() {
      const years = Number(scale.value);
      const [year, month] = parts(anchor);
      first = years === 1 ? dayNumber(year, month - 3) : years ? dayNumber(year - Math.floor(years / 2), 1) : Infinity;
      last = years === 1 ? dayNumber(year, month + 9) : years ? dayNumber(year - Math.floor(years / 2) + years, 1) : -Infinity;
      if (!years) {
        const values = [...records.values()];
        first = dayNumber(parts(Math.min(today, ...values.map(r => r.start)))[0], 1);
        last = dayNumber(parts(Math.max(today, ...values.map(r => r.end - 1)))[0] + 1, 1);
      }
      previous.disabled = next.disabled = !years;
      const position = day => (100 * (day - first) / (last - first));
      grid.style.setProperty('--timeline-min', `${years ? 660 : Math.max(660, Math.ceil((last - first) / 365.25) * 134)}px`);
      const ticks = [];
      for (let [y, m] = parts(first), tick = first; tick < last; tick = dayNumber(y, m)) {
        const name = years === 1 ? new Intl.DateTimeFormat('en', {month: 'short', timeZone: 'UTC'}).format(tick * DAY) + ' ’' + String(parts(tick)[0]).slice(2) : String(parts(tick)[0]);
        ticks.push([position(tick), name]);
        m += years === 1 ? 1 : 12;
      }
      const todayPosition = today >= first && today < last ? position(today) : null;
      function track(axis = false) {
        const area = element('div', 'timeline-track');
        for (const [offset, name] of ticks) {
          const tick = element('span', 'timeline-tick', axis ? name : '');
          tick.style.left = offset + '%';
          area.append(tick);
        }
        if (todayPosition !== null) {
          const marker = element('span', 'timeline-today', axis ? 'Today' : '');
          marker.style.left = todayPosition + '%';
          area.append(marker);
        }
        return area;
      }
      const heading = element('div', 'timeline-row timeline-axis');
      heading.setAttribute('aria-hidden', 'true');
      heading.append(element('span', 'timeline-key', 'Project'), track(true));
      const fragment = document.createDocumentFragment();
      fragment.append(heading);
      rows.clear();
      clearTooltip();
      const visible = projects.filter(project => {
        const dates = records.get(project.id);
        return dates.start < last && dates.end > first
          && matchesPhase(dates.phase)
          && (!roleFilter.value || project.role === roleFilter.value)
          && (!supportFilter.value || project.support_type === supportFilter.value);
      }).sort((a, b) => records.get(b.id).start - records.get(a.id).start || a.id.localeCompare(b.id, 'en', {numeric: true}));
      for (const project of visible) {
        const dates = records.get(project.id);
        const row = element('div', `timeline-row timeline-${dates.phase} project-role-${project.role.toLowerCase()}`);
        const id = cards.get(project.id).id;
        row.dataset.project = project.id;
        row.classList.toggle('project-linked', current === project.id);
        const key = element('a', 'timeline-key timeline-project-id', project.id);
        const area = track();
        const bar = element('a', 'timeline-bar');
        const fill = element('span', 'timeline-fill');
        const left = Math.max(dates.start, first);
        const right = Math.min(dates.end, last);
        bar.style.left = position(left) + '%';
        bar.style.width = (position(right) - position(left)) + '%';
        fill.style.width = (100 * between((dates.start + dates.elapsed - left) / (right - left), 0, 1)) + '%';
        bar.append(fill);
        const continued = [];
        for (const [side, clipped, symbol] of [
          ['start', dates.start < first, '‹'], ['end', dates.end > last, '›']
        ]) {
          if (!clipped) continue;
          const marker = element('span', `timeline-continuation timeline-continuation-${side}`, symbol);
          marker.setAttribute('aria-hidden', 'true');
          bar.append(marker);
          continued.push(side === 'start' ? 'Starts before this period.' : 'Continues beyond this period.');
        }
        bar.dataset.phase = dates.phase;
        for (const link of [key, bar]) {
          link.href = '#' + id;
          link.setAttribute('aria-label', `${project.id} · ${project.title} · ${phaseLabels[dates.phase]} · ${formatting().dateRange(project.start, project.end)} · ${dates.percent}% elapsed. ${continued.join(' ')} View project card`);
          link.setAttribute('aria-describedby', tooltip.id);
          link.addEventListener('focus', () => { highlight(project.id); showTooltip(project, link); });
          link.addEventListener('blur', () => { clearTooltip(); highlight(null); });
          link.addEventListener('pointerenter', () => showTooltip(project, link));
          link.addEventListener('pointerleave', clearTooltip);
          link.addEventListener('click', event => {
            if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            clearTooltip();
            history.pushState(null, '', link.hash);
            const card = cards.get(project.id);
            focus(card, 'start');
            spotlight?.classList.remove('project-spotlight');
            spotlight = card;
            card.classList.add('project-spotlight');
            clearTimeout(highlightTimer);
            highlightTimer = setTimeout(() => card.classList.remove('project-spotlight'), 1800);
          });
        }
        row.addEventListener('pointerenter', () => highlight(project.id));
        row.addEventListener('pointerleave', () => { if (!row.contains(document.activeElement)) highlight(null); });
        area.append(bar);
        row.append(key, area);
        rows.set(project.id, row);
        fragment.append(row);
      }
      if (!visible.length) fragment.append(element('p', 'timeline-empty', 'No projects match this period and filters.'));
      grid.replaceChildren(fragment);
      scroller.classList.toggle('timeline-scroll-long', visible.length > 10);
      statusToggle.textContent = !phaseFilter.value ? 'Show active projects'
        : roleFilter.value || supportFilter.value ? 'Show all statuses' : 'Show all projects';
      summary.textContent = `${label(first).slice(0, 7)} – ${label(last - 1).slice(0, 7)} · ${visible.length} of ${projects.length} projects`;
    }

    for (const value of [...new Set(projects.map(project => project.support_type))].sort()) {
      supportFilter.add(new Option(value, value));
    }
    function goToToday() {
      anchor = today;
      draw();
      const line = grid.querySelector('.timeline-axis .timeline-today');
      if (line) scroller.scrollLeft = line.getBoundingClientRect().left - grid.getBoundingClientRect().left - scroller.clientWidth / 2;
    }
    scale.addEventListener('change', goToToday);
    filters.forEach(select => select.addEventListener('change', draw));
    statusToggle.addEventListener('click', () => {
      phaseFilter.value = phaseFilter.value ? '' : 'active';
      draw();
    });
    root.querySelectorAll('[data-step]').forEach(button => button.addEventListener('click', () => {
      const [y, m] = parts(anchor);
      anchor = dayNumber(y, m + 12 * Number(scale.value) * Number(button.dataset.step));
      scroller.scrollLeft = 0;
      draw();
    }));
    find('[data-today]').addEventListener('click', goToToday);
    root.addEventListener('keydown', event => { if (event.key === 'Escape') clearTooltip(); });
    window.addEventListener('scroll', clearTooltip, {capture: true, passive: true});
    window.addEventListener('resize', clearTooltip);

    const meters = new Map();
    for (const project of projects) {
      const card = cards.get(project.id);
      card.tabIndex = -1;
      const footer = element('div', 'project-duration project-role-' + project.role.toLowerCase());
      const header = element('div', 'project-duration-header');
      const amount = element('strong', 'project-elapsed');
      const view = element('button', 'project-view-timeline', 'View in timeline ↑');
      view.type = 'button';
      view.setAttribute('aria-label', `View ${project.id} in timeline`);
      const meter = element('div', 'project-meter');
      const fill = element('span', 'project-meter-fill');
      const ticks = element('span', 'project-meter-ticks');
      meter.setAttribute('role', 'progressbar');
      meter.setAttribute('aria-label', 'Project duration elapsed');
      meter.append(fill, ticks);
      header.append(element('span', '', 'Project Duration'), amount, view);
      const note = element('p', 'project-duration-note');
      footer.append(header, meter, note);
      card.append(footer);
      meters.set(project.id, {footer, meter, fill, ticks, amount, note});
      card.addEventListener('pointerenter', () => highlight(project.id));
      card.addEventListener('pointerleave', () => { if (!card.contains(document.activeElement)) highlight(null); });
      card.addEventListener('focusin', () => highlight(project.id));
      card.addEventListener('focusout', event => { if (!card.contains(event.relatedTarget)) highlight(null); });
      view.addEventListener('click', () => {
        const dates = records.get(project.id);
        if (dates.start >= last || dates.end <= first) anchor = dates.start;
        if (!matchesPhase(dates.phase)) phaseFilter.value = dates.phase;
        for (const [filter, value] of [[roleFilter, project.role], [supportFilter, project.support_type]]) {
          if (filter.value && filter.value !== value) filter.value = '';
        }
        if (panel.hidden) setExpanded(true);
        draw();
        const row = rows.get(project.id);
        if (row) {
          const bar = row.querySelector('.timeline-bar');
          focus(bar, 'center', 'center');
          highlight(project.id);
        }
      });
    }

    return (date, groups) => {
      today = date;
      anchor ??= today;
      for (const [key, value] of Object.entries({...groups, total: projects})) find(`[data-project-count="${key}"]`).textContent = value.length;
      for (const project of projects) {
        const dates = duration(project, today);
        records.set(project.id, dates);
        const {footer, meter, fill, ticks, amount, note} = meters.get(project.id);
        footer.dataset.phase = dates.phase;
        amount.textContent = `${dates.percent}% elapsed`;
        note.textContent = durationNote(project, dates, today);
        meter.setAttribute('aria-valuenow', dates.percent);
        meter.setAttribute('aria-valuetext', `${dates.elapsed} of ${dates.end - dates.start} calendar days elapsed`);
        fill.style.width = dates.percent + '%';
        const [year, month] = parts(dates.start);
        const [endYear, endMonth] = parts(dates.end - 1);
        const count = (endYear - year) * 12 + endMonth - month + 1;
        const markers = [];
        const interval = count > 36 ? 12 : count > 18 ? 3 : 1;
        for (let i = interval; i < count; i += interval) {
          const tick = element('i', '');
          tick.style.left = (100 * (dayNumber(year, month + i) - dates.start) / (dates.end - dates.start)) + '%';
          markers.push(tick);
        }
        ticks.replaceChildren(...markers);
      }
      const initial = root.hidden;
      root.hidden = false;
      if (initial) goToToday();
      else draw();
    };
  }

  return {DAY, koreaToday, duration, durationNote, renderDashboard};
})();
if (typeof module !== 'undefined') module.exports = projectTimeline;
