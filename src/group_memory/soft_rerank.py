"""Deterministic metadata-aware selection; no reference answers or synthesis labels.

Only public conversational fields are projected into the feature extractor. Speaker
matching and the owner mentioned in a statement are deliberately separate features.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


ALLOWED_FIELDS = ("content", "author", "role", "_channel", "phase_name", "timestamp", "reply_to", "msg_node")
VARIANTS = {
    "fusion": {"group": False, "phase": False, "person": False},
    "full": {"group": True, "phase": True, "person": True},
    "no_person": {"group": True, "phase": True, "person": False},
    "no_group": {"group": False, "phase": True, "person": True},
    "no_scope": {"group": False, "phase": False, "person": True},
}
DEFAULT_WEIGHTS = {"group": 0.10, "phase": 0.25, "speaker": 0.15, "relation": 0.15, "redundancy": 0.10}
ACTOR_ALIASES = {
    "financeopsentity": ["financial operations", "operational finance", "finance workflows", "finance ops", "financeops"],
    "dataengineeringentity": ["data engineering", "dataeng", "data eng"],
    "safetycomplianceentity": ["safetycompliance", "safety compliance"],
    "sreentity": ["site reliability engineering", "sre team", "sre"],
    "engineeringentity": ["engineering", "eng"],
    "opsentity": ["operations", "ops"],
    "qaentity": ["quality assurance", "qa"],
    "platformentity": ["platform"], "legalentity": ["legal"],
    "riskentity": ["risk"], "complianceentity": ["compliance"],
    "securityentity": ["security"], "supportentity": ["support"],
    "financeentity": ["finance"], "repointegrationsentity": ["repo-integrations", "repo integrations"],
}
STOP = set("a an the of for to in on at by with from and or is are was were be been do does did what which who how during phase process under as my i need needs am this that it have has should can would please confirm current responsibility responsibilities role owns own owner assigned responsible play approval path".split())
RELATION = re.compile(r"\b(?:own(?:s|ed)?|responsib\w*|approv(?:e|es|er|al)|sign[ -]?off|accountable|decid\w*|bless\w*)\b", re.I)
SELF = re.compile(r"\b(?:my|mine)\b|\b(?:am|do|did|should|must)\s+i\b|\bi\s+(?:need|asking|record|recommend|want)\b", re.I)
OWNER_QUESTION = re.compile(r"\bwho\b.{0,45}\b(?:own|responsib|decid)|\b(?:responsib\w*|role|ownership)\b", re.I)


def normalize(text: str) -> str:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def contains(text: str, phrase: str) -> bool:
    return bool(phrase and f" {phrase} " in f" {text} ")


def canonical_actors(text: str) -> str:
    text = text.casefold()
    pairs = sorted(((a, token) for token, aliases in ACTOR_ALIASES.items() for a in aliases), key=lambda x: -len(x[0]))
    for alias, token in pairs:
        text = re.sub(r"(?<![\w])" + re.escape(alias) + r"(?![\w])", token, text)
    return text


def object_tokens(text: str) -> set[str]:
    text = canonical_actors(text)
    text = re.sub(r"transaction history", "audit trail", text)
    text = re.sub(r"backup behavior|graceful degradation", "fallback behavior", text)
    text = re.sub(r"corner scenarios|boundary conditions", "edge cases", text)
    return {t for t in normalize(text).split() if t not in STOP and not t.endswith("entity") and len(t) > 2}


def content_tokens(text: str) -> set[str]:
    text = re.sub(r"https?://\S+", " ", text)
    return {t for t in normalize(text).split() if t not in STOP}


def build_candidates(bm25_hits, dense_hits, size=100, rank_constant=60):
    """50+50 initial quota, round-robin fill after duplicates, exact size cap."""
    lists = [[int(i) for i, _ in hits] for hits in [bm25_hits, dense_hits]]
    quota = size // 2
    selected = list(dict.fromkeys(lists[0][:quota] + lists[1][:size-quota]))
    cursors = [quota, size-quota]
    while len(selected) < size:
        changed = False
        for n, source in enumerate(lists):
            if cursors[n] < len(source):
                idx = source[cursors[n]]
                cursors[n] += 1
                changed = True
                if idx not in selected:
                    selected.append(idx)
                if len(selected) == size:
                    break
        if not changed:
            break
    ranks = [{idx: rank for rank, idx in enumerate(source, 1)} for source in lists]
    scores = {i: sum(1/(rank_constant+r[i]) for r in ranks if i in r) for i in selected}
    maximum = max(scores.values(), default=1)
    return [{"message_index": i, "bm25_rank": ranks[0].get(i), "dense_rank": ranks[1].get(i),
             "content_score": scores[i]/maximum} for i in selected]


@dataclass
class QueryTargets:
    groups: list[str]
    phases: list[str]
    authors: list[str]
    roles: list[str]
    owner_question: bool
    actors: list[str]
    objects: set[str]


class SoftReranker:
    def __init__(self, messages: list[dict], weights=None):
        self.messages = [{k: m.get(k) for k in ALLOWED_FIELDS} for m in messages]
        self.weights = dict(DEFAULT_WEIGHTS if weights is None else weights)
        self.groups = sorted({m.get("_channel") or "" for m in self.messages} - {""})
        self.phases = sorted({m.get("phase_name") or "" for m in self.messages} - {""})
        self.roles = sorted({m.get("role") or "" for m in self.messages} - {""})

    def targets(self, question: str, asking_user_id: str | None) -> QueryTargets:
        q = normalize(question)
        groups = [g for g in self.groups if contains(q, normalize(g))]
        # Explicit, globally defined project abbreviations; no inferred dominant group.
        aliases = {"RCP": "Regulatory Compliance Program", "FRA": "Financial Reporting Automation", "TMS": "Treasury Management System Implementation", "AML": "AML (Anti-Money Laundering) Project"}
        for alias, group in aliases.items():
            if group in self.groups and re.search(r"\b"+alias+r"\b", question):
                groups.append(group)
        phases = [p for p in self.phases if contains(q, normalize(p))]
        phases = [p for p in phases if not any(p != other and contains(normalize(other), normalize(p)) for other in phases)]
        authors = sorted(set(re.findall(r"\bUser_\d+\b", question, re.I)))
        if SELF.search(question) and asking_user_id:
            authors.append(asking_user_id)
        owner_question = bool(OWNER_QUESTION.search(question))
        directed_speech = bool(re.search(r"\b(?:record\w*|recommend\w*|ask\w*|request\w*|say|said|need|want)\b", question, re.I))
        if owner_question and not directed_speech:
            authors = []
        roles = []
        if not owner_question:
            roles = [role for role in self.roles if any(contains(q, normalize(alias)) for alias in [role, role.split("/")[0]])]
        core = question
        for scope in groups + phases + roles:
            core = re.sub(re.escape(scope), " ", core, flags=re.I)
        actors = [a for a in ACTOR_ALIASES if re.search(r"\b"+a+r"\b", canonical_actors(core))]
        return QueryTargets(sorted(set(groups)), phases, sorted(set(authors)), roles, owner_question, actors, object_tokens(core))

    def features(self, candidate: dict, targets: QueryTargets):
        m = self.messages[candidate["message_index"]]
        speaker = float(bool((m.get("author") or "").casefold() in {a.casefold() for a in targets.authors}
                             or m.get("role") in targets.roles))
        relation = 0.0
        if targets.owner_question:
            body = canonical_actors(m.get("content") or "").replace("\\n", "\n")
            clauses = re.split(r"[.!?;\n]+", body)
            for clause in clauses:
                if not RELATION.search(clause) or re.search(r"\bwho\s+(?:owns|is responsible)\b", clause):
                    continue
                named = any(re.search(r"\b"+a+r"\b", clause) for a in targets.actors)
                overlap = len(object_tokens(clause) & targets.objects)/max(len(targets.objects), 1)
                if (targets.actors and named) or (not targets.actors and overlap > 0):
                    relation = max(relation, 0.5+0.5*min(overlap, 1))
        return {"group": float(m.get("_channel") in targets.groups),
                "phase": float(m.get("phase_name") in targets.phases),
                "speaker": speaker, "relation": relation}

    def select(self, candidates, targets, variant="full", k=10, feature_rows=None):
        flags = VARIANTS[variant]
        features = feature_rows if feature_rows is not None else [self.features(c, targets) for c in candidates]
        weights = self.weights
        scores = [c["content_score"] + (weights["group"]*f["group"] if flags["group"] else 0)
                  + (weights["phase"]*f["phase"] if flags["phase"] else 0)
                  + (weights["speaker"]*f["speaker"] + weights["relation"]*f["relation"] if flags["person"] else 0)
                  for c, f in zip(candidates, features)]
        tokens = [content_tokens(self.messages[c["message_index"]].get("content") or "") for c in candidates]
        chosen, output = [], []
        for _ in range(min(k, len(candidates))):
            options = []
            for n, candidate in enumerate(candidates):
                if n in chosen:
                    continue
                similarity = max((len(tokens[n] & tokens[j])/max(len(tokens[n] | tokens[j]),1) for j in chosen), default=0)
                # Identical text-only diversity operator in the fusion control and all ablations.
                penalty = weights["redundancy"]*similarity
                options.append((scores[n]-penalty, -candidate["message_index"], n, penalty))
            score, _, n, penalty = max(options)
            chosen.append(n)
            output.append({**candidates[n], "features": features[n], "score_before_diversity": scores[n],
                           "redundancy_penalty": penalty, "final_score": score})
        return output
