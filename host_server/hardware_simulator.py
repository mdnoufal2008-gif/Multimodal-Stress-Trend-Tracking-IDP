import json
import numpy as np
import soundfile as sf
import requests

API_URL = "http://127.0.0.1:8000/api/checkin"


def make_synthetic_wav(filename: str, f0_hz: float, jitter_amp: float, pause_frac: float):
    sr = 16000
    dur = 6.0
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    freq_mod = f0_hz * (1.0 + jitter_amp * np.sin(2 * np.pi * 17 * t))
    voice = 0.3 * np.sin(2 * np.pi * freq_mod * t) + 0.1 * np.sin(4 * np.pi * freq_mod * t)

    # Inject speech pauses
    speech_end = int(len(voice) * (1.0 - pause_frac))
    voice[speech_end:] = 0.0005 * np.random.randn(len(voice) - speech_end)
    sf.write(filename, voice.astype(np.float32), sr)


def make_imu_envelope(clenches: int):
    env = 0.015 + 0.003 * np.random.randn(6000)  # 60s @ 100Hz
    positions = np.linspace(500, 5200, clenches, dtype=int) if clenches > 0 else []
    for p in positions:
        env[p : p + 40] = 0.20
    return np.clip(env, 0.0, 0.3).tolist()


# 14-day schedule matching your presentation validation plot (Sick on Day 4, Caffeine on Day 10, Drift Days 11-14)
SCHEDULE = [
    (150, 0.005, 0.20, 1, "None"),
    (152, 0.005, 0.18, 0, "None"),
    (155, 0.008, 0.23, 1, "None"),
    (195, 0.035, 0.42, 1, "Illness"),     # Day 4 spike -> Discounted!
    (151, 0.006, 0.21, 1, "None"),
    (153, 0.006, 0.20, 1, "None"),
    (158, 0.010, 0.25, 2, "None"),
    (160, 0.012, 0.27, 2, "None"),
    (163, 0.014, 0.29, 2, "None"),
    (198, 0.032, 0.40, 2, "Caffeine"),    # Day 10 spike -> Discounted!
    (168, 0.018, 0.33, 4, "None"),
    (174, 0.022, 0.38, 5, "None"),
    (178, 0.025, 0.41, 6, "None"),        # Day 13 -> Sustained Drift ALERT!
    (180, 0.028, 0.44, 6, "None"),
]

if __name__ == "__main__":
    for idx, (f0, jit, pause, clench, conf) in enumerate(SCHEDULE, start=1):
        wav = f"/tmp/sim_day_{idx}.wav"
        make_synthetic_wav(wav, f0, jit, pause)
        imu = make_imu_envelope(clench)
        with open(wav, "rb") as f:
            resp = requests.post(
                API_URL,
                files={"audio": (f"day_{idx}.wav", f, "audio/wav")},
                data={"imu_envelope_json": json.dumps(imu), "confound_tag": conf},
            )
        res = resp.json()
        print(f"Day {idx:2d} [{conf:8s}] -> RawZ={res['raw_z']:+.2f} | AdjZ={res['adjusted_z']:+.2f} | Alert={res['trend']['drift_alert']}")