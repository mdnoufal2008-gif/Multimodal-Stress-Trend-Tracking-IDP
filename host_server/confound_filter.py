CONFOUND_DISCOUNTS = {
    "None": {"voice": 1.0, "jaw": 1.0},
    "Illness": {"voice": 0.25, "jaw": 0.85},
    "Caffeine": {"voice": 0.45, "jaw": 0.70},
    "Sleep_Loss": {"voice": 0.50, "jaw": 0.80},
}

VOICE_FEATURES = {"f0_std", "pause_ratio", "jitter_local", "shimmer_local"}


def apply_confound_filter(raw_z_scores: dict, confound_tag: str) -> dict:
    """Attenuates acoustic artifacts when 1-tap illness, caffeine, or sleep loss is logged."""
    weights = CONFOUND_DISCOUNTS.get(confound_tag, CONFOUND_DISCOUNTS["None"])
    adjusted = {}
    for feat, z_val in raw_z_scores.items():
        factor = weights["voice"] if feat in VOICE_FEATURES else weights["jaw"]
        adjusted[feat] = round(z_val * factor, 3)
    return adjusted