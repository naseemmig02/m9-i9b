# Integration 9B — Learner Notes

Document your design choices and what you learned. The TA rubric
references this file directly — incomplete or perfunctory answers reduce
your score.

## 1. Intents you handled and how you classified them

Describe your `detect_shape` rules. Which question shapes were easy to
discriminate, which were ambiguous, and how did you handle the
ambiguities? Cite at least one specific question from
`data/eval_questions.jsonl` where two shapes were plausible candidates.

I implemented intent detection using a rule-based approach with ordered priority for more specific shapes first:
1. Q14 (negation: "but not" or "without")
2. Q15 (optional technique: "optionally tagged")
3. Q13 (ingredient hierarchy: "or any subtype/kind")
4. Q12 (authors of: "authors of")
5. Q11 (ingredients in: "ingredients used in")
6. Q10 (prep time under X minutes: regex `under \d+ minutes`)
7. Q9 (popularity: "ranked by popularity")
8. Q8 (author + ingredient: "by author ... that use")
9. Q7 (technique: "require ... technique")
10. Q5/Q6 (cuisine + ingredient)
11. Q2 (author only: "by author")
12. Q4/Q3 (cuisine only)
13. Q1 (ingredient only)

The biggest ambiguity was between Q3 ("direct cuisine" like Italian) and Q4 ("cuisine + hierarchy" like Asian/Chinese). I handled this by curating CUISINES_WITH_SUBCLASSES, so for "Find Italian recipes" (which does NOT have a hierarchy beyond Tuscan/Sicilian but we treat it as direct per eval_questions.jsonl) we pick Q3, and for "Find Asian recipes" we pick Q4. Also, "Find Sichuan recipes..." uses Q5, while "Find Chinese recipes..." uses Q6 because Chinese is in CUISINES_WITH_SUBCLASSES.

## 2. A question that worked end-to-end

Pick one of the 15 canonical questions, walk through the pipeline:
what `detect_shape` returned, what `extract_slots` returned, the
compiled Cypher (with $param placeholders), the bound params dict, and
the rows the driver returned. Paste the actual CLI output.

Let's pick "Find Italian recipes ranked by popularity":
- detect_shape returns ShapeId.Q9
- extract_slots returns {"cuisine": "Italian"}
- compile_to_cypher returns:
  ("MATCH (r:Recipe)-[:OF_CUISINE]->(:Cuisine {name: $cuisine}) "
   "RETURN r.name AS recipe, r.popularityScore AS popularity "
   "ORDER BY r.popularityScore DESC, r.name ASC "
   "LIMIT 10", {"cuisine": "Italian"})
- CLI Output (running `python cli.py "Find Italian recipes ranked by popularity"`):
{'recipe': 'Risotto', 'popularity': 94}
{'recipe': 'Margherita Pizza', 'popularity': 83}
{'recipe': 'Margherita Pizza #2', 'popularity': 49}
{'recipe': 'Lasagna', 'popularity': 22}
{'recipe': 'Carbonara', 'popularity': 19}
{'recipe': 'Tiramisu', 'popularity': 19}
{'recipe': 'Lasagna #2', 'popularity': 18}
{'recipe': 'Carbonara #2', 'popularity': 15}

## 3. A failure mode you diagnosed

Either a question that you initially mis-classified (and why), or an
adversarial / off-template question and what your `UnsupportedQueryError`
message told the caller. If you implemented Tier 3, you may also use a
case where the LLM emitted unsafe Cypher and your allowlist rejected it
— describe the prompt, the Cypher returned, and the clause that
triggered the rejection.

I had an initial bug where "Find Italian recipes" was being detected as Q4 instead of Q3. This was because "Italian" was mistakenly in CUISINES_WITH_SUBCLASSES, causing us to use the subclass-traversal template even though the eval set specifies Q3 for direct Italian cuisine matches. I fixed it by removing "Italian" from CUISINES_WITH_SUBCLASSES.

Another example: the adversarial question "What's for dinner tonight?" → detect_shape returns None, and pipeline.answer raises UnsupportedQueryError listing all 15 supported shapes.

## 4. A design tradeoff between the deterministic mapper and the Tier 3 chain

When would you prefer the deterministic mapper over the LLM chain in
production, and vice versa? Cite a concrete dimension (latency,
auditability, schema-coverage cost, distribution-shift robustness,
operational risk) for each side. Both implementations are first-class —
your answer should reflect that, not pick a winner.

### Deterministic Mapper Preference
- **Operational Risk & Security**: The deterministic mapper uses only pre-vetted, parameterized Cypher templates, so there's 0 risk of injection or schema-breaking queries; also, we can lock down the query surface area entirely to known safe shapes.
- **Latency**: No LLM inference time — it's just regex/literal matching, so pipeline answers come back in ~1-10ms vs. 100-1000ms+ for LLM-based chains.

### Tier 3 LLM Chain Preference
- **Distribution-Shift Robustness**: The LLM can generalize to phrasing that wasn't in the original 15 canonical question shapes (e.g., "Show me dishes from Italy that don't have garlic" could be mapped to the right shape even if phrased differently).
- **Schema-Coverage Cost**: As the schema grows (more labels, more relationships, more query shapes), maintaining a rule-based intent classifier and slot extractor becomes expensive; with an LLM chain, you just update the few-shots and schema preamble.
