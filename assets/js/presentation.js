/* Display ISO civil dates without assigning an instant to partial dates. */
(() => {
  const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  function dateLabel(value, {language = 'en', monthOnly = false, zone = ''} = {}) {
    const parts = /^(\d{4})(?:-(\d\d)(?:-(\d\d)(?:T(\d\d:\d\d).*)?)?)?$/.exec(value);
    if (!parts) return value;
    const [, year, month, day, time] = parts;
    const precise = day && !monthOnly;
    const date = language === 'ko'
      ? precise ? `${year}. ${Number(month)}. ${Number(day)}.` : month ? `${year}년 ${Number(month)}월` : `${year}년`
      : [precise ? Number(day) : '', months[Number(month) - 1], year].filter(Boolean).join(' ');
    return precise && time ? [date, time + (zone ? ' ' + zone : '')].join(' · ') : date;
  }
  function dateRange(start, end, options = {}) {
    if (start === end) return dateLabel(start, options);
    const timed = /^([\d-]{10})T(\d\d:\d\d)(?::\d\d)?(Z|[+-]\d\d:\d\d)?$/;
    const firstTime = timed.exec(start), lastTime = timed.exec(end);
    if (firstTime && lastTime && firstTime[1] === lastTime[1] && firstTime[3] === lastTime[3]) {
      return dateLabel(firstTime[1], options) + ' · ' + firstTime[2] + '–' + lastTime[2] +
        (options.zone ? ' ' + options.zone : '');
    }
    if (options.language !== 'ko' && /^\d{4}-\d\d-\d\d$/.test(start) &&
        /^\d{4}-\d\d-\d\d$/.test(end) && start.slice(0, 7) === end.slice(0, 7)) {
      return Number(start.slice(8)) + '–' + dateLabel(end);
    }
    return dateLabel(start, options) + ' – ' +
      (end ? dateLabel(end, options) : options.language === 'ko' ? '현재' : 'Present');
  }
  const presentation = {dateLabel, dateRange};
  if (typeof module !== 'undefined') module.exports = presentation;
  else window.CMLabPresentation = presentation;
})();
