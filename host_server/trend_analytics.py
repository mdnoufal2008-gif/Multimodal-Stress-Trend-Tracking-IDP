import numpy as np


def analyze_longitudinal_trend(past_adjusted_z: list, today_adjusted_z: float) -> dict:
    """Computes 3-day smoothed trend, rolling regression slope, confidence band, and >1.0z alert."""
    series = list(past_adjusted_z) + [today_adjusted_z]
    window = series[-3:]
    smoothed_z = float(np.mean(window))

    reg_window = series[-5:]
    if len(reg_window) >= 3:
        x = np.arange(len(reg_window))
        slope, intercept = np.polyfit(x, reg_window, 1)
        std_band = float(np.std(reg_window))
        forecast_3d = [round(slope * (len(reg_window) + i) + intercept, 3) for i in range(1, 4)]
    else:
        slope = 0.0
        std_band = 0.25
        forecast_3d = [round(smoothed_z, 3)] * 3

    # Flag sustained multi-day drift (> 1.0z and positive slope)
    drift_alert = 1 if (smoothed_z > 1.0 and slope >= 0.05) else 0

    return {
        "smoothed_trend_z": round(smoothed_z, 3),
        "slope": round(float(slope), 3),
        "std_band": round(std_band, 3),
        "forecast_3d": forecast_3d,
        "drift_alert": drift_alert,
    }