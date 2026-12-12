import sqlite3
import json
from datetime import datetime

DB_PATH = "stress_tracker.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS daily_sessions (
            session_id INTEGER PRIMARY KEY AUTOINCREMENT,
            day_number INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            f0_mean REAL NOT NULL,
            f0_std REAL NOT NULL,
            pause_ratio REAL NOT NULL,
            jitter_local REAL NOT NULL,
            shimmer_local REAL NOT NULL,
            clench_count INTEGER NOT NULL,
            clench_intensity_g REAL NOT NULL,
            confound_tag TEXT DEFAULT 'None'
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS analytics_results (
            session_id INTEGER PRIMARY KEY,
            raw_z_score REAL NOT NULL,
            adjusted_z_score REAL NOT NULL,
            smoothed_trend_z REAL NOT NULL,
            drift_alert INTEGER NOT NULL,
            shap_drivers_json TEXT NOT NULL,
            explanation_text TEXT NOT NULL,
            selected_exercise TEXT NOT NULL,
            user_feedback TEXT DEFAULT 'Pending',
            FOREIGN KEY (session_id) REFERENCES daily_sessions(session_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS intervention_weights (
            exercise_name TEXT PRIMARY KEY,
            target_driver TEXT NOT NULL,
            weight REAL NOT NULL,
            script_text TEXT NOT NULL
        )
    """)

    # Seed default closed-loop spoken interventions if empty
    cur.execute("SELECT COUNT(*) FROM intervention_weights")
    if cur.fetchone()[0] == 0:
        defaults = [
            (
                "Progressive Jaw Release",
                "jaw",
                1.0,
                "I noticed elevated jaw tension over the past few days. Let's do a 30-second jaw release: drop your shoulders, let your tongue rest on the floor of your mouth, and gently unclench your teeth while breathing slowly.",
            ),
            (
                "Box Breathing (4-4-4-4)",
                "voice",
                1.0,
                "Your vocal pause ratio and pitch variability show sustained strain. Let's practice Box Breathing: inhale for 4 seconds, hold for 4 seconds, exhale for 4 seconds, and hold for 4 seconds.",
            ),
            (
                "Physiological Sigh (Double Inhale)",
                "general",
                1.0,
                "Sustained multi-day stress drift detected. Take two quick inhales through your nose to expand your lungs, followed by one long, slow exhale through your mouth.",
            ),
        ]
        cur.executemany(
            "INSERT INTO intervention_weights (exercise_name, target_driver, weight, script_text) VALUES (?, ?, ?, ?)",
            defaults,
        )

    conn.commit()
    conn.close()