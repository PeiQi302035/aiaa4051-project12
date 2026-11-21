"""Verify calendar values only when the required answer is a single date."""
from collections import Counter
from datetime import date
import random
import re

MONTHS = (
    "january february march april may june july august september october november december"
).split()
MONTH_NUMBER = {spelling: index for index, name in enumerate(MONTHS, 1)
                for spelling in (name, name[:3])}
MONTH_NUMBER["sept"] = 9
MONTH = "(?:" + "|".join(sorted(MONTH_NUMBER, key=len, reverse=True)) + r")\.?"
DAY = r"(?P<day>\d{1,2})(?:st|nd|rd|th)?"
YEAR = r"(?P<year>\d{4})"
ENGLISH = (
    re.compile(rf"(?P<month>{MONTH})\s+{DAY},?\s+{YEAR}", re.I),
    re.compile(rf"{DAY}\s+(?P<month>{MONTH}),?\s+{YEAR}", re.I),
)
YEAR_FIRST = re.compile(r"(\d{4})([-/.])(\d{1,2})\2(\d{1,2})")
YEAR_LAST = re.compile(r"(\d{1,2})([-/.])(\d{1,2})\2(\d{4})")
DATE_TOKEN = re.compile(
    rf"\b(?:\d{{4}}[-/.]\d{{1,2}}[-/.]\d{{1,2}}|"
    rf"\d{{1,2}}[-/.]\d{{1,2}}[-/.]\d{{4}}|"
    rf"{MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}|"
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH},?\s+\d{{4}})\b",
    re.I,
)
INCOMPLETE_DATE = re.compile(
    rf"(?:{MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?|"
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH}|\d{{1,2}}[-/.]\d{{1,2}}(?:[-/.]\d{{2}})?)",
    re.I,
)
DATE_REQUEST = re.compile(
    r"\bwhen\b|\bon (?:what|which) (?:calendar )?(?:date|day)\b|"
    r"\bby (?:what|which) (?:calendar )?(?:date|day)\b|"
    r"\b(?:what|which) (?:calendar )?date\b|\b(?:date|deadline)\b",
    re.I,
)
COMPOUND_REQUEST = re.compile(
    r"(?:\band\s+(?:on\s+|by\s+)?(?:who|what|when|where|why|which|how|whether)\b|"
    r"\b(?:date|deadline)\s+and\s+(?:the\s+)?"
    r"(?:time|date|deadline|action|condition|reason|owner|approver|requirement|status|role|team)\b|"
    r"\b(?:dates|deadlines|time and date|date and time|time of day|datetime|"
    r"what time|hh:mm|under what conditions?|subject to what|explain why)\b)",
    re.I,
)
BOOTSTRAP_SEED = 299211
BOOTSTRAP_DRAWS = 50_000


def calendar_date(year, month, day):
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def parse_single_date(answer):
    """Return a normalized value and reason. Never extract a date from prose."""
    text = answer.strip()
    # One purely presentational wrapper is safe. A sentence or qualifier is not.
    for left, right in (("<", ">"), ("**", "**"), ("`", "`")):
        if len(text) > len(left) + len(right) and text.startswith(left) and text.endswith(right):
            text = text[len(left):-len(right)].strip()
            break
    text = text.removesuffix(".").strip()
    if not text:
        return None, "empty_answer"
    match = YEAR_FIRST.fullmatch(text)
    if match:
        year, _, month, day = match.groups()
        value = calendar_date(int(year), int(month), int(day))
        return value, "explicit_date" if value else "invalid_calendar_date"
    match = YEAR_LAST.fullmatch(text)
    if match:
        first, _, second, year = match.groups()
        first, second, year = map(int, (first, second, year))
        candidates = {calendar_date(year, first, second), calendar_date(year, second, first)} - {None}
        if len(candidates) == 1:
            return candidates.pop(), "explicit_date"
        return None, "ambiguous_numeric_order" if candidates else "invalid_calendar_date"
    for pattern in ENGLISH:
        match = pattern.fullmatch(text)
        if match:
            value = calendar_date(int(match["year"]), MONTH_NUMBER[match["month"].rstrip(".").lower()],
                                  int(match["day"]))
            return value, "explicit_date" if value else "invalid_calendar_date"
    if len(DATE_TOKEN.findall(text)) > 1:
        return None, "multiple_date_expressions"
    if INCOMPLETE_DATE.fullmatch(text):
        return None, "missing_four_digit_year"
    if re.fullmatch(r"(?:by\s+)?(?:today|tomorrow|(?:next\s+)?(?:monday|tuesday|wednesday|"
                    r"thursday|friday|saturday|sunday))(?:\s+EOD)?", text, re.I):
        return None, "relative_date_without_anchor"
    return None, "free_text_time_or_qualified_answer"


def reference_eligibility(question, reference, dispute=None):
    value, reason = parse_single_date(reference)
    if dispute:
        return value, "known_reference_or_scope_dispute"
    if value is None:
        return None, f"reference_{reason}"
    if question.count("?") > 1 or COMPOUND_REQUEST.search(question):
        return value, "compound_or_time_specific_question"
    if not DATE_REQUEST.search(question):
        return value, "date_requirement_not_explicit"
    return value, "eligible"


def paired_counts(pairs):
    pairs = list(pairs)
    n = len(pairs)
    counts = Counter(pairs)
    raw = counts[True, True] + counts[True, False]
    annotated = counts[True, True] + counts[False, True]
    return {
        "n": n, "raw": raw, "annotation": annotated,
        "both_correct": counts[True, True], "both_wrong": counts[False, False],
        "annotation_only": counts[False, True], "raw_only": counts[True, False],
        "delta_pp": (annotated - raw) * 100 / n if n else None,
    }


def paired_interval(pairs):
    """Percentile bootstrap, resampling question-level score differences."""
    changes = [int(annotated) - int(raw) for raw, annotated in pairs]
    if not changes:
        return None
    rng = random.Random(BOOTSTRAP_SEED)
    n = len(changes)
    totals = sorted(sum(rng.choices(changes, k=n)) for _ in range(BOOTSTRAP_DRAWS))

    def quantile(p):
        position = (len(totals) - 1) * p
        left = int(position)
        return (totals[left] + (position - left) * (totals[left + 1] - totals[left])) * 100 / n

    return [quantile(.025), quantile(.975)]
