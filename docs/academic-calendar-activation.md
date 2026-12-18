# Academic Horizon calendar activation

The RC ships an offline projection. Run `python3 -B scripts/export_academic_calendar.py --format ics` or use `--format plan --managed <local-mock.json>`. The mock contains only verified owned events keyed by stable milestone ID. Keep it outside the website repository. The active RC has no PI-designated tracking editions or authorized milestones, so the expected plan is empty. Use test fixtures to verify changes and cancellations.

Before connecting a provider, PI must confirm the tracked editions, approved official milestones and a dedicated calendar with its owner, write scope, sharing and reminder defaults. Confirm which existing credential mechanism may be used and where the provider IDs are stored privately. Review a dry-run on the chosen target before authorizing writes. Do not pass manual or unverified events to the managed snapshot. A missing row does not request deletion. Only an explicit verified cancellation can request removing a managed event. The offline tool performs no provider writes.

Publication joins, tracking, Archive display and milestone Calendar eligibility are independent. Public files carry only public organizer facts. Reviewer comments, private timelines, Calendar IDs, invitees and mapping records remain outside public Pages inputs.

Calendar-approved milestones require `revised_at` with an explicit UTC offset. This registry-authored revision instant supplies the deterministic ICS DTSTAMP. The milestone's normalized UTC start supplies DTSTART. A verified optional end supplies DTEND at the same precision. Date-only ends are exclusive civil dates, with the next date as the default for a single-day entry.
