import os
import json
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import FileResponse
import numpy as np

from database import init_db, get_conn
from feature_extractor import extract_acoustic_biomarkers, extract_jaw_biomarkers
from baseline_engine import compute_bayesian_z_scores
from confound_filter import apply_confound_filter
from trend_analytics import analyze_longitudinal_trend
from xai_explainer import generate_shap_explanation
from intervention_engine import select_and_synthesize_intervention, update_feedback_weight

app = FastAPI(title="Multimodal Stress Trend Tracking API")
init_db()
os.makedirs("uploads", exist_ok=True)


@app.post("/api/checkin")
async def process_checkin(
    audio: UploadFile = File(...),
    imu_envelope_json: str = Form("[]"),
    confound_tag: str = Form("None"),
):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM daily_sessions ORDER BY session_id ASC")
    history = [dict(r) for r in cur.fetchall()]
    day_num = len(history) + 1

    wav_path = f"uploads/day_{day_num}.wav"
    with open(wav_path, "wb") as f:
        f.write(await audio.read())

    acoustic = extract_acoustic_biomarkers(wav_path)
    imu_env = json.loads(imu_envelope_json)
    jaw = extract_jaw_biomarkers(imu_env)

    merged_features = {**acoustic, **jaw}
    raw_z = compute_bayesian_z_scores(merged_features, history)
    adj_z = apply_confound_filter(raw_z, confound_tag)

    raw_composite = round(float(np.mean(list(raw_z.values()))), 3)
    adj_composite = round(float(np.mean(list(adj_z.values()))), 3)

    cur.execute("SELECT adjusted_z_score FROM analytics_results ORDER BY session_id ASC")
    past_adj = [r["adjusted_z_score"] for r in cur.fetchall()]
    trend = analyze_longitudinal_trend(past_adj, adj_composite)

    drivers, explanation_text, dominant_mod = generate_shap_explanation(adj_z, trend["drift_alert"])

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        """
        INSERT INTO daily_sessions
        (day_number, timestamp, f0_mean, f0_std, pause_ratio, jitter_local, shimmer_local, clench_count, clench_intensity_g, confound_tag)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            day_num,
            now,
            acoustic["f0_mean"],
            acoustic["f0_std"],
            acoustic["pause_ratio"],
            acoustic["jitter_local"],
            acoustic["shimmer_local"],
            jaw["clench_count"],
            jaw["clench_intensity_g"],
            confound_tag,
        ),
    )
    session_id = cur.lastrowid
    conn.commit()
    conn.close()

    exercise_name, script_text, audio_path = select_and_synthesize_intervention(
        session_id, dominant_mod, explanation_text
    )

    conn = get_conn()
    conn.execute(
        """
        INSERT INTO analytics_results
        (session_id, raw_z_score, adjusted_z_score, smoothed_trend_z, drift_alert, shap_drivers_json, explanation_text, selected_exercise)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            session_id,
            raw_composite,
            adj_composite,
            trend["smoothed_trend_z"],
            trend["drift_alert"],
            json.dumps(drivers),
            explanation_text,
            exercise_name,
        ),
    )
    conn.commit()
    conn.close()

    return {
        "session_id": session_id,
        "day_number": day_num,
        "features": merged_features,
        "raw_z": raw_composite,
        "adjusted_z": adj_composite,
        "trend": trend,
        "shap_drivers": drivers,
        "explanation": explanation_text,
        "exercise": exercise_name,
        "script": script_text,
        "audio_file": audio_path,
    }


@app.post("/api/feedback")
def submit_feedback(session_id: int = Form(...), helpful: bool = Form(...)):
    new_weight = update_feedback_weight(session_id, helpful)
    return {"session_id": session_id, "helpful": helpful, "updated_weight": new_weight}