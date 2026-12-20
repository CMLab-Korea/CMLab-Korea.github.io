"""Public-facing presentation of civil ISO values, without inferring precision."""
import re

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
ISO_CIVIL = re.compile(r"(\d{4})(?:-(\d\d)(?:-(\d\d)(?:T(\d\d:\d\d).*)?)?)?")


def date_label(value, *, language="en", month_only=False, zone=""):
    match = ISO_CIVIL.fullmatch(value)
    if not match:
        return value
    year, month, day, time = match.groups()
    precise = day and not month_only
    if language == "ko":
        label = (f"{year}. {int(month)}. {int(day)}." if precise else
                 f"{year}년 {int(month)}월" if month else f"{year}년")
    else:
        label = " ".join(filter(None, (str(int(day)) if precise else "",
                                      MONTHS[int(month) - 1] if month else "", year)))
    return f"{label} · {time}{' ' + zone if zone else ''}" if precise and time else label


def date_range(start, end, *, language="en", zone=""):
    if start == end:
        return date_label(start, language=language, zone=zone)
    timed = r"([\d-]{10})T(\d\d:\d\d)(?::\d\d)?(Z|[+-]\d\d:\d\d)?"
    first, last = re.fullmatch(timed, start), re.fullmatch(timed, end or "")
    if first and last and first[1] == last[1] and first[3] == last[3]:
        return (f"{date_label(first[1], language=language)} · {first[2]}–{last[2]}"
                f"{' ' + zone if zone else ''}")
    if language == "en" and re.fullmatch(r"\d{4}-\d\d-\d\d", start) and (
            re.fullmatch(r"\d{4}-\d\d-\d\d", end or "") and start[:7] == end[:7]):
        return f"{int(start[8:])}–{date_label(end)}"
    until = date_label(end, language=language, zone=zone) if end else ("현재" if language == "ko" else "Present")
    return f"{date_label(start, language=language, zone=zone)} – {until}"
