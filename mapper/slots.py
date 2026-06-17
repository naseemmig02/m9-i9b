"""Slot extraction — fill the named slots a shape's Cypher template needs.

Each shape in `shapes.CANONICAL_CYPHER` carries `$param` placeholders.
Your `extract_slots(question, shape)` returns a dict whose keys are the
parameter names the template expects, e.g.:

  ShapeId.Q1 → {"ingredient": "ginger"}
  ShapeId.Q5 → {"cuisine": "Sichuan", "ingredient": "ginger"}
  ShapeId.Q9 → {"cuisine": "Italian"}
  ShapeId.Q10 → {"max_minutes": 30}
  ShapeId.Q14 → {"ingredient": "ginger", "exclude_ingredient": "garlic"}

See `data/eval_questions.jsonl` for the gold (question_text, shape, slots)
triples used by the autograder.
"""

import re
import spacy
from .shapes import ShapeId
from .intent import CUISINES, INGREDIENTS, TECHNIQUES

# Load spaCy model for NER
nlp = spacy.load("en_core_web_sm")


def extract_slots(question: str, shape: ShapeId) -> dict:
    """Extract slot values for the given shape from the question text.

    Suggested approach:
      - spaCy NER for PERSON entities (q2, q8 author slot).
      - A short hand-authored vocabulary list of the cuisines and
        ingredients in the recipe KG — string-match the question against
        it case-insensitively. The lists are small (16 cuisines, 40
        ingredients) so a literal-match approach is fine.
      - For q10: a regex like `under (\\d+)\\s*minutes` to pull the
        integer threshold.
      - For q14: split the question on "but not" / "without" to get the
        positive and negative ingredient slots.

    Return a dict whose keys EXACTLY match the `$param` names in
    shapes.CANONICAL_CYPHER[shape]. Returning a slot dict missing a
    required parameter will surface as a Neo4j ParameterMissing error
    at query time — that is fail-loud and desired.

    Values must be the canonical form the KG uses (e.g., 'Italian' not
    'italian'; 'ginger' not 'Ginger'). Match against the schema vocabulary
    rather than echoing the surface form of the question.
    """
    slots = {}
    q_lower = question.lower()
    
    # Helper functions to find canonical terms
    def find_canonical_cuisine(q: str) -> str | None:
        for cuisine in CUISINES:
            if cuisine.lower() in q_lower:
                return cuisine
        return None
    
    def find_canonical_ingredient(text: str) -> str | None:
        text_lower = text.lower()
        # Check longer ingredients first to avoid partial matches
        sorted_ingredients = sorted(INGREDIENTS, key=lambda x: len(x), reverse=True)
        for ing in sorted_ingredients:
            if ing.lower() in text_lower:
                return ing
        return None
    
    def find_canonical_technique(q: str) -> str | None:
        for tech in TECHNIQUES:
            if tech.lower() in q_lower:
                return tech
        return None
    
    def find_author(q: str) -> str | None:
        doc = nlp(q)
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                return ent.text
        return None
    
    # Handle each shape
    if shape == ShapeId.Q1:
        slots["ingredient"] = find_canonical_ingredient(question)
    elif shape == ShapeId.Q2:
        slots["author"] = find_author(question)
    elif shape in (ShapeId.Q3, ShapeId.Q4):
        slots["cuisine"] = find_canonical_cuisine(question)
    elif shape in (ShapeId.Q5, ShapeId.Q6):
        slots["cuisine"] = find_canonical_cuisine(question)
        slots["ingredient"] = find_canonical_ingredient(question)
    elif shape == ShapeId.Q7:
        slots["technique"] = find_canonical_technique(question)
    elif shape == ShapeId.Q8:
        slots["author"] = find_author(question)
        slots["ingredient"] = find_canonical_ingredient(question)
    elif shape == ShapeId.Q9:
        slots["cuisine"] = find_canonical_cuisine(question)
    elif shape == ShapeId.Q10:
        match = re.search(r"under (\d+)\s*minutes", question, re.IGNORECASE)
        if match:
            slots["max_minutes"] = int(match.group(1))
    elif shape == ShapeId.Q11:
        slots["cuisine"] = find_canonical_cuisine(question)
    elif shape == ShapeId.Q12:
        slots["cuisine"] = find_canonical_cuisine(question)
    elif shape == ShapeId.Q13:
        slots["ingredient"] = find_canonical_ingredient(question)
    elif shape == ShapeId.Q14:
        # Split on "but not" or "without"
        split_on = None
        if "but not" in q_lower:
            split_on = "but not"
        elif "without" in q_lower:
            split_on = "without"
        
        if split_on:
            parts = re.split(split_on, question, flags=re.IGNORECASE)
            positive_part = parts[0]
            negative_part = parts[1]
            slots["ingredient"] = find_canonical_ingredient(positive_part)
            slots["exclude_ingredient"] = find_canonical_ingredient(negative_part)
    elif shape == ShapeId.Q15:
        slots["technique"] = find_canonical_technique(question)
    
    return slots
