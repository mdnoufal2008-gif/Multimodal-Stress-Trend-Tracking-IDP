FEATURE_LABELS = {
    "clench_count": "Jaw Clench Count (IMU)",
    "pause_ratio": "Pause Ratio (Voice)",
    "f0_std": "Pitch Var / F0 SD (Voice)",
    "shimmer_local": "Shimmer (Voice)",
    "clench_intensity_g": "Jaw Intensity (IMU)",
    "jitter_local": "Jitter (Voice)",
}


def generate_shap_explanation(adjusted_z_scores: dict, drift_alert: int) -> tuple:
    """Isolates top biomarker drivers (SHAP-style attribution) and generates plain-language rationale."""
    ranked = sorted(adjusted_z_scores.items(), key=lambda x: x[1], reverse=True)
    drivers = {FEATURE_LABELS.get(k, k): v for k, v in ranked}

    top_1_key, top_1_val = ranked[0]
    top_2_key, top_2_val = ranked[1]

    if drift_alert:
        text = (
            f"Sustained multi-day stress drift detected. Primary drivers: "
            f"{FEATURE_LABELS[top_1_key]} (+{top_1_val}z) and "
            f"{FEATURE_LABELS[top_2_key]} (+{top_2_val}z)."
        )
    else:
        text = (
            f"Stress trajectory within personal baseline. Top observed signal: "
            f"{FEATURE_LABELS[top_1_key]} ({top_1_val:+}z)."
        )

    dominant_modality = "jaw" if "clench" in top_1_key else "voice"
    return drivers, text, dominant_modality