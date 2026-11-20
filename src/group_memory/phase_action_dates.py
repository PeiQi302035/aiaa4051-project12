"""Prefer dated, relevant instructions in a phase explicitly named by the query."""
from datetime import date, timedelta
import re

from .soft_rerank import STOP, normalize

DATE_QUESTION = re.compile(r"\b(?:when|date|deadline)\b", re.I)
ACTIVITY = {
    "post": r"post(?:s|ed|ing)?|publish(?:es|ed|ing)?|submit(?:s|ted|ting)?|upload(?:s|ed|ing)?",
    "sign": r"sign(?:s|ed|ing)?(?![-‐‑–]\s*off\b)|stamp(?:s|ed|ing)?|approv(?:e|es|ed|ing)",
    "confirm": r"confirm(?:s|ed|ing|ation)?|validat(?:e|es|ed|ing|ion)",
    "lock": r"lock(?:s|ed|ing)?|freez(?:e|es|ing)|froze",
    "close": r"clos(?:e|es|ed|ing)|complet(?:e|es|ed|ing|ion)",
    "fill": r"fill(?:s|ed|ing)?|backfill(?:s|ed|ing)?",
    "finalize": r"finaliz(?:e|es|ed|ing)|finalis(?:e|es|ed|ing)",
}
ACTIONS = {name: re.compile(r"\b(?:" + parts + r")\b", re.I) for name, parts in ACTIVITY.items()}
QUESTION_FILLER = set(
    "what when date deadline calendar target absolute yyyy mm dd which will shall must "
    "instructed ask asked expected according outlined reviewed phase into the spec off one approval".split()
)
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
MONTHS = ("january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december")
MONTH = "(?:" + "|".join(MONTHS) + ")"
DEADLINE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|" + MONTH + r"\s+\d{1,2}|\d{1,2}\s+" + MONTH
    + r"|(?:next\s+)?(?:" + "|".join(WEEKDAYS)
    + r")|today|tomorrow|eod|cob|end of (?:the )?day)\b", re.I
)
RELATIVE_DAY = re.compile(r"\b(today|tomorrow)\b", re.I)
CLAUSE_BOUNDARY = re.compile(r";|\n+|(?<=[.!?])\s+")


def deadline_day(expression, timestamp):
    """Resolve dates for grouping evidence, with relative dates tied to the message."""
    if not timestamp:
        return None
    anchor = date.fromisoformat(timestamp[:10])
    normalized = expression.casefold()
    if normalized in {"today", "eod", "cob", "end of day", "end of the day"}:
        return anchor.isoformat()
    if normalized == "tomorrow":
        return (anchor + timedelta(days=1)).isoformat()
    weekday = normalized.removeprefix("next ")
    if weekday in WEEKDAYS:
        offset = (WEEKDAYS.index(weekday) - anchor.weekday()) % 7
        if offset == 0 and normalized.startswith("next "):
            offset = 7
        return (anchor + timedelta(days=offset)).isoformat()
    try:
        if "-" in normalized:
            return date.fromisoformat(normalized).isoformat()
        first, last = normalized.split()
        month, day = (last, first) if first.isdecimal() else (first, last)
        return date(anchor.year, MONTHS.index(month) + 1, int(day)).isoformat()
    except ValueError:
        return None


def date_evidence(question, targets, pool, messages):
    """Rank same-clause action, object and date matches using the existing E5 order."""
    if not targets.phases or not DATE_QUESTION.search(question):
        return [], "no_explicit_date_and_phase"
    core = " " + normalize(question) + " "
    for name in targets.phases + targets.groups:
        core = core.replace(" " + normalize(name) + " ", " ")
    query_actions = {name for name, pattern in ACTIONS.items() if pattern.search(core)}
    if re.search(r"\bapproval\b", core):
        query_actions.add("sign")
    objects = {word for word in core.split() if len(word) > 2 and word not in STOP
               and word not in QUESTION_FILLER and not any(p.fullmatch(word) for p in ACTIONS.values())}
    if not query_actions or not objects:
        return [], "no_action_object"
    matches = []
    for pool_rank, index in enumerate(pool, start=1):
        m = messages[index]
        if m.get("phase_name") not in targets.phases or (targets.groups and m["_channel"] not in targets.groups):
            continue
        body = re.sub(r"https?://\S+", "", m.get("content") or "")
        candidates = []
        for clause in CLAUSE_BOUNDARY.split(body):
            for action in sorted(query_actions):
                verb = ACTIONS[action].search(clause)
                if not verb:
                    continue
                tail = clause[verb.end():]
                time = DEADLINE.search(tail)
                if not time:
                    continue
                before_date = tail[:time.start()]
                if re.search(r",\s*(?:and|then)\b", before_date, re.I) or any(
                    p.search(before_date) for p in ACTIONS.values()
                ):
                    continue
                overlap = objects & set(normalize(before_date).split())
                if len(overlap) < min(2, len(objects)):
                    continue
                # In "by EOD tomorrow", tomorrow specifies the day.
                following = RELATIVE_DAY.match(tail[time.end():].lstrip())
                expression = following.group() if following and time.group().casefold() in {"eod", "cob", "end of day", "end of the day"} else time.group()
                resolved = deadline_day(expression, m.get("timestamp"))
                if resolved:
                    candidates.append({"index": index, "pool_rank": pool_rank,
                                       "phase": m["phase_name"], "channel": m["_channel"],
                                       "action": action, "matched_objects": sorted(overlap),
                                       "date_expression": expression, "resolved_date": resolved,
                                       "clause": clause.strip()})
        if candidates:
            matches.append(max(candidates, key=lambda row: len(row["matched_objects"])))
    matches.sort(key=lambda row: (-len(row["matched_objects"]), row["pool_rank"]))
    return matches, "evaluated"


def prioritize_dates(question, targets, pool, messages, base_top, reply_top, links, config):
    """Use up to two tail slots while preserving the earlier replacement budget."""
    matches, gate = date_evidence(question, targets, pool, messages)
    top = list(reply_top)
    swaps = []
    if not matches:
        return top, {"gate": gate, "matches": matches, "swaps": swaps}

    primary = matches[0]
    strongest = [r for r in matches if len(r["matched_objects"]) == len(primary["matched_objects"])]
    selected_dates = {r["index"] for r in strongest if r["index"] in top}
    acquired_dates = {r["resolved_date"] for r in strongest if r["index"] in top}
    desired = [primary] if primary["resolved_date"] not in acquired_dates else []
    # Preserve equally specific conflicting dates from the same action and phase
    # rather than assuming that the most recent post necessarily supersedes others.
    competing = next((r for r in strongest if r["phase"] == primary["phase"]
                      and r["channel"] == primary["channel"] and r["action"] == primary["action"]
                      and r["resolved_date"] != primary["resolved_date"]
                      and r["resolved_date"] not in acquired_dates), None)
    if competing:
        desired.append(competing)
    base_set = set(base_top)
    reply_additions = set(reply_top) - base_set
    for item in desired:
        candidate = item["index"]
        for position in range(len(top) - 1, config["anchor_count"] - 1, -1):
            removed = top[position]
            if removed in selected_dates:
                continue
            proposed = top.copy()
            proposed[position] = candidate
            proposed_set = set(proposed)
            if len(proposed_set - base_set) > config["max_replacements"]:
                continue
            if any(not proposed_set.intersection(links[parent])
                   for parent in reply_additions & proposed_set if parent != candidate):
                continue
            swaps.append({"rank": position + 1, "removed_index": removed, "added_index": candidate,
                          "resolved_date": item["resolved_date"]})
            top = proposed
            selected_dates.add(candidate)
            break
    return top, {"gate": gate, "matches": matches, "swaps": swaps}
