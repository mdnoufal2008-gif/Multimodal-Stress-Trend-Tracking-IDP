import numpy as np

# Population priors (Days 1-5 cold-start anchor)
PUBLIC_PRIORS = {
    "f0_std": (22.0, 6.0),
    "pause_ratio": (0.22, 0.06),
    "jitter_local": (0.012, 0.004),
    "shimmer_local": (0.045, 0.015),
    "clench_count": (1.0, 0.8),
    "clench_intensity_g": (0.04, 0.03),
}


def compute_bayesian_z_scores(current_features: dict, history_rows: list) -> dict:
    """Blends public prior (weight alpha) with personal 5-7 day norm (weight 1-alpha)."""
    n_hist = len(history_rows)
    alpha = max(0.0, 1.0 - (n_hist / 6.0))  # Decays to 0 by Day 7

    z_scores = {}
    for feat, (prior_mu, prior_sigma) in PUBLIC_PRIORS.items():
        val = float(current_features.get(feat, prior_mu))
        if n_hist >= 2:
            hist_vals = [float(r[feat]) for r in history_rows[-7:]]
            pers_mu = float(np.mean(hist_vals))
            pers_sigma = max(float(np.std(hist_vals)), prior_sigma * 0.5)
        else:
            pers_mu, pers_sigma = prior_mu, prior_sigma

        blend_mu = alpha * prior_mu + (1.0 - alpha) * pers_mu
        blend_sigma = alpha * prior_sigma + (1.0 - alpha) * pers_sigma
        z_scores[feat] = round((val - blend_mu) / max(blend_sigma, 1e-4), 3)

    return z_scores