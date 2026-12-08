"""
app.py
AI Resume Analyzer — Streamlit front end.
Upload a resume (PDF/DOCX) + paste a job description, get an ATS-style
match score, skill gap analysis, prioritized suggestions, and an
improved summary — all powered by a local Ollama model.
"""

import json
import streamlit as st
import plotly.graph_objects as go

from resume_parser import extract_resume_text
from ai_analyzer import analyze_resume, get_available_models
from report_generator import generate_docx_report, generate_pdf_report
import db

st.set_page_config(page_title="AI Resume Analyzer", page_icon="📄", layout="wide")
db.init_db()

# ---------- Helpers ----------

def score_gauge(score: int):
    color = "#e74c3c" if score < 50 else "#f39c12" if score < 75 else "#27ae60"
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            number={"suffix": " / 100"},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": color},
                "steps": [
                    {"range": [0, 50], "color": "#fdecea"},
                    {"range": [50, 75], "color": "#fef5e7"},
                    {"range": [75, 100], "color": "#eafaf1"},
                ],
            },
            title={"text": "ATS Match Score"},
        )
    )
    fig.update_layout(height=280, margin=dict(l=20, r=20, t=50, b=10))
    return fig


def render_result(result: dict, key_prefix: str = "default", model_name: str = None, resume_name: str = "resume"):
    if model_name:
        st.caption(f"🧠 Analyzed using: **{model_name}**")

    col1, col2 = st.columns([1, 1.4])

    with col1:
        st.plotly_chart(
            score_gauge(int(result.get("ats_score", 0))),
            use_container_width=True,
            key=f"gauge_{key_prefix}",
        )
        readiness = result.get("interview_readiness", "N/A")
        st.metric("Interview Readiness", readiness)

    with col2:
        skill_col1, skill_col2 = st.columns(2)
        with skill_col1:
            st.markdown("**✅ Matching Skills**")
            for skill in result.get("matching_skills", []):
                st.markdown(f"- {skill}")
        with skill_col2:
            st.markdown("**❌ Missing Skills**")
            for skill in result.get("missing_skills", []):
                st.markdown(f"- {skill}")

    st.divider()

    col3, col4 = st.columns(2)
    with col3:
        st.markdown("### 💪 Strengths")
        for s in result.get("strengths", []):
            st.markdown(f"- {s}")
    with col4:
        st.markdown("### ⚠️ Weaknesses")
        for w in result.get("weaknesses", []):
            st.markdown(f"- {w}")

    st.divider()
    st.markdown("### 🎯 Prioritized Suggestions")
    suggestions = result.get("suggestions", {})
    p_col1, p_col2, p_col3 = st.columns(3)
    with p_col1:
        st.markdown("**High Priority**")
        for item in suggestions.get("high", []):
            st.markdown(f"- {item}")
    with p_col2:
        st.markdown("**Medium**")
        for item in suggestions.get("medium", []):
            st.markdown(f"- {item}")
    with p_col3:
        st.markdown("**Low**")
        for item in suggestions.get("low", []):
            st.markdown(f"- {item}")

    st.divider()
    st.markdown("### ✍️ Suggested Improved Summary")
    st.info(result.get("rewritten_summary", ""))

    st.divider()
    st.markdown("### 📥 Export Report")
    base_name = resume_name.rsplit(".", 1)[0] if "." in resume_name else resume_name
    dl_col1, dl_col2 = st.columns(2)
    with dl_col1:
        docx_bytes = generate_docx_report(result, resume_name)
        st.download_button(
            "⬇️ Download as Word (.docx)",
            data=docx_bytes,
            file_name=f"{base_name}_analysis.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key=f"docx_dl_{key_prefix}",
            use_container_width=True,
        )
    with dl_col2:
        pdf_bytes = generate_pdf_report(result, resume_name)
        st.download_button(
            "⬇️ Download as PDF",
            data=pdf_bytes,
            file_name=f"{base_name}_analysis.pdf",
            mime="application/pdf",
            key=f"pdf_dl_{key_prefix}",
            use_container_width=True,
        )


# ---------- Sidebar: model selection + history ----------

with st.sidebar:
    st.header("⚙️ Settings")

    PREFERRED_MODEL = "qwen2.5:7b"

    available_models = get_available_models()
    if available_models:
        # Seed session_state only once, so the user's selection is the
        # source of truth on every rerun — the widget's own `key` keeps
        # it stable even if available_models' order/length shifts
        # between calls (e.g. transient Ollama API hiccups).
        if "model_select" not in st.session_state:
            st.session_state["model_select"] = (
                PREFERRED_MODEL if PREFERRED_MODEL in available_models else available_models[0]
            )
        elif st.session_state["model_select"] not in available_models:
            # Previously selected model no longer in the list (e.g. Ollama
            # restarted with fewer models pulled) — fall back gracefully.
            st.session_state["model_select"] = available_models[0]

        model = st.selectbox("Ollama model", available_models, key="model_select")
    else:
        st.warning("Couldn't reach Ollama. Is it running (`ollama serve`)?")
        model = st.text_input("Model name", value=PREFERRED_MODEL, key="model_text_input")

    st.divider()
    st.header("🕘 History")
    history_rows = db.get_history()
    if not history_rows:
        st.caption("No past analyses yet.")
    else:
        for row in history_rows:
            label = f"{row['resume_name'] or 'resume'} — {row['ats_score']}/100"
            if st.button(label, key=f"hist_{row['id']}", use_container_width=True):
                st.session_state["loaded_result"] = json.loads(row["result_json"])
                st.session_state["loaded_label"] = label
                st.session_state["loaded_model"] = row["model"]
                st.session_state["loaded_resume_name"] = row["resume_name"] or "resume"

# ---------- Main ----------

st.title("📄 AI Resume Analyzer")
st.caption("Upload your resume and a job description to get an ATS-style match score and improvement suggestions — powered by your local Ollama model.")

tab_analyze, tab_history_view = st.tabs(["🔍 Analyze", "📂 Loaded History"])

with tab_analyze:
    upload_col, jd_col = st.columns(2)

    with upload_col:
        uploaded_resume = st.file_uploader("Upload Resume (PDF or DOCX)", type=["pdf", "docx"])

    with jd_col:
        job_description = st.text_area("Paste Job Description", height=220, placeholder="Paste the job posting here...")

    analyze_clicked = st.button("🚀 Analyze Resume", type="primary", use_container_width=False)

    if analyze_clicked:
        if not uploaded_resume:
            st.error("Please upload a resume first.")
        elif not job_description.strip():
            st.error("Please paste a job description first.")
        else:
            try:
                with st.spinner("Extracting resume text..."):
                    resume_text = extract_resume_text(uploaded_resume)

                with st.spinner(f"Analyzing with {model}... this can take a minute."):
                    result = analyze_resume(resume_text, job_description, model)

                db.save_analysis(uploaded_resume.name, job_description, model, result)
                st.session_state["loaded_result"] = result
                st.session_state["loaded_label"] = f"{uploaded_resume.name} — {result.get('ats_score')}/100"
                st.session_state["loaded_model"] = model
                st.session_state["loaded_resume_name"] = uploaded_resume.name
                st.success("Analysis complete!")

            except ValueError as e:
                st.error(str(e))
            except RuntimeError as e:
                st.error(str(e))
            except Exception as e:
                st.error(f"Unexpected error: {e}")

    if "loaded_result" in st.session_state:
        st.divider()
        render_result(
            st.session_state["loaded_result"],
            key_prefix="analyze_tab",
            model_name=st.session_state.get("loaded_model"),
            resume_name=st.session_state.get("loaded_resume_name", "resume"),
        )

with tab_history_view:
    if "loaded_result" in st.session_state:
        st.subheader(st.session_state.get("loaded_label", "Loaded analysis"))
        render_result(
            st.session_state["loaded_result"],
            key_prefix="history_tab",
            model_name=st.session_state.get("loaded_model"),
            resume_name=st.session_state.get("loaded_resume_name", "resume"),
        )
    else:
        st.caption("Select a past analysis from the sidebar to view it here.")
