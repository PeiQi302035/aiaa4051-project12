"""Select bounded E5 context additions from genuine reply edges."""
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime
import re

from .soft_rerank import SoftReranker, content_tokens

ATTRIBUTION = re.compile(
    r"\b(?:said|say|wrote|write|stated|shared|mention\w*|recommend\w*|"
    r"propos\w*|believ\w*|preferr?\w*|ask\w*|thought|think)\b", re.I
)
REPLY_CUE = re.compile(
    r"^\s*(?:yes|yep|yeah|agreed|aligned|right|exactly|sounds good|"
    r"locked|good call|makes sense|thanks|i(?:'m| am) (?:aligned|on board))\b"
    r"|\b(?:that|this|the same)\s+(?:plan|change|split|gate|decision|rule|"
    r"approach|control|boundary|sequence|timing|owner|deadline|scope|exception)\b"
    r"|\b(?:lock|keep|use|apply|confirm) (?:that|this) (?:in|as|for)\b",
    re.I,
)
ACTION_DETAIL = re.compile(
    r"\b(?:if|unless|until|only|must|requires?|should|owner|owns?|"
    r"responsib\w*|approv\w*|deadline|by|before|after|change to|instead of)\b"
    r"|\b\d{4}-\d{2}-\d{2}\b",
    re.I,
)
QUERY_FILLER = {"current", "approach", "process", "plan", "phase", "mentioned", "exact", "handling"}


def reply_dependency(question, child, parent):
    """Check for a reference to a parent with query-linked additional detail."""
    child_text = child.get("content") or ""
    parent_text = parent.get("content") or ""
    if child.get("phase_name") != parent.get("phase_name"):
        return "different_phase"
    if not REPLY_CUE.search(child_text):
        return "no_dependency_cue"
    question_terms = content_tokens(question) - QUERY_FILLER
    child_terms = content_tokens(child_text)
    parent_terms = content_tokens(parent_text)
    if len(question_terms & parent_terms) < min(2, len(question_terms)) or not question_terms:
        return "insufficient_query_match"
    if len(child_terms & parent_terms) < 2:
        return "insufficient_thread_match"
    # Score new content in clauses rather than borrowing a condition from elsewhere
    # in an otherwise repetitive message. URLs do not contribute to the checks.
    clauses = re.split(r"\n+|(?<=[.!?])\s+", re.sub(r"https?://\S+", "", parent_text))
    if not any(ACTION_DETAIL.search(clause) and len(content_tokens(clause) - child_terms) >= 3
               for clause in clauses):
        return "no_new_action_detail"
    return "eligible_dependent_tail"


class ReplyIndex:
    def __init__(self, messages):
        self.messages = messages
        ids = [m["msg_node"] for m in messages]
        if len(set(ids)) != len(ids):
            duplicates = [mid for mid, count in Counter(ids).items() if count > 1]
            raise ValueError(f"Ambiguous parent IDs: {duplicates[:5]}")
        by_id = {mid: i for i, mid in enumerate(ids)}
        self.parents = {}
        self.previous = {}
        self.edge_counts = Counter()
        times = [datetime.fromisoformat(m["timestamp"]) for m in messages]
        channels = defaultdict(list)
        for i, m in enumerate(messages):
            channels[m["_channel"]].append((times[i], i))
            parent_id = m.get("reply_to")
            parent = by_id.get(parent_id)
            if not parent_id:
                state = "no_reply"
            elif parent is None:
                state = "missing"
            elif parent == i:
                state = "self"
            elif messages[parent]["_channel"] != m["_channel"]:
                state = "cross_channel"
            elif times[parent] > times[i]:
                state = "later_than_child"
            else:
                state = "valid"
                self.parents[i] = parent
            self.edge_counts[state] += 1
        for items in channels.values():
            items.sort()
            for timestamp, child in items:
                position = bisect_left(items, (timestamp, -1))
                if position:
                    self.previous[child] = items[position - 1][1]
        self.scope = SoftReranker(messages)

    def eligible(self, anchors, targets, question, neighbor_kind):
        # The temporal control uses precisely the anchors with a valid reply edge.
        # The replacement candidate is then the preceding message in that group.
        links = self.parents if neighbor_kind == "reply" else self.previous
        require_author = bool(ATTRIBUTION.search(question)) and not targets.owner_question
        authors = {a.casefold() for a in targets.authors} if require_author else set()
        roles = set(targets.roles) if require_author else set()
        by_candidate = defaultdict(list)
        trace = []
        for child in anchors:
            parent = links.get(child) if child in self.parents else None
            if parent is None:
                state = "no_valid_link"
            else:
                m = self.messages[parent]
                state = "eligible"
                if targets.groups and m["_channel"] not in targets.groups:
                    state = "explicit_group_mismatch"
                elif (authors or roles) and m.get("author", "").casefold() not in authors and m.get("role") not in roles:
                    state = "explicit_attribution_mismatch"
                else:
                    by_candidate[parent].append(child)
            trace.append((child, parent, state))
        return by_candidate, trace


    def dependent_tail_links(self, top, targets, question, anchor_count):
        """Extend the original head anchors with demonstrably dependent replies."""
        links, trace = self.eligible(top[:anchor_count], targets, question, "reply")
        _, tail_trace = self.eligible(top[anchor_count:], targets, question, "reply")
        top_set = set(top)
        for child, parent, state in tail_trace:
            if state == "eligible":
                if parent in top_set:
                    state = "parent_already_in_context"
                else:
                    state = reply_dependency(question, self.messages[child], self.messages[parent])
                    if state == "eligible_dependent_tail":
                        links[parent].append(child)
            trace.append((child, parent, state))
        return links, trace


def select_context(base_pool, links, scores, config, *, expand=True, bonus=None,
                   keep_reply_pair=False):
    """Protect the base top5. Preserve original positions except for tail swaps."""
    top_k = config["top_k"]
    anchor_count = config["anchor_count"]
    bonus = config["relation_bonus"] if bonus is None else bonus
    pool = list(base_pool)
    base_top = pool[:top_k]
    original_pool = set(pool)
    if expand:
        additions = [i for i in links if i not in original_pool]
        if additions:
            pool[-len(additions):] = additions
    eligible = [i for i in links if i in pool and i not in base_top]
    eligible.sort(key=lambda i: (-float(scores[i]), i))
    selected = list(base_top)
    replacements = []
    protected = set(base_top[:anchor_count])
    replaced_positions = set()
    for candidate in eligible:
        if len(replacements) == config["max_replacements"]:
            break
        if keep_reply_pair:
            anchor = next((i for i in links[candidate] if i in selected), None)
            if anchor is None:
                continue
        else:
            anchor = None
        position = next((i for i in range(top_k - 1, anchor_count - 1, -1)
                         if i not in replaced_positions and base_top[i] not in protected
                         and base_top[i] != anchor), None)
        if position is None:
            continue
        removed = base_top[position]
        adjusted = float(scores[candidate]) + bonus
        if adjusted <= float(scores[removed]):
            continue
        selected[position] = candidate
        replaced_positions.add(position)
        if anchor is not None:
            protected.add(anchor)
        replacements.append((position + 1, removed, candidate, adjusted))
    return pool, selected, replacements
