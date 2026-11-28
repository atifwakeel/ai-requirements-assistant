"""
AI Requirements Assistant — Level 2 app
----------------------------------------
What this file does, in four steps (same flow you did by hand in Level 1):

  1. INPUT    — a BA pastes a transcript or uploads a .txt file
  2. SEND     — we load prompt_v04.txt, attach the transcript, call the
                Gemini API, and ask for the answer as strict JSON
  3. DISPLAY  — we unpack the JSON into editable on-screen fields
  4. EXPORT   — the edited result downloads as JSON or Markdown

You never need to edit this file to use the app. The only line you might
ever change is MODEL_NAME below.
"""

import json
import time
from pathlib import Path

import streamlit as st
from google import genai

# The Gemini model the app calls. Free-tier friendly.
# If Google renames things one day, this is the single line to update.
MODEL_NAME = "gemini-3.8-flash"

# The prompt file must sit in the same folder as this app.
PROMPT_PATH = Path(__file__).parent / "prompt_v04.txt"

STATUS_OPTIONS = ["Ready", "Blocked", "Needs clarification"]


# ---------------------------------------------------------------------------
# STEP 2 — talking to the AI
# ---------------------------------------------------------------------------
def analyze(transcript: str, api_key: str) -> dict:
    """Send prompt + transcript to Gemini and return the parsed JSON.

    Resilience rule (learned from a live 503 incident): the free tier
    sometimes answers "503 UNAVAILABLE — high demand". That is temporary,
    so we retry automatically — 3 attempts, waiting 20s then 45s between
    them. Every other error (bad key, missing model) fails immediately:
    retrying those would just waste the user's time.
    """
    prompt = PROMPT_PATH.read_text(encoding="utf-8")
    client = genai.Client(api_key=api_key)

    last_error = None
    for wait_seconds in (0, 20, 45):          # 3 attempts total
        if wait_seconds:
            time.sleep(wait_seconds)          # pause before retrying
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt + "\n\n=== TRANSCRIPT ===\n" + transcript,
                # This one setting is "structured output": the model is told
                # its reply must be valid JSON, not prose. That's what lets
                # the app edit field-by-field instead of showing a wall of text.
                config={"response_mime_type": "application/json"},
            )
            return json.loads(response.text)
        except json.JSONDecodeError:
            raise                             # broken JSON is not an overload
        except Exception as e:
            last_error = e
            if "503" not in str(e) and "UNAVAILABLE" not in str(e):
                raise                         # only retry temporary overloads

    raise RuntimeError(
        "Gemini is overloaded and 3 automatic retries didn't get through. "
        "Give it a few minutes and click Analyze again."
    ) from last_error


# ---------------------------------------------------------------------------
# EXPORT HELPERS — pure functions (data in -> text out), easy to test
# ---------------------------------------------------------------------------
def to_json(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)


def to_markdown(data: dict) -> str:
    """Rebuild the familiar Level-1 markdown layout from the edited data."""
    lines = ["# Requirements Analysis", ""]
    lines.append("## 1. Context Summary")
    lines += [f"- {b}" for b in data["context_summary"]]
    lines.append("\n## 2. User Stories")
    for s in data["user_stories"]:
        lines.append(f"**{s['id']}** {s['story']}")
        lines.append(f"- Source: \"{s['source_quote']}\"")
        lines.append(f"- Owner: {s['owner']} | Status: {s['status']}\n")
    lines.append("## 3. Acceptance Criteria")
    for ac in data["acceptance_criteria"]:
        lines.append(f"**{ac['story_id']}**")
        lines += [f"- {c}" for c in ac["criteria"]]
    lines.append("\n## 4. Business Rules & Constraints")
    lines += [f"- {r}" for r in data["business_rules"]]
    lines.append("\n## 5. Edge Cases")
    for e in data["edge_cases"]:
        lines.append(f"- [{e['tag']}] {e['description']}")
    lines.append("\n## 6. Open Questions")
    for q in data["open_questions"]:
        label = "BLOCKING" if q["blocking"] else "non-blocking"
        lines.append(f"- **{q['id']} ({label})** {q['question']}")
        lines.append(f"  - Quote: \"{q['quote']}\" — {q['speaker']}")
        lines.append(f"  - Follow-up: {q['follow_up']}")
    lines.append("\n## 7. Assumptions & Risks")
    for a in data["assumptions"]:
        lines.append(f"- ({a['level']}) {a['assumption']}")
        lines.append(f"  - Risk if wrong: {a['risk_if_wrong']}")
    lines.append("\n## 8. Out of Scope")
    lines += [f"- {o}" for o in data["out_of_scope"]]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# PAGE LAYOUT
# ---------------------------------------------------------------------------
st.set_page_config(page_title="AI Requirements Assistant", layout="wide")
st.title("AI Requirements Assistant")
st.caption("Paste a messy stakeholder transcript → get structured BA artifacts → edit → export.")

# --- API key: Streamlit Cloud secret first, manual entry as backup ---------
try:
    default_key = st.secrets["GEMINI_API_KEY"]
except Exception:
    default_key = ""

with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Gemini API key",
        value=default_key,
        type="password",
        help="Free key from aistudio.google.com. On Streamlit Cloud this is stored safely in Secrets instead.",
    )
    st.markdown("---")
    st.caption("Prompt version: v0.4 · Model: " + MODEL_NAME)

# --- STEP 1: input -----------------------------------------------------------
uploaded = st.file_uploader("Upload a transcript (.txt / .md)", type=["txt", "md"])
pasted = st.text_area("...or paste the transcript here", height=200)

transcript = ""
if uploaded is not None:
    transcript = uploaded.read().decode("utf-8")
elif pasted.strip():
    transcript = pasted.strip()

# --- STEP 2: run the analysis -------------------------------------------------
if st.button("Analyze transcript", type="primary", disabled=not transcript):
    if not api_key:
        st.error("Add your Gemini API key in the sidebar first (free at aistudio.google.com).")
        st.stop()
    with st.spinner("Analyzing... (10–30 seconds; auto-retries up to 2× if Gemini is busy)"):
        try:
            result = analyze(transcript, api_key)
            st.session_state["result"] = result
        except json.JSONDecodeError:
            st.error("The AI reply wasn't valid JSON. Click Analyze once more — if it repeats, tell your coach.")
            st.stop()
        except Exception as e:
            st.error(f"Something went wrong calling the API: {e}")
            st.stop()

# --- STEP 3: editable display -------------------------------------------------
# Everything below reads from st.session_state, so your edits survive reruns.
if "result" in st.session_state:
    data = st.session_state["result"]
    st.success("Analysis complete — every field below is editable before export.")

    st.subheader("1 · Context Summary")
    for i, bullet in enumerate(data["context_summary"]):
        data["context_summary"][i] = st.text_input(f"Bullet {i+1}", value=bullet, key=f"cs_{i}")

    st.subheader("2 · User Stories")
    for i, s in enumerate(data["user_stories"]):
        with st.expander(f"{s['id']} — {s['story'][:70]}...", expanded=False):
            s["story"] = st.text_area("Story", s["story"], key=f"st_{i}")
            s["source_quote"] = st.text_area("Source quote", s["source_quote"], key=f"sq_{i}")
            s["owner"] = st.text_input("Owner/POC", s["owner"], key=f"ow_{i}")
            current = s["status"] if s["status"] in STATUS_OPTIONS else STATUS_OPTIONS[2]
            s["status"] = st.selectbox("Status", STATUS_OPTIONS, index=STATUS_OPTIONS.index(current), key=f"ss_{i}")

    st.subheader("3 · Acceptance Criteria")
    for i, ac in enumerate(data["acceptance_criteria"]):
        joined = "\n".join(ac["criteria"])
        edited = st.text_area(f"{ac['story_id']} — one criterion per line", joined, key=f"ac_{i}", height=120)
        ac["criteria"] = [line for line in edited.splitlines() if line.strip()]

    st.subheader("4 · Business Rules & Constraints")
    edited = st.text_area("One rule per line", "\n".join(data["business_rules"]), key="br", height=140)
    data["business_rules"] = [line for line in edited.splitlines() if line.strip()]

    st.subheader("5 · Edge Cases")
    for i, e in enumerate(data["edge_cases"]):
        col1, col2 = st.columns([1, 5])
        e["tag"] = col1.selectbox("Tag", ["stated", "inferred"],
                                  index=0 if e["tag"] == "stated" else 1, key=f"et_{i}")
        e["description"] = col2.text_input("Edge case", e["description"], key=f"ed_{i}")

    st.subheader("6 · Open Questions")
    for i, q in enumerate(data["open_questions"]):
        with st.expander(f"{q['id']} — {q['question'][:70]}...", expanded=False):
            q["question"] = st.text_area("Question", q["question"], key=f"q_{i}")
            q["quote"] = st.text_area("Source quote", q["quote"], key=f"qq_{i}")
            q["speaker"] = st.text_input("Speaker", q["speaker"], key=f"qs_{i}")
            q["blocking"] = st.checkbox("Blocking", value=q["blocking"], key=f"qb_{i}")
            q["follow_up"] = st.text_area("Follow-up action", q["follow_up"], key=f"qf_{i}")

    st.subheader("7 · Assumptions & Risks")
    for i, a in enumerate(data["assumptions"]):
        with st.expander(f"({a['level']}) {a['assumption'][:70]}...", expanded=False):
            a["assumption"] = st.text_area("Assumption", a["assumption"], key=f"as_{i}")
            a["level"] = st.selectbox("Level", ["Assumable", "Minor"],
                                      index=0 if a["level"] == "Assumable" else 1, key=f"al_{i}")
            a["risk_if_wrong"] = st.text_area("Risk if wrong", a["risk_if_wrong"], key=f"ar_{i}")

    st.subheader("8 · Out of Scope")
    edited = st.text_area("One item per line", "\n".join(data["out_of_scope"]), key="oos", height=100)
    data["out_of_scope"] = [line for line in edited.splitlines() if line.strip()]

    with st.expander("View the raw JSON the AI returned (the structured output itself)"):
        st.json(data)

    # --- STEP 4: export -------------------------------------------------------
    st.markdown("---")
    col1, col2 = st.columns(2)
    col1.download_button("Download JSON", to_json(data),
                         file_name="requirements.json", mime="application/json")
    col2.download_button("Download Markdown", to_markdown(data),
                         file_name="requirements.md", mime="text/markdown")
