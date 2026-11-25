"""Diagnostic coverage of explicitly annotated evidence; never runtime retrieval input."""


def known_support_coverage(groups, retrieved_ids):
    """Alternatives within a group are OR; separate known-support groups are AND.

    Missing a non-exhaustive annotation does not prove all real support is absent.
    """
    if not groups or any(not group for group in groups):
        raise ValueError("Evidence annotations require nonempty groups")
    observed = set(retrieved_ids)
    hits = [bool(set(group) & observed) for group in groups]
    return {"known_groups": len(hits), "hit_groups": sum(hits),
            "any_known_group_hit": any(hits), "all_known_groups_hit": all(hits)}
