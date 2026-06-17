"""Intent classifier — map NL question to a canonical ShapeId.

This file is your responsibility. Read the 15 supported shapes in
`shapes.ShapeId` and `shapes.CANONICAL_CYPHER`, then implement
`detect_shape` so that each of the 15 canonical eval questions in
`data/eval_questions.jsonl` is classified to the gold shape, and
adversarial / off-template questions return None.

The deterministic mapper is the production-discipline arm of M9B; a
classifier that returns the wrong shape on a supported question is a
real bug, and a classifier that returns a confident answer on an
off-template question is the silent-failure mode the Reading warns
against. Prefer None over a false positive.
"""

from .shapes import ShapeId

# Canonical vocabularies
CUISINES = [
    "World", "Asian", "European", "Americas", "Chinese", "Japanese", "Indian",
    "Thai", "Sichuan", "Italian", "French", "Spanish", "Tuscan", "Sicilian",
    "Mexican", "NorthAmerican"
]
INGREDIENTS = [
    "ginger", "garlic", "basil", "orange", "turkey", "sage", "salt", "pepper",
    "peppercorn", "szechuan peppercorn", "chili", "tomato", "onion", "scallion",
    "soy sauce", "rice", "rice noodles", "wheat noodles", "egg", "chicken",
    "beef", "pork", "tofu", "shrimp", "fish", "lemon", "lime", "cilantro",
    "parsley", "thyme", "rosemary", "oregano", "flour", "butter", "cheese",
    "cream", "milk", "olive oil", "sesame oil", "vinegar"
]
TECHNIQUES = [
    "wok", "braise", "saute", "roast", "grill", "steam", "fry", "bake", "boil",
    "simmer", "smoke", "poach"
]
CUISINES_WITH_SUBCLASSES = {"Asian", "Chinese", "European", "Americas", "Mexican"}


def detect_shape(question: str) -> ShapeId | None:
    """Classify the question into one of the 15 ShapeId values, or None.

    Suggested approach: a small set of keyword / regex rules over the
    question text that match the shape vocabulary used by the recipe
    KG. Look for cues such as:
      - "by author <name>", "by <Name>"   → author shapes
      - "<cuisine name>"                  → cuisine shapes
      - "use <ingredient>", "with <ingredient>" → ingredient shapes
      - "but not <ingredient>"            → q14 (negation)
      - "ranked by popularity" / "most popular" → q9
      - "under <N> minutes"               → q10
      - "ingredients used in"             → q11 (inverse)
      - "authors of"                      → q12
      - "or any subtype" / "or any kind"  → q13
      - "optionally tagged"               → q15
      - "require <technique>"             → q7

    For cuisines and ingredients, you can use the schema label vocabulary
    (Cuisine.name values, Ingredient.name values) to disambiguate which
    slot type the question is naming. A spaCy NER pass on PERSON entities
    helps for q2 / q8.

    Returns None when no rule fires — the orchestrator raises
    UnsupportedQueryError in that case, which is the correct behaviour
    for an out-of-scope question.
    """
    q_lower = question.lower()
    
    # First, check for q14: "but not" or "without" + ingredient
    has_but_not = "but not" in q_lower or "without" in q_lower
    has_ingredient_cue = "use " in q_lower or "with " in q_lower
    if has_but_not and has_ingredient_cue:
        return ShapeId.Q14
    
    # Check for q15: "optionally tagged"
    if "optionally tagged" in q_lower:
        return ShapeId.Q15
    
    # Check for q13: "or any subtype" or "or any kind"
    if "or any subtype" in q_lower or "or any kind" in q_lower:
        return ShapeId.Q13
    
    # Check for q12: "authors of"
    if "authors of" in q_lower:
        return ShapeId.Q12
    
    # Check for q11: "ingredients used in"
    if "ingredients used in" in q_lower:
        return ShapeId.Q11
    
    # Check for q10: "under N minutes"
    import re
    if re.search(r"under \d+ minutes", q_lower):
        return ShapeId.Q10
    
    # Check for q9: "ranked by popularity"
    if "ranked by popularity" in q_lower:
        return ShapeId.Q9
    
    # Check for q8: "by author ... that use"
    has_author_cue = "by author" in q_lower
    if has_author_cue and has_ingredient_cue:
        return ShapeId.Q8
    
    # Check for q7: "require ... technique"
    has_technique = any(t.lower() in q_lower for t in TECHNIQUES)
    if "require" in q_lower and has_technique:
        return ShapeId.Q7
    
    # Now check for cuisine + ingredient conjunctions (q5, q6)
    has_cuisine = any(c.lower() in q_lower for c in CUISINES)
    if has_cuisine and has_ingredient_cue:
        # Check if cuisine is in CUISINES_WITH_SUBCLASSES (q6) or not (q5)
        # From eval questions, Sichuan is q5 (direct), Chinese is q6 (with subclass)
        if "sichuan" in q_lower:
            return ShapeId.Q5
        # Check other cuisines that use subclass traversal
        for c in CUISINES_WITH_SUBCLASSES:
            if c.lower() in q_lower and c != "Sichuan":
                return ShapeId.Q6
        # Default to q5 for direct cuisine match
        return ShapeId.Q5
    
    # Check for q2: "by author"
    if has_author_cue:
        return ShapeId.Q2
    
    # Check for q4: cuisine with subclass traversal (like Asian, Chinese)
    if has_cuisine:
        for c in CUISINES_WITH_SUBCLASSES:
            if c.lower() in q_lower:
                return ShapeId.Q4
        return ShapeId.Q3
    
    # Check for q1: "use <ingredient>" or "with <ingredient>"
    if has_ingredient_cue:
        return ShapeId.Q1
    
    # No match
    return None
