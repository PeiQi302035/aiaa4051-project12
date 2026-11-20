"""Choose at most one evidence-oriented replacement from the existing E5 pool."""
from collections import Counter
from dataclasses import asdict, dataclass
from math import log
import re

from .phase_action_dates import ACTIONS, CLAUSE_BOUNDARY, DEADLINE, deadline_day
from .soft_rerank import STOP, SoftReranker, canonical_actors, normalize


ACTION = {
    **ACTIONS,
    "map": re.compile(r"\bmap(?:s|ping|ped)?\b", re.I),
    "decide": re.compile(r"\bdecid\w*|\bdecision(?:s)?\b", re.I),
    "recommend": re.compile(r"\b(?:recommend\w*|suggest\w*|propos\w*|i['’]d)\b", re.I),
    "handle": re.compile(r"\b(?:handl\w*|address\w*|resolv\w*)\b", re.I),
    "check": re.compile(r"\b(?:check\w*|test\w*|review\w*|verif\w*)\b", re.I),
}
ACTION["post"] = re.compile(
    ACTIONS["post"].pattern + r"|\b(?:report(?:s|ed|ing)?|drop(?:s|ped|ping)?|send|sent)\b", re.I)
ACTION["confirm"] = re.compile(
    ACTIONS["confirm"].pattern + r"|\bconfirmation(?:s)?\b", re.I)
QUERY_STOP = (STOP - {"owner", "ownership", "responsible"}) | set(
    "yyyy mm dd exact specific ago date dated time deadline when spec specification"
    " ask asked asking requested expected proposed mentioned according suggested context figure"
    " current approach plan planned need expected will must requirement requirements".split())
TIME_QUERY = re.compile(
    r"^\s*(?:when\b|(?:on |by )?what (?:is the |was the )?(?:exact )?(?:date|deadline|day)\b)"
    r"|\b(?:what is|give) the deadline\b", re.I)
POSTED_DATE = re.compile(r"\b(?:posted|asked|requested|sent|announced)\b", re.I)
DIRECT_DEADLINE = re.compile(
    r"\b(?:by|before|until|on|due|deadline(?: is)?|no later than)\s+"
    r"(?:(?:eod|cob|end of (?:the )?day)\s+)?(" + DEADLINE.pattern + r")"
    r"|\b(today|tomorrow)\b", re.I)
DUE_WORD = re.compile(r"\b(?:deadline|due|by|before|expected)\b", re.I)


def words(text):
    text = re.sub(r"https?://\S+", " ", text)
    return normalize(canonical_actors(text)).split()


def stem(word):
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def focus_words(text):
    return {stem(w) for w in words(text) if len(w) >= 3 and w not in QUERY_STOP
            and not w.endswith("entity") and not w.isdecimal()}


@dataclass(frozen=True)
class Message:
    msg_node: str
    content: str
    channel: str
    phase: str
    author: str
    role: str
    timestamp: str


@dataclass
class Match:
    score: float
    coverage: float
    overlap: list[str]
    clause: str
    action_match: bool
    actor_matches: list[str]
    speaker_match: bool
    bound_date: str | None
    eligible: bool


def scope_allows(message, targets):
    return ((not targets.groups or message.channel in targets.groups)
            and (not targets.phases or message.phase in targets.phases))


def date_kind(question):
    if not TIME_QUERY.search(question):
        return None
    if POSTED_DATE.search(question) and not DUE_WORD.search(question):
        return "message_date"
    if DUE_WORD.search(question):
        return "deadline"
    return "event_date"


def score_message(message, target, wanted_actions, object_weights, phrases, kind, config):
    if not scope_allows(message, target):
        return Match(0, 0, [], "", False, [], False, None, False)
    best = Match(0, 0, [], "", False, [], False, None, False)
    speaker = message.role in target.roles or message.author.casefold() in {
        author.casefold() for author in target.authors}
    for raw in CLAUSE_BOUNDARY.split(message.content.replace("\\n", "\n")):
        clause = " ".join(re.sub(r"https?://\S+", " ", raw).split())
        overlap = focus_words(clause) & object_weights.keys()
        if not overlap:
            continue
        coverage = sum(object_weights[word] for word in overlap)
        action = any(ACTION[key].search(clause) for key in wanted_actions)
        actors = set(target.actors) & set(words(clause))
        phrase_matches = bool(phrases & set(zip(words(clause), words(clause)[1:])))
        bound = None
        if kind == "message_date":
            bound = message.timestamp[:10] if message.timestamp and action else None
        elif kind:
            found = (DIRECT_DEADLINE if kind == "deadline" else DEADLINE).search(clause)
            if found:
                expression = next((value for value in found.groups() if value), found.group())
                bound = deadline_day(expression, message.timestamp)
        direct_signal = action or phrase_matches or bool(actors) or speaker
        enough_terms = len(overlap) >= min(config["min_matching_terms"], len(object_weights))
        relevant_author = not (target.roles or target.authors) or speaker
        eligible = (relevant_author and direct_signal and enough_terms
                    and coverage >= config["min_coverage"] and (not kind or bool(bound)))
        score = (coverage + config["action_bonus"] * action + config["phrase_bonus"] * phrase_matches
                 + config["actor_bonus"] * len(actors) / max(1, len(target.actors))
                 + config["date_bonus"] * bool(bound) + config["speaker_bonus"] * speaker)
        candidate = Match(score, coverage, sorted(overlap), clause, action,
                          sorted(actors), speaker, bound, eligible)
        if (candidate.eligible, candidate.score) > (best.eligible, best.score):
            best = candidate
    return best


def choose(question, asker, ranked, scope, config):
    """Return A/C and public traces; inputs do not contain question labels or gold."""
    k, protect = config["context_budget"], config["protected_prefix"]
    assert len(ranked) == config["candidate_budget"]
    targets = scope.targets(question, asker)
    core = " " + normalize(question) + " "
    for name in sorted((*targets.groups, *targets.phases, *targets.roles), key=len, reverse=True):
        core = core.replace(" " + normalize(name) + " ", " ")
    keys = focus_words(core)
    # Dates and verbs are scored separately from lexical anchors.
    wanted_actions = [key for key, pattern in ACTION.items() if pattern.search(core)]
    keys = {key for key in keys if not any(pattern.fullmatch(key) for pattern in ACTION.values())} or keys
    phrase_words = words(core)
    phrases = {pair for pair in zip(phrase_words, phrase_words[1:])
               if all(stem(word) in keys for word in pair)}
    bodies = [focus_words(message.content) for message in ranked]
    document_frequency = Counter(word for body in bodies for word in body & keys)
    weights = {key: 1 + log((len(ranked) + 1) / (document_frequency[key] + 1)) for key in sorted(keys)}
    weights = {key: weight / sum(weights.values()) for key, weight in weights.items()}
    kind = date_kind(question)
    matches = [score_message(m, targets, wanted_actions, weights, phrases, kind, config) for m in ranked]
    eligible = sorted((i for i in range(k, len(ranked))
                       if matches[i].eligible and matches[i].score >= config["min_candidate_score"]),
                      key=lambda i: (-matches[i].score, i))
    existing = max((m.score for m in matches[:k] if m.eligible), default=0)
    trace = {"question_terms": sorted(keys), "requested_actions": wanted_actions, "date_type": kind,
             "explicit_groups": targets.groups, "explicit_phases": targets.phases,
             "question_actors": targets.actors, "question_roles": targets.roles, "best_existing_score": existing,
             "top10_matches": [asdict(match) for match in matches[:k]],
             "evaluated_candidates": [{"rank": j + 1, "msg_node": ranked[j].msg_node, **asdict(matches[j])}
                                      for j in range(k, len(ranked))],
             "candidate_finalists": [{"rank": j + 1, "msg_node": ranked[j].msg_node, **asdict(matches[j])}
                                     for j in eligible[:5]]}
    a = list(range(k))
    if not eligible:
        return a, {**trace, "reason": "no_clear_candidate"}
    incoming = eligible[0]
    best = matches[incoming]
    if best.score < existing + config["min_candidate_gain"]:
        return a, {**trace, "reason": "existing_context_matches_as_well"}
    for j in eligible[1:]:
        if best.score - matches[j].score > config["ambiguous_score_window"]:
            break
        other = ranked[j]
        if (other.channel != ranked[incoming].channel or other.phase != ranked[incoming].phase
                or bool(kind and best.bound_date != matches[j].bound_date)):
            return a, {**trace, "reason": "competing_candidate_scopes_or_dates"}

    def redundancy(i):
        tokens = bodies[i]
        return max((len(tokens & other) / max(1, len(tokens | other))
                    for j, other in enumerate(bodies[:k]) if j != i), default=0)

    tail = []
    for i in range(protect, k):
        match = matches[i]
        score = match.score
        if match.eligible and score >= config["protect_direct_score"]:
            continue
        duplicate = redundancy(i)
        if match.coverage <= config["weak_tail_coverage"] or duplicate >= config["redundancy_threshold"]:
            tail.append((score - config["redundancy_bonus"] * duplicate, -i))
    if not tail:
        return a, {**trace, "reason": "no_weak_or_repeated_tail_slot"}
    _, negative_index = min(tail)
    outgoing = -negative_index
    a[outgoing] = incoming
    return a, {**trace, "reason": "higher_question_match_replaces_weak_or_repeated_tail",
               "slot": outgoing + 1, "incoming_rank": incoming + 1,
               "incoming": ranked[incoming].msg_node, "outgoing": ranked[outgoing].msg_node,
               "outgoing_coverage": matches[outgoing].coverage, "outgoing_score": matches[outgoing].score,
               "outgoing_redundancy": redundancy(outgoing)}
