import numpy as np
import librosa
import parselmouth
from parselmouth.praat import call
from scipy.signal import butter, filtfilt, find_peaks


def extract_acoustic_biomarkers(wav_path: str) -> dict:
    """Extracts F0 mean, F0 std, jitter, shimmer, and pause duration ratio from 16kHz WAV."""
    sound = parselmouth.Sound(wav_path)
    pitch = sound.to_pitch(time_step=0.01, pitch_floor=75.0, pitch_ceiling=500.0)
    f0_values = pitch.selected_array["frequency"]
    voiced_f0 = f0_values[f0_values > 0]

    f0_mean = float(np.mean(voiced_f0)) if len(voiced_f0) > 0 else 150.0
    f0_std = float(np.std(voiced_f0)) if len(voiced_f0) > 0 else 20.0

    point_process = call(sound, "To PointProcess (periodic, cc)", 75.0, 500.0)
    try:
        jitter_local = float(call(point_process, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3))
    except Exception:
        jitter_local = 0.012

    try:
        shimmer_local = float(
            call([sound, point_process], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6)
        )
    except Exception:
        shimmer_local = 0.045

    y, sr = librosa.load(wav_path, sr=16000)
    total_dur = len(y) / sr if len(y) > 0 else 1.0
    non_silent = librosa.effects.split(y, top_db=28)
    speech_samples = sum(end - start for start, end in non_silent)
    pause_ratio = float(max(0.0, 1.0 - (speech_samples / max(1, len(y)))))

    return {
        "f0_mean": round(f0_mean, 2),
        "f0_std": round(f0_std, 2),
        "pause_ratio": round(pause_ratio, 4),
        "jitter_local": round(jitter_local, 5),
        "shimmer_local": round(shimmer_local, 5),
    }


def extract_jaw_biomarkers(accel_envelope_g: list, fs: float = 100.0) -> dict:
    """Detects jaw clenches (>0.05g threshold) and average peak intensity from MPU6050 vibration envelope."""
    sig = np.array(accel_envelope_g, dtype=float)
    if len(sig) < 10:
        return {"clench_count": 0, "clench_intensity_g": 0.0}

    peaks, props = find_peaks(sig, height=0.05, distance=int(fs * 1.5))
    clench_count = int(len(peaks))
    avg_intensity = float(np.mean(props["peak_heights"])) if clench_count > 0 else 0.0

    return {
        "clench_count": clench_count,
        "clench_intensity_g": round(avg_intensity, 3),
    }