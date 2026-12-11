"""Schneider-only sequence evidence and conservative ordering."""
import itertools
import re
from collections import Counter, defaultdict


def _schneider_names(official):
    return sorted({row["name"] for group in official.values() for row in group if row.get("name")})


def _component_positions(name, abbreviation):
    lower = name.casefold()
    needle = abbreviation.casefold()
    positions = []
    start = 0
    while True:
        index = lower.find(needle, start)
        if index < 0:
            break
        positions.append(index)
        start = index + 1
    return positions


def _candidate_support(candidate_parts, names):
    candidate = "".join(p["abbreviation"] for p in candidate_parts)
    exact = [name for name in names if name.casefold() == candidate.casefold()]
    containing = [name for name in names if name.casefold().find(candidate.casefold()) >= 0]
    pair_examples = []
    adjacent_examples = []
    adjacent_counts = {}
    for name in names:
        lower = name.casefold()
        ordered = True
        cursor = 0
        for part in candidate_parts:
            positions = _component_positions(name, part["abbreviation"])
            valid = [position for position in positions if position >= cursor]
            if not valid:
                ordered = False
                break
            cursor = valid[0] + len(part["abbreviation"])
        if ordered:
            pair_examples.append(name)
        for left, right in zip(candidate_parts, candidate_parts[1:]):
            combined = (left["abbreviation"] + right["abbreviation"]).casefold()
            if combined in lower:
                adjacent_examples.append(name)
                adjacent_counts[(left["abbreviation"], right["abbreviation"])] = (
                    adjacent_counts.get((left["abbreviation"], right["abbreviation"]), 0) + 1
                )
                break
    strong_adjacent_count = sum(count for count in adjacent_counts.values() if count >= 5)
    suffix_score = 0
    prefix_score = 0
    boundary_examples = []
    if candidate_parts:
        last_abbreviation = candidate_parts[-1]["abbreviation"].casefold()
        first_abbreviation = candidate_parts[0]["abbreviation"].casefold()
        suffix_score = sum(1 for name in names if name.casefold().endswith(last_abbreviation))
        prefix_score = sum(1 for name in names if name.casefold().startswith(first_abbreviation))
        boundary_examples = [name for name in names if name.casefold().endswith(last_abbreviation)][:5]
    examples = list(dict.fromkeys(exact + containing + pair_examples + adjacent_examples + boundary_examples))[:5]
    boundary_score = suffix_score * 2 + prefix_score
    score = len(exact) * 20 + len(containing) * 4 + strong_adjacent_count * 2 + len(adjacent_examples) + boundary_score
    return {"score": score, "exact": exact, "containing": containing,
            "ordered": pair_examples, "adjacent": list(dict.fromkeys(adjacent_examples)),
            "adjacent_counts": adjacent_counts, "strong_adjacent_count": strong_adjacent_count,
            "prefix_score": prefix_score, "suffix_score": suffix_score,
            "examples": examples}


def sequence_evidence(query, results, official, generated=None):
    names = _schneider_names(official)
    stack = list(dict.fromkeys(
        row["name"] for row in results
        if row.get("source") == "Reviewed stack mapping"
    ))
    candidates = list(stack)
    if generated and generated not in candidates:
        candidates.append(generated)
    if not candidates:
        return {"status": "insufficient_evidence", "candidates": [], "preferred": None,
                "basis": "No candidate available for Schneider ordering analysis."}
    rows = []
    for candidate in candidates:
        exact = [name for name in names if name.casefold() == candidate.casefold()]
        containing = [name for name in names if candidate.casefold() in name.casefold()]
        # Split only for display-independent evidence; the concatenated name is
        # compared as a whole first, avoiding arbitrary substring reordering.
        score = len(exact) * 20 + len(containing) * 4
        examples = list(dict.fromkeys(exact + containing))[:8]
        rows.append({"name": candidate,
                     "candidate_type": "Reviewed stack" if candidate in stack else "Generated suggestion",
                     "exact_count": len(exact), "containing_count": len(containing),
                     "ordered_count": 0, "examples": examples, "score": score})
    rows.sort(key=lambda row: (-row["score"], row["name"]))
    best = rows[0]["score"]
    winners = [row for row in rows if row["score"] == best]
    status = "supported" if best > 0 and len(winners) == 1 else (
        "ambiguous" if best > 0 else "insufficient_evidence"
    )
    return {"status": status, "candidates": rows,
            "preferred": winners[0]["name"] if status == "supported" else None,
            "basis": "Observed Schneider name/component ordering only; no approval inferred."}


def _collision_info(parts):
    fallback = defaultdict(list)
    for part in parts:
        if part.get("source") == "Fallback, review":
            fallback[part["abbreviation"].casefold()].append(part["word"])
    collisions = []
    for abbreviation, words in fallback.items():
        words = list(dict.fromkeys(words))
        if len(words) > 1:
            collisions.append({"abbreviation": parts[next(
                i for i, part in enumerate(parts)
                if part["abbreviation"].casefold() == abbreviation
            )]["abbreviation"], "words": words})
    return collisions


def extended_sequence(query, components, official, generated=None):
    parts = [{"word": str(part.get("word", "")),
              "abbreviation": str(part.get("abbreviation", "")),
              "source": str(part.get("source", ""))}
             for part in (components or []) if part.get("abbreviation")]
    if not parts:
        return {"status": "insufficient_evidence", "recognized": [], "unmatched": [],
                "suggestion": None, "alternatives": [], "examples": [],
                "reason": "Schneider does not provide enough similar examples to confirm this sequence.",
                "collisions": []}

    names = _schneider_names(official)
    recognized_sources = {"Schneider phrase-inferred", "Schneider-inferred", "Naming token", "Acronym"}
    recognized = [part for part in parts if part["source"] in recognized_sources]
    unmatched = [part for part in parts if part not in recognized]
    natural = generated or "".join(part["abbreviation"] for part in parts)
    collisions = _collision_info(parts)

    if not recognized:
        return {"status": "insufficient_evidence", "recognized": [], "unmatched": unmatched,
                "suggestion": natural, "alternatives": [], "examples": [],
                "supporting_count": 0,
                "reason": "Schneider does not provide enough similar examples to confirm this sequence.",
                "collisions": collisions}

    unknown = unmatched
    arrangements = []
    if unknown:
        for permutation in itertools.permutations(range(len(parts))):
            # This is deliberately bounded; inputs are limited to 200 characters.
            if len(parts) > 8:
                break
            arranged = [parts[index] for index in permutation]
            arrangements.append(arranged)
    else:
        arrangements = [list(permutation) for permutation in itertools.permutations(parts)
                        if len(parts) <= 8]

    if len(parts) > 8:
        arrangements = [parts]

    rows = []
    natural_key = tuple(part["word"].casefold() for part in parts)
    for arranged in arrangements:
        support = _candidate_support(arranged, names)
        name = "".join(part["abbreviation"] for part in arranged)
        rows.append({"name": name, "parts": arranged, "support": support,
                     "is_natural": tuple(part["word"].casefold() for part in arranged) == natural_key})

    natural_rows = [row for row in rows if row["is_natural"]]
    natural_support = natural_rows[0]["support"] if natural_rows else {"score": 0}
    by_name = {}
    for row in rows:
        by_name.setdefault(row["name"], row)
    ranked = sorted(by_name.values(),
                    key=lambda row: (
                        -row["support"]["score"],
                        0 if row["is_natural"] else 1,
                        row["name"],
                    ))
    winner = ranked[0]
    winner_support = winner["support"]
    natural_score = natural_support["score"]
    if natural_rows and natural_support.get("suffix_score", 0) >= 5:
        winner = natural_rows[0]
        winner_support = natural_support

    exact_support = len(winner_support["exact"]) > 0
    adjacent_support = winner_support["strong_adjacent_count"] > 0
    boundary_support = (
        winner_support.get("suffix_score", 0) >= 5
        or winner_support.get("prefix_score", 0) >= 5
    )
    clear_support = exact_support or adjacent_support or boundary_support
    if len(parts) >= 3 and not winner["is_natural"]:
        clear_support = clear_support and (
            winner_support["strong_adjacent_count"] >= len(parts) - 1
        )
    tied_top = [row for row in ranked if row["support"]["score"] == winner_support["score"]]
    if clear_support and winner_support["score"] > natural_score:
        status = "supported"
    elif winner_support["score"] > 0:
        status = "ambiguous"
    else:
        status = "insufficient_evidence"

    if status == "insufficient_evidence":
        suggestion = natural
        reason = "Schneider does not provide enough similar examples to confirm this sequence."
    elif status == "ambiguous":
        suggestion = natural
        reason = "Some naming components match Schneider patterns, but the sequence is not conclusive."
    else:
        suggestion = winner["name"]
        reason = "The component sequence has support in similar Schneider names."

    alternatives = [] if status != "supported" else list(dict.fromkeys(
        row["name"] for row in ranked
        if row["name"] != suggestion and row["support"]["score"] >= natural_score
    ))[:4]
    examples = winner_support["examples"][:5]
    return {"status": status, "recognized": recognized, "unmatched": unmatched,
            "suggestion": suggestion, "alternatives": alternatives, "examples": examples,
            "supporting_count": winner_support["score"],
            "reason": reason, "collisions": collisions}


def final_recommendation(results, sequence_analysis, extended_sequence, generated):
    stack = list(dict.fromkeys(
        row["name"] for row in results
        if row.get("source") == "Reviewed stack mapping"
    ))
    if stack:
        if len(stack) == 1:
            name = stack[0]
            return {"name": name, "kind": "reviewed",
                    "text": "We suggest using **" + name + "** because this name already exists in your reviewed stack mappings."}
        evidence_name = sequence_analysis.get("preferred") if sequence_analysis else None
        if evidence_name in stack:
            return {"name": evidence_name, "kind": "reviewed",
                    "text": "We suggest using **" + evidence_name + "** because the Schneider evidence best supports this reviewed name."}
        return {"name": None, "alternatives": stack, "kind": "reviewed_alternatives",
                "text": "Your reviewed stack has multiple alternatives: **" + "**, **".join(stack) + "**. None is clearly preferred by the available evidence."}

    schneider_names = list(dict.fromkeys(
        row["name"] for row in results
        if row.get("source") in ("Schneider name", "Schneider description")
    ))
    exact = [name for name in schneider_names
             if generated and name.casefold() == generated.casefold()]
    if exact:
        name = exact[0]
        return {"name": name, "kind": "schneider_exact",
                "text": "We suggest using **" + name + "** because this name is available in the Schneider naming dictionary."}

    if extended_sequence and extended_sequence.get("status") in ("supported", "ambiguous", "some_evidence"):
        name = extended_sequence.get("suggestion") or generated
        if name:
            note = ""
            collisions = extended_sequence.get("collisions") or []
            if collisions:
                affected = ", ".join(
                    "/".join(collision["words"]) for collision in collisions
                )
                note = " The abbreviations for " + affected + " still require review."
            if extended_sequence["status"] == "ambiguous":
                text = "We suggest using **" + name + "** based on some Schneider naming patterns. The sequence is not conclusive."
            else:
                text = "We suggest using **" + name + "** based on the observed Schneider naming sequence." + note
            return {"name": name, "kind": "sequence_supported", "text": text}

    name = generated
    if name:
        collisions = extended_sequence.get("collisions") if extended_sequence else []
        collision_note = ""
        if collisions:
            affected = ", ".join("/".join(item["words"]) for item in collisions)
            collision_note = " The abbreviations for " + affected + " still require review."
        return {"name": name, "kind": "provisional",
                "text": "We suggest using **" + name + "** as a provisional SEBA name. Schneider sequence evidence is insufficient." + collision_note}
    return {"name": None, "kind": "none",
            "text": "We suggest checking this parameter again; no SEBA name could be generated."}
