"""Offline alias ranking. The model only reads the configured field dictionary."""

from collections import Counter
from copy import deepcopy
import math
import re


MODEL = "character-ngram-tfidf-v1"
MIN_SCORE = 0.38
MIN_MARGIN = 0.12


def _words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def _grams(text):
    counts = Counter()
    for word in _words(text):
        padded = f"^{word}$"
        for size in (2, 3, 4):
            counts.update(padded[index:index + size] for index in range(len(padded) - size + 1))
    return counts


def _checked_label(label):
    if not isinstance(label, str) or not label.strip() or len(label) > 128 or not label.isprintable():
        raise ValueError("Provide a printable field label of 1 to 128 characters")
    return label.strip()


def _field_labels(rules, source):
    sources = rules.get("sources", {})
    if source is None and sources:
        raise ValueError("Choose a source for a source-aware ruleset")
    if source is not None and source not in sources:
        raise ValueError("Choose a source from the active ruleset")
    for field, rule in sorted(rules["fields"].items()):
        aliases = rule.get("aliases", [])
        if isinstance(aliases, dict):
            aliases = [*aliases.get("*", []), *aliases.get(source, [])]
        scoped = rule.get("source_aliases", {})
        yield field, sorted({*aliases, *scoped.get(source, [])}, key=lambda value: (value.casefold(), value))


def suggest_alias(rules, label, source=None, comparison=None):
    """Rank the nearest fields and abstain when the lead is weak or ambiguous."""
    label = _checked_label(label)
    fields = list(_field_labels(rules, source))
    known = [field for field, aliases in fields if any(alias.strip().casefold() == label.casefold()
                                                      for alias in (aliases if rules.get("sources") else [field, *aliases]))]
    references = [(field, alias) for field, aliases in fields for alias in dict.fromkeys([field, *aliases])]
    samples = [(field, alias, _grams(alias)) for field, alias in references]
    document_frequency = Counter(gram for _, _, grams in samples for gram in grams.keys())

    def vector(grams):
        weights = {gram: (1 + math.log(count)) * (1 + math.log((1 + len(samples)) / (1 + document_frequency[gram])))
                   for gram, count in grams.items()}
        magnitude = math.sqrt(sum(weight * weight for weight in weights.values()))
        return {gram: weight / magnitude for gram, weight in weights.items()} if magnitude else {}

    query = vector(_grams(label))
    pair = {}
    if comparison is not None:
        comparison = _checked_label(comparison)
        target = vector(_grams(comparison))
        pair = {"comparison": comparison, "pair_score": round(min(1.0, sum(
            weight * target.get(gram, 0) for gram, weight in query.items())), 4)}
    if known:
        return {**pair, "model": MODEL, "label": label, "source": source, "status": "already_mapped" if len(known) == 1 else "abstain",
                "reason": "The selected dictionary already contains this label." if len(known) == 1 else "The label already has conflicting mappings.",
                "mapped_fields": known, "recommended_field": None, "candidates": []}

    best_by_field = {}
    for field, alias, grams in samples:
        target = vector(grams)
        score = sum(weight * target.get(gram, 0) for gram, weight in query.items())
        best = best_by_field.get(field)
        if score > 0 and (best is None or score > best["score"]):
            best_by_field[field] = {"field": field, "matched_label": alias, "score": min(score, 1.0),
                                    "shared_words": sorted(set(_words(label)) & set(_words(alias)))}

    ranked = sorted(best_by_field.values(), key=lambda candidate: (-candidate["score"], candidate["field"]))
    word_owners = {}
    for field, alias in references:
        for word in _words(alias):
            word_owners.setdefault(word, set()).add(field)
    distinctive_fields = {candidate["field"] for candidate in ranked if candidate["score"] >= 0.30
                          and any(len(word_owners[word]) == 1 for word in candidate["shared_words"])}
    top = ranked[0]["score"] if ranked else 0.0
    lead = top - (ranked[1]["score"] if len(ranked) > 1 else 0.0)
    if top < MIN_SCORE:
        recommendation, reason = None, "No candidate met the similarity threshold."
    elif lead < MIN_MARGIN or len(distinctive_fields) > 1:
        recommendation, reason = None, "The label has competing similarities across fields."
    else:
        recommendation, reason = ranked[0]["field"], "One field has a clear similarity lead; confirm it before proposing an alias."
    return {**pair, "model": MODEL, "label": label, "source": source, "status": "suggested" if recommendation else "abstain",
            "reason": reason, "recommended_field": recommendation, "score_margin": round(lead, 4),
            "candidates": [{**candidate, "score": round(candidate["score"], 4)} for candidate in ranked[:3]]}


def propose_alias_change(rules, *, label, source, field, comparison=None):
    """Create a ruleset candidate. A source-aware change may never fall back to a global alias."""
    suggestion = suggest_alias(rules, label, source, comparison)
    if comparison is not None:
        if field not in {item["field"] for item in suggestion["candidates"]}:
            raise ValueError("Choose one of the ranked fields from the current dictionary")
        suggestion["selected_field"] = field
    elif not field or suggestion["recommended_field"] != field:
        raise ValueError("Choose the recommended field, or use manual rule review if the model abstained")
    candidate = deepcopy(rules)
    rule = candidate["fields"][field]
    if source is not None:
        rule.setdefault("source_aliases", {}).setdefault(source, []).append(suggestion["label"])
    else:
        if isinstance(rule.get("aliases"), dict):
            raise ValueError("A source is required for proposing an alias in this ruleset")
        rule.setdefault("aliases", []).append(suggestion["label"])
    return candidate, suggestion


from mcv.suggest.proposals import (  # noqa: E402, F401
    RuleProposalDraft,
    draft_code_table_proposals,
    draft_column_mapping_proposal,
    draft_proposals_from_results,
    draft_zero_pad_proposals,
)
