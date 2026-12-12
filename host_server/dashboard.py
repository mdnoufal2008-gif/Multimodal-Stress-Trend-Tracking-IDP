import json
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from database import init_db, get_conn
from intervention_engine import update_feedback_weight

st.set_page_config(page_title="Multimodal Stress Trend Tracker", layout="wide")
init_db()

st.title("Multimodal Stress Trend Tracking — Explainable Intervention Dashboard")
st.caption("VIT Chennai SCOPE IDP | Acoustic (INMP441) + Biomechanical Jaw Strain (MPU6050) + SHAP XAI")

conn = get_conn()
df = pd.read_sql_query(
    """
    SELECT s.*, a.raw_z_score, a.adjusted_z_score, a.smoothed_trend_z,
           a.drift_alert, a.shap_drivers_json, a.explanation_text,
           a.selected_exercise, a.user_feedback
    FROM daily_sessions s
    JOIN analytics_results a ON s.session_id = a.session_id
    ORDER BY s.day_number ASC
    """,
    conn,
)
weights_df = pd.read_sql_query("SELECT * FROM intervention_weights ORDER BY weight DESC", conn)
conn.close()

if df.empty:
    st.info("No check-ins recorded yet. Run `python hardware_simulator.py` to generate the 14-day validation dataset!")
    st.stop()

latest = df.iloc[-1]

# Top Metrics & Closed-Loop Intervention Banner
c1, c2, c3, c4 = st.columns(4)
c1.metric("Current Day", f"Day {int(latest['day_number'])}")
c2.metric("Confound-Adjusted Z", f"{latest['adjusted_z_score']:+.2f}z")
c3.metric("3-Day Smoothed Trend", f"{latest['smoothed_trend_z']:+.2f}z")
c4.metric("Jaw Clenches Today", f"{int(latest['clench_count'])} ({latest['clench_intensity_g']}g)")

if latest["drift_alert"] == 1:
    st.error(f"ALERT (Sustained Drift > 1.0z): {latest['explanation_text']}")
else:
    st.success(f"STATUS NORMAL: {latest['explanation_text']}")

# Closed-Loop Spoken Intervention & 1-Tap Feedback
st.subheader(f"Recommended Spoken Intervention: {latest['selected_exercise']}")
col_audio, col_fb = st.columns([2, 1])
with col_audio:
    audio_file = f"audio_prompts/session_{int(latest['session_id'])}.mp3"
    try:
        st.audio(audio_file)
    except Exception:
        st.caption("Audio prompt ready on edge speaker.")
with col_fb:
    st.write("Was this intervention helpful?")
    b1, b2 = st.columns(2)
    if b1.button("Helpful (1.2x)"):
        update_feedback_weight(int(latest["session_id"]), True)
        st.rerun()
    if b2.button("Not Helpful (0.7x)"):
        update_feedback_weight(int(latest["session_id"]), False)
        st.rerun()

# Plot 1: Longitudinal Stress Trend with Confound Filtering
st.subheader("1. Longitudinal Stress Trend: Sustained Multi-Day Drift vs. Confound Filtering")
fig_trend = go.Figure()
fig_trend.add_trace(
    go.Scatter(
        x=df["day_number"],
        y=df["raw_z_score"],
        mode="lines+markers",
        name="Raw Deviation (Context Ignored)",
        line=dict(dash="dot", color="gray"),
    )
)
fig_trend.add_trace(
    go.Scatter(
        x=df["day_number"],
        y=df["smoothed_trend_z"],
        mode="lines+markers",
        name="3-Day Smoothed Trend (Confound-Adjusted)",
        line=dict(color="#1f4e78", width=3),
    )
)
fig_trend.add_hline(y=1.0, line_dash="dash", line_color="red", annotation_text="Alert Threshold (z = 1.0)")
st.plotly_chart(fig_trend, use_container_width=True)

# Plot 2: Multimodal Feature Attribution (SHAP-Style Driver Isolation)
col_shap, col_weights = st.columns([2, 1])
with col_shap:
    st.subheader("2. Multimodal Feature Attribution (SHAP-Style Driver Isolation)")
    drivers = json.loads(latest["shap_drivers_json"])
    fig_shap = go.Figure(
        go.Bar(
            x=list(drivers.values()),
            y=list(drivers.keys()),
            orientation="h",
            marker_color=["#6a1b9a" if "IMU" in k else "#1565c0" for k in drivers.keys()],
        )
    )
    fig_shap.update_layout(yaxis=dict(autorange="reversed"), xaxis_title="Adjusted Deviation (z-score)")
    st.plotly_chart(fig_shap, use_container_width=True)

with col_weights:
    st.subheader("3. Adaptive Intervention Ranking")
    st.dataframe(weights_df[["exercise_name", "target_driver", "weight"]], use_container_width=True)