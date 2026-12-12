import os
from gtts import gTTS
from database import get_conn

AUDIO_DIR = "audio_prompts"
os.makedirs(AUDIO_DIR, exist_ok=True)


def select_and_synthesize_intervention(session_id: int, dominant_modality: str, explanation_text: str) -> tuple:
    """Selects highest-weighted intervention for dominant driver and synthesizes MP3/WAV audio."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM intervention_weights ORDER BY weight DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()

    # Prefer exercise matching dominant modality (jaw vs voice), weighted by adaptive feedback
    scored = []
    for r in rows:
        bonus = 1.25 if r["target_driver"] == dominant_modality else 1.0
        scored.append((r["weight"] * bonus, r))
    scored.sort(key=lambda x: x[0], reverse=True)
    chosen = scored[0][1]

    full_script = f"{explanation_text} {chosen['script_text']}"
    audio_path = os.path.join(AUDIO_DIR, f"session_{session_id}.mp3")
    try:
        tts = gTTS(text=full_script, lang="en")
        tts.save(audio_path)
    except Exception:
        audio_path = ""

    return chosen["exercise_name"], full_script, audio_path


def update_feedback_weight(session_id: int, helpful: bool) -> float:
    """Applies closed-loop reweighting: 1.2x if Helpful, 0.7x if Not Helpful."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT selected_exercise FROM analytics_results WHERE session_id = ?", (session_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return 1.0

    ex_name = row["selected_exercise"]
    multiplier = 1.2 if helpful else 0.7
    label = "Helpful" if helpful else "Not_Helpful"

    cur.execute("UPDATE intervention_weights SET weight = ROUND(weight * ?, 3) WHERE exercise_name = ?", (multiplier, ex_name))
    cur.execute("UPDATE analytics_results SET user_feedback = ? WHERE session_id = ?", (label, session_id))
    cur.execute("SELECT weight FROM intervention_weights WHERE exercise_name = ?", (ex_name,))
    new_w = cur.fetchone()["weight"]
    conn.commit()
    conn.close()
    return new_w