from typing import Dict

# ---------------------------------------------------------------------------
# Trait → Genre Association Map
#
# Theoretical foundation: The Five Factor Model (FFM) posits that personality
# traits are continuous dimensions, not binary categories. Each trait
# proportionally predicts genre preferences based on empirical literature.
#
# Key literature:
#   McCrae & Costa (2003) — trait stability and reading behaviour
#   Furnham (2013) — personality and leisure preferences
#   Rentfrow & Gosling (2003) — links between personality and media consumption
#   Adnan (2020) — Big Five and digital reading preferences
#   Buljan & Mlačić (2024) — personality-content mapping
#   Simchon et al. (2023) — language style and personality in text
#
# Design rationale (Option B — Continuous Weighted Approach):
#   Rather than binary thresholds (>= 0.6), every trait always contributes to
#   genre weights, scaled continuously by its normalised score [0.0, 1.0].
#   This better reflects the FFM's core premise that personality is a spectrum.
#   The dominant traits naturally accumulate higher weights and surface first.
# ---------------------------------------------------------------------------

# Maps each trait to its associated genres and a base association strength.
# Strengths are grounded in the literature — some associations are stronger
# (e.g. Openness → Literary is well-established) than others.
TRAIT_GENRE_MAP: Dict[str, Dict[str, float]] = {
    "openness": {
        "Literary":     0.95,   # strongest predictor (Rentfrow & Gosling, 2003)
        "Philosophy":   0.95,
        "Science":      0.85,
        "Nonfiction":   0.7,
        "Fantasy":      0.6,   # imaginative / speculative fiction
        "Art":          0.65,
    },
    "conscientiousness": {
        "Business":     0.95,   # goal-orientation (Furnham, 2013)
        "Selfhelp":     0.95,
        "History":      0.8,
        "Nonfiction":   0.75,
        "Biography":    0.7,
    },
    "extraversion": {
        "Adventure":    0.95,   # stimulation-seeking (McCrae & Costa, 2003)
        "Biography":    0.85,
        "Travel":       0.9,
        "Drama":        0.65,
        "Crime":        0.6,
    },
    # Introversion pole — contributes when extraversion score is LOW.
    # Modelled as the complement: weight = (1 - extraversion) * strength
    "introversion": {
        "Fantasy":      0.95,
        "Scifi":        0.95,
        "Mystery":      0.85,
        "Poetry":       0.75,
    },
    "agreeableness": {
        "Romance":      0.95,   # empathy, relational focus (Adnan, 2020)
        "Drama":        0.9,
        "Literary":     0.75,
        "Children":     0.7,
        "Spirituality": 0.65,
    },
    "neuroticism": {
        "Selfhelp":     0.95,   # anxiety → coping literature (Simchon et al., 2023)
        "Spirituality": 0.95,
        "Mystery":      0.85,
        "Health":       0.7,
        "Drama":        0.6,
    },
}


def get_genre_weights(profile: Dict[str, float]) -> Dict[str, float]:
    """
    Compute a continuous, weighted genre preference map from a Big Five profile.

    Unlike threshold-based approaches, every trait always contributes to the
    output. The weight for each genre is the sum of (trait_score × association
    strength) across all traits that map to it, ensuring that even users with
    moderate scores receive psychologically meaningful recommendations.

    Args:
        profile: Dict with keys openness, conscientiousness, extraversion,
                 agreeableness, neuroticism — all floats in [0.0, 1.0].

    Returns:
        Dict mapping genre name → accumulated weight (higher = stronger match).
        Genres are returned sorted by weight descending.
    """
    weights: Dict[str, float] = {}

    trait_scores = {
        "openness":          profile.get("openness", 0.5),
        "conscientiousness": profile.get("conscientiousness", 0.5),
        "extraversion":      profile.get("extraversion", 0.5),
        "agreeableness":     profile.get("agreeableness", 0.5),
        "neuroticism":       profile.get("neuroticism", 0.5),
    }

    # Extraversion is bipolar: high → extraverted genres, low → introverted.
    extraversion_score = trait_scores["extraversion"]

    for trait, score in trait_scores.items():
        genre_associations = TRAIT_GENRE_MAP.get(trait, {})
        for genre, strength in genre_associations.items():
            weights[genre] = weights.get(genre, 0.0) + (score * strength)

    # Add introversion pole (complement of extraversion)
    introversion_score = 1.0 - extraversion_score
    for genre, strength in TRAIT_GENRE_MAP["introversion"].items():
        weights[genre] = weights.get(genre, 0.0) + (introversion_score * strength)

    # Sort by weight descending so callers can trivially take the top-N genres
    return dict(sorted(weights.items(), key=lambda x: x[1], reverse=True))
