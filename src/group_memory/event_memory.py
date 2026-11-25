"""Question-conditioned event retrieval with auditable, non-authoritative version cues.

The selector never receives references, benchmark categories, or synthetic labels.
An update cue is evidence to inspect, not proof that a statement supersedes another.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
import re

from .soft_rerank import SoftReranker, normalize


PUBLIC_FIELDS = ("msg_node", "content", "author", "role", "_channel", "phase_name",
                 "timestamp", "reply_to", "topic")
STOP = set("a an the of for to in on at by with from and or is are was were be been do does did "
           "what which who how when why during phase process under as my i me need needs this that it "
           "have has should can would please current currently latest now approach plan policy "
           "yyyy mm dd exact specific according team project framework".split())
UPDATE_QUERY = re.compile(r"\b(?:current(?:ly)?|latest|revis\w*|updat\w*|now|changed?|"
                          r"new (?:rule|decision|scope|approach)|in effect|effective)\b", re.I)
REVISION = re.compile(r"\b(?:instead|no longer|supersed\w*|replac\w*|revis\w*|"
                      r"change(?:d)? to (?:the )?(?:original )?decision|"
                      r"change(?:d)? (?:our|the) (?:approach|scope|plan)|"
                      r"now (?:appl\w*|includes?|requires?)|"
                      r"(?:expand|widen|pause|withdraw|cancel|reverse)\w*)\b", re.I)
COMMITMENT = re.compile(r"\b(?:agreed|confirmed|approved|decided|final decision|"
                        r"change to (?:the )?(?:original )?decision|"
                        r"going forward|effective|now applies|no longer)\b", re.I)
PROPOSAL = re.compile(r"\b(?:maybe|perhaps|suggest\w*|propos\w*|i['’]d|"
                      r"i (?:think|would)|leaning toward|could we|should we)\b", re.I)
QUESTION = re.compile(r"\b(?:can|could|should|would) (?:we|you|someone)|\?", re.I)
REVISION_SUFFIX = re.compile(r"\s*[-–—:]\s*(?:revision|revised|update|version\s*\d+|v\d+)\b.*$", re.I)


def phase_family(value: str) -> str:
    return normalize(REVISION_SUFFIX.sub("", value or ""))


def tokens(value: str) -> set[str]:
    value = re.sub(r"https?://\S+", " ", value or "")
    result = set()
    for word in normalize(value).split():
        if word in STOP or len(word) < 3 or word.isdecimal():
            continue
        if len(word) > 5 and word.endswith("ing"):
            word = word[:-3]
        elif len(word) > 4 and word.endswith("ed"):
            word = word[:-2]
        elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        result.add(word)
    return result


def version_cues(text: str) -> dict:
    """Keep uncertainty visible instead of declaring proposals to be decisions."""
    return {"revision": bool(REVISION.search(text)),
            "commitment": bool(COMMITMENT.search(text)),
            "proposal": bool(PROPOSAL.search(text)),
            "question": bool(QUESTION.search(text))}


def timestamp_value(value: str) -> float:
    try:
        # Calendar prefixes suffice for a bounded tie-break; no timezone inference.
        stamp = datetime.fromisoformat((value or "")[:19])
        return float(stamp.toordinal() * 86400 + stamp.hour * 3600 + stamp.minute * 60 + stamp.second)
    except ValueError:
        return 0.0


@dataclass
class EventQuery:
    text: str
    core_terms: set[str]
    phase_families: set[str]
    groups: set[str]
    authors: set[str]
    update_intent: bool
    topics: set[str]
    anchor_events: set[tuple[str, str]]


class EventMemory:
    def __init__(self, messages: list[dict], config: dict):
        if not 0 < config["protected_prefix"] <= config["context_budget"] <= config["candidate_budget"]:
            raise ValueError("Require protected prefix <= context budget <= candidate budget")
        if not 0 <= config["expansion_slots"] <= config["candidate_budget"] - config["context_budget"]:
            raise ValueError("Expansion must preserve the complete original Top 10")
        self.messages = [{k: m.get(k) for k in PUBLIC_FIELDS} for m in messages]
        self.config = config
        self.scope = SoftReranker(self.messages)
        self.ids = {}
        self.by_phase = defaultdict(list)
        self.by_channel = defaultdict(list)
        self.by_topic = defaultdict(list)
        self.children = defaultdict(list)
        self.body_tokens = []
        self.cues = []
        for index, message in enumerate(self.messages):
            identifier = message["msg_node"]
            if not identifier or identifier in self.ids:
                raise ValueError("Messages require unique, nonempty IDs within a domain")
            self.ids[identifier] = index
            self.by_phase[phase_family(message.get("phase_name"))].append(index)
            self.by_channel[message.get("_channel")].append(index)
            self.by_topic[normalize(message.get("topic") or "")].append(index)
            if message.get("reply_to"):
                self.children[message["reply_to"]].append(index)
            self.body_tokens.append(tokens(message.get("content")))
            self.cues.append(version_cues(message.get("content") or ""))

    def query(self, question: str, asker: str | None, anchors=()) -> EventQuery:
        target = self.scope.targets(question, asker)
        # Match base phase names to both the original phase and its revision.
        normalized = " " + normalize(question) + " "
        families = {name for name in self.by_phase if name and f" {name} " in normalized}
        families = {name for name in families if not any(name != longer and name in longer
                                                        for longer in families)}
        topics = {name for name in self.by_topic if name and f" {name} " in normalized}
        events = Counter((self.messages[i].get("_channel"), phase_family(self.messages[i].get("phase_name"))) for i in anchors)
        anchored = {event for event, count in events.most_common(2) if count >= 2}
        core = normalized
        for name in sorted(families | topics | {normalize(g) for g in target.groups}, key=len, reverse=True):
            core = core.replace(" " + name + " ", " ")
        return EventQuery(question, tokens(core) or tokens(question), families,
                          set(target.groups), set(target.authors), bool(UPDATE_QUERY.search(question)), topics, anchored)

    def expansion_scope(self, query: EventQuery, base: list[int]) -> list[int]:
        if query.phase_families:
            pool = {i for family in query.phase_families for i in self.by_phase.get(family, [])}
        elif query.topics:
            pool = {i for topic in query.topics for i in self.by_topic.get(topic, [])}
        elif query.anchor_events:
            pool = {i for channel, family in query.anchor_events for i in self.by_phase.get(family, [])
                    if self.messages[i].get("_channel") == channel}
        else:
            # Infer scope from several retrieved anchors, never from reference labels.
            channels = Counter(self.messages[i]["_channel"] for i in base[:self.config["protected_prefix"]])
            pool = {i for channel, _ in channels.most_common(self.config["scope_channels"])
                    for i in self.by_channel.get(channel, [])}
        if query.groups:
            pool = {i for i in pool if self.messages[i]["_channel"] in query.groups}
        return sorted(pool)

    def features(self, index: int, query: EventQuery) -> dict:
        message = self.messages[index]
        overlap = query.core_terms & self.body_tokens[index]
        coverage = len(overlap) / max(1, len(query.core_terms))
        family_match = phase_family(message.get("phase_name")) in query.phase_families
        group_match = message.get("_channel") in query.groups
        topic_match = normalize(message.get("topic") or "") in query.topics
        anchor_match = (message.get("_channel"), phase_family(message.get("phase_name"))) in query.anchor_events
        cues = self.cues[index]
        # Generic progress updates get no status bonus without a question anchor.
        anchored = bool(query.phase_families or query.topics or query.anchor_events)
        eligible = coverage >= self.config["min_object_coverage"] and bool(overlap) and anchored
        if query.phase_families and not family_match:
            eligible = False
        elif query.topics and not topic_match:
            eligible = False
        elif not query.phase_families and not query.topics and query.anchor_events and not anchor_match:
            eligible = False
        if query.groups and not group_match:
            eligible = False
        return {"object_coverage": coverage, "matching_terms": sorted(overlap),
                "phase_family_match": family_match, "group_match": group_match,
                "topic_match": topic_match, "anchor_event_match": anchor_match,
                "speaker_match": message.get("author") in query.authors,
                "status_eligible": eligible, **cues}

    def candidates(self, query: EventQuery, dense: list[int], bm25_hits: list[tuple[int, float]],
                   bm25_scores) -> tuple[list[int], dict[int, float], dict]:
        budget = self.config["candidate_budget"]
        if len(dense) != budget or len(set(dense)) != budget:
            raise ValueError(f"Expected {budget} distinct archived E5 candidates")
        bm25_rank = {i: rank for rank, (i, _) in enumerate(bm25_hits, 1)}
        scope = self.expansion_scope(query, dense)
        # BM25 uses only the original question, not hand-written answer terms.
        scoped = sorted(scope, key=lambda i: (-float(bm25_scores[i]), i))
        scoped = [i for i in scoped if bm25_scores[i] > 0][:self.config["scoped_candidates"]]
        update_candidates = [i for i in scope if (self.cues[i]["revision"] or self.cues[i]["commitment"])
                             and self.features(i, query)["status_eligible"]]
        update_candidates.sort(key=lambda i: (-float(bm25_scores[i]), i))
        update_candidates = update_candidates[:self.config["scoped_candidates"]]
        linked = []
        for i in dense[:self.config["link_anchors"]]:
            message = self.messages[i]
            parent = self.ids.get(message.get("reply_to"))
            neighbors = ([parent] if parent is not None else []) + self.children.get(message["msg_node"], [])
            for j in neighbors:
                f = self.features(j, query)
                if f["status_eligible"]:
                    linked.append(j)
        # Preserve ten original messages; expansion cannot silently change the baseline.
        # Interleave sources so generic high-BM25 progress posts cannot fill all slots.
        sources = [scoped, update_candidates, linked, [i for i, _ in bm25_hits]]
        additions = list(dict.fromkeys(i for rank in range(max(map(len, sources), default=0))
                                       for source in sources if rank < len(source) for i in [source[rank]]))
        new = [i for i in additions if i not in dense]
        new = new[:self.config["expansion_slots"]] if query.update_intent else []
        pool = dense[:budget - len(new)] + new
        dense_rank = {i: rank for rank, i in enumerate(dense, 1)}
        scoped_rank = {i: rank for rank, i in enumerate(scoped, 1)}
        constant = self.config["rrf_constant"]
        content = {i: sum(1 / (constant + ranks[i]) for ranks in (dense_rank, bm25_rank, scoped_rank)
                          if i in ranks) for i in pool}
        maximum = max(content.values(), default=1)
        content = {i: score / maximum for i, score in content.items()}
        trace = {"gate": "update_query" if query.update_intent else "unchanged_non_update_query",
                 "core_terms": sorted(query.core_terms), "phase_families": sorted(query.phase_families),
                 "topics": sorted(query.topics), "anchor_events": sorted(query.anchor_events),
                 "scope_size": len(scope), "update_candidates": [self.messages[i]["msg_node"] for i in update_candidates],
                 "expanded_ids": [self.messages[i]["msg_node"] for i in new],
                 "dropped_e5_tail_ids": [self.messages[i]["msg_node"] for i in dense if i not in pool],
                 "pool": [{"msg_node": self.messages[i]["msg_node"], "e5_rank": dense_rank.get(i),
                           "bm25_rank": bm25_rank.get(i), "scoped_rank": scoped_rank.get(i),
                           "content_score": content[i], "features": self.features(i, query)} for i in pool]}
        return pool, content, trace

    def select(self, query: EventQuery, dense: list[int], pool: list[int], content: dict[int, float],
               *, use_versions: bool) -> tuple[list[int], list[dict]]:
        k = self.config["context_budget"]
        protect = self.config["protected_prefix"]
        if not query.update_intent:
            return dense[:k], []
        chosen = dense[:protect]
        feature_map = {i: self.features(i, query) for i in pool}
        dates = [timestamp_value(self.messages[i].get("timestamp")) for i in pool]
        earliest, latest = min(dates), max(dates)
        scores = {}
        for i in pool:
            f = feature_map[i]
            bonus = 0.0
            if use_versions and f["status_eligible"]:
                weight = self.config["weights"]
                event_match = f["phase_family_match"] or f["topic_match"] or f["anchor_event_match"]
                bonus = weight["object"] * f["object_coverage"] + weight["phase"] * event_match
                bonus += weight["revision"] * f["revision"] + weight["commitment"] * f["commitment"]
                bonus -= weight["proposal"] * (f["proposal"] and not f["commitment"])
                bonus -= weight["question"] * (f["question"] and not f["commitment"])
                if f["revision"] or f["commitment"]:
                    bonus += weight["recency"] * (timestamp_value(self.messages[i].get("timestamp")) - earliest) / max(1, latest - earliest)
            scores[i] = content[i] + bonus
        decisions = []
        while len(chosen) < k:
            options = []
            for i in pool:
                if i in chosen:
                    continue
                similarity = max((len(self.body_tokens[i] & self.body_tokens[j]) /
                                  max(1, len(self.body_tokens[i] | self.body_tokens[j])) for j in chosen), default=0)
                penalty = self.config["diversity_penalty"] * similarity
                options.append((scores[i] - penalty, -i, i, penalty))
            if not options:
                raise ValueError("Candidate pool cannot fill the context budget")
            final, _, i, penalty = max(options)
            chosen.append(i)
            parent = self.messages[i].get("reply_to")
            decisions.append({"rank": len(chosen), "msg_node": self.messages[i]["msg_node"],
                              "content_score": content[i], "version_bonus": scores[i] - content[i],
                              "diversity_penalty": penalty, "final_score": final,
                              "reply_parent": parent,
                              "parent_retained": bool(parent and parent in {self.messages[j]["msg_node"] for j in chosen}),
                              "features": feature_map[i]})
        if len(set(chosen)) != k or chosen[:protect] != dense[:protect]:
            raise AssertionError("Context budget or protected prefix changed")
        return chosen, decisions
