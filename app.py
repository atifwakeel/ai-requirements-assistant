"""
AI Requirements Assistant — Level 3 app (v3.0, traceability)
-------------------------------------------------------------
Same four-step engine as before:

  1. INPUT    — a BA pastes a transcript, uploads a file, or clicks
                "Load sample" to try the tool instantly
  2. SEND     — we number the transcript's lines, load prompt_v05.txt,
                call the Gemini API, and ask for strict JSON
  3. VERIFY   — NEW IN LEVEL 3: pure-Python check that every quoted
                source actually exists at the cited line numbers
                (this catches hallucinated quotes automatically)
  4. DISPLAY  — results render as cards in 6 tabs, each with a
                Verified / Mis-cited / Unverified chip and a
                line-referenced source panel
  5. EXPORT   — the result downloads as JSON or Markdown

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

# These files must sit in the same folder as this app.
PROMPT_PATH = Path(__file__).parent / "prompt_v051.txt"
SAMPLE_PATH = Path(__file__).parent / "sample_transcript.txt"

STATUS_OPTIONS = ["Ready", "Blocked", "Needs clarification"]


# ---------------------------------------------------------------------------
# STEP 2 — talking to the AI
# ---------------------------------------------------------------------------
def number_lines(transcript: str) -> str:
    """Prepend line numbers so the AI can cite its sources.

    'Farah: Fraud is urgent...' becomes 'L012: Farah: Fraud is urgent...'.
    The AI is told (prompt v0.5) to return those numbers as source_lines —
    that's what makes verification possible afterwards.
    """
    return "\n".join(
        f"L{i+1:03d}: {line}" for i, line in enumerate(transcript.splitlines())
    )


def analyze(transcript: str, api_key: str) -> dict:
    """Send prompt + line-numbered transcript to Gemini; return parsed JSON.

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
                contents=prompt + "\n\n=== TRANSCRIPT ===\n" + number_lines(transcript),
                # This one setting is "structured output": the model is told
                # its reply must be valid JSON, not prose.
                config={"response_mime_type": "application/json"},
            )
            return json.loads(response.text)
        except json.JSONDecodeError:
            raise                             # broken JSON is not an overload
        except Exception as e:
            last_error = e
            msg = str(e)
            # 429 = daily quota exhausted. NOT temporary (unlike 503), so
            # never retry it — and never show users the raw API dump.
            # (v3.0.2, learned live when the free tier hit its 20/day cap.)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                raise RuntimeError(
                    "Daily free AI quota is used up (Google allows ~20 free "
                    "requests per day). It resets within a few hours — try "
                    "again later or tomorrow. Demo tip: run Load sample after "
                    "the reset, or share outputs exported from earlier runs."
                ) from e
            if "503" not in msg and "UNAVAILABLE" not in msg:
                raise                         # only retry temporary overloads

    raise RuntimeError(
        "Gemini is overloaded and 3 automatic retries didn't get through. "
        "Give it a few minutes and click Analyze again."
    ) from last_error


# ---------------------------------------------------------------------------
# STEP 3 — VERIFICATION (Level 3): does each quote exist at its cited lines?
# Pure Python, no AI involved — which is exactly why it's trustworthy.
# Product-owner decision (signed off): "normalized match" — case,
# whitespace and punctuation are ignored before comparing.
# ---------------------------------------------------------------------------
def normalize(text: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace — so a harmless
    reformat ('fast. Snappy.') doesn't flag as a fake quote."""
    return " ".join("".join(c.lower() if c.isalnum() else " " for c in text).split())


def check_citation(quote: str, cited_lines: list, transcript_lines: list) -> str:
    """Classify one artifact's citation. Three possible verdicts:

      'verified'   — quote found in the cited lines (all good)
      'miscited'   — quote exists in the transcript, but NOT at the cited
                     lines (the AI pointed at the wrong place — drift)
      'unverified' — quote not found anywhere in the transcript
                     (likely invented — hallucination alarm)
    """
    nq = normalize(quote or "")
    if not nq:
        return "unverified"
    valid = [i for i in (cited_lines or []) if isinstance(i, int) and 1 <= i <= len(transcript_lines)]
    cited_text = normalize(" ".join(transcript_lines[i - 1] for i in valid))
    if nq in cited_text:
        return "verified"
    if nq in normalize("\n".join(transcript_lines)):
        return "miscited"
    return "unverified"


def verify_all(data: dict, transcript_lines: list) -> dict:
    """Run check_citation over every story and open question.
    Returns {item_id: verdict}, e.g. {'US-1': 'verified', 'Q1': 'miscited'}."""
    verdicts = {}
    for s in data.get("user_stories", []):
        verdicts[s.get("id", "?")] = check_citation(
            s.get("source_quote", ""), s.get("source_lines", []), transcript_lines)
    for q in data.get("open_questions", []):
        verdicts[q.get("id", "?")] = check_citation(
            q.get("quote", ""), q.get("source_lines", []), transcript_lines)
    return verdicts


# ---------------------------------------------------------------------------
# EXPORT HELPERS — pure functions (data in -> text out), unchanged from v1
# ---------------------------------------------------------------------------
def to_json(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)


def to_markdown(data: dict) -> str:
    """Rebuild the familiar Level-1 markdown layout from the data."""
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
# DESIGN SYSTEM — badges & cards
# Streamlit can't do Stitch-level visuals, so we inject a small CSS sheet
# and render colored "chips" as styled HTML spans. Colors mirror the Stitch
# design: green = ready, red = blocked/blocker, amber = needs clarification.
# ---------------------------------------------------------------------------
CSS = """
<style>
/* Solid saturated chips with white text — identifiable on ANY background.
   (v2.1 fix: the first version used pale backgrounds + dark text, which
   washed out in dark mode. Accessibility defect found in UAT by the PO.) */
.badge {padding: 2px 10px; border-radius: 12px; font-size: 12px;
        font-weight: 700; color: #ffffff; display: inline-block;
        white-space: nowrap;}
.badge-ready    {background: #1e7e34;}
.badge-blocked  {background: #c5221f;}
.badge-clarify  {background: #b06000;}
.badge-blocker  {background: #c5221f;}
.badge-normal   {background: #5f6368;}
.tag-stated     {background: #1a56db;}
.tag-inferred   {background: #7e22ce;}
.level-chip     {background: #1a56db;}
.chip-id        {background: #5f6368; font-family: monospace;}
/* Deep indigo quotes: darker for contrast, and a distinct hue so source
   quotes can't be confused with the black user-story text around them.
   (v2.2 fix from PO feedback: gray-on-white quotes were unreadable.) */
blockquote {margin: 4px 0; padding-left: 10px;
            border-left: 3px solid #6366f1;
            color: #3730a3; font-style: italic;}
</style>
"""


def badge(text: str, css_class: str) -> str:
    """One colored chip, e.g. badge('Ready', 'badge-ready')."""
    return f'<span class="badge {css_class}">{text}</span>'


def status_badge(status: str) -> str:
    """Map a story status to its chip color."""
    mapping = {
        "Ready": "badge-ready",
        "Blocked": "badge-blocked",
        "Needs clarification": "badge-clarify",
    }
    return badge(status, mapping.get(status, "badge-normal"))


# ---------------------------------------------------------------------------
# PAGE SETUP
# ---------------------------------------------------------------------------
st.set_page_config(page_title="AI Requirements Assistant", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)   # inject the badge styles once

st.title("AI Requirements Assistant")
st.caption("Paste a messy stakeholder transcript → get structured BA artifacts → review → export.")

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
    # Edit mode: cards are for reviewing; editing uses the classic fields.
    edit_mode = st.toggle("Edit mode", value=False,
                          help="Switch from card view to editable fields. Your edits are what gets exported.")
    st.markdown("---")
    st.caption(f"Prompt version: v0.5.1 (no-splice) · Model: {MODEL_NAME}")
    st.caption("Design: Tier 1 (Stitch reference, adapted to Streamlit)")


# ---------------------------------------------------------------------------
# STEP 1 + 2 — left column: input, word counter, sample loader, Analyze
# ---------------------------------------------------------------------------
left, right = st.columns([1, 2], gap="large")

# Session state needs a home for the pasted text BEFORE any widget uses it,
# so the "Load sample" and "Clear" buttons can set it safely.
if "pasted_text" not in st.session_state:
    st.session_state["pasted_text"] = ""


def load_sample():
    """Demo mode: fill the box with the safe synthetic sample transcript.

    SAFETY RULE (coach's): this must NEVER load T1/T2/T3 — the trap
    transcripts. Publishing a planted trap would contaminate the test set.
    """
    st.session_state["pasted_text"] = SAMPLE_PATH.read_text(encoding="utf-8")


def clear_input():
    """Anti-contamination rule learned from the T2 incident: stale text in
    the box once mixed two transcripts into one garbage output. Clear wipes
    it. Cheap button, prevents an expensive failure."""
    st.session_state["pasted_text"] = ""


with left:
    st.subheader("Stakeholder Transcript")

    uploaded = st.file_uploader(
        "Upload a transcript (.txt / .md)",
        type=["txt", "md"],
        label_visibility="collapsed",
    )
    st.caption("…or paste below")
    st.text_area(
        "Paste the transcript here",
        key="pasted_text",
        height=380,
        label_visibility="collapsed",
        placeholder="Paste the raw stakeholder transcript, notes, or email thread here…",
    )

    # Upload wins over paste if both exist — explicit, no silent merging.
    transcript = ""
    if uploaded is not None:
        transcript = uploaded.read().decode("utf-8")
    elif st.session_state["pasted_text"].strip():
        transcript = st.session_state["pasted_text"].strip()

    # Word counter: a small signal that the app "sees" the input.
    st.caption(f"📝 {len(transcript.split())} words")

    btn_cols = st.columns(3)
    btn_cols[0].button(
        "Load sample",
        on_click=load_sample,
        help="Fills the box with a safe synthetic transcript — perfect for demos.",
    )
    btn_cols[1].button("Clear input", on_click=clear_input)
    analyze_clicked = btn_cols[2].button(
        "Analyze",
        type="primary",
        disabled=not transcript,
    )

    if analyze_clicked:
        if not api_key:
            st.error("Add your Gemini API key in the sidebar first (free at aistudio.google.com).")
            st.stop()
        with st.spinner("Analyzing… (10–30 seconds; auto-retries up to 2× if Gemini is busy)"):
            try:
                st.session_state["result"] = analyze(transcript, api_key)
                # Keep the raw lines — the verifier needs them to check
                # every citation the AI claims.
                st.session_state["transcript_lines"] = transcript.splitlines()
            except json.JSONDecodeError:
                st.error("The AI reply wasn't valid JSON. Click Analyze once more — if it repeats, tell your coach.")
                st.stop()
            except Exception as e:
                st.error(f"Something went wrong calling the API: {e}")
                st.stop()


# ---------------------------------------------------------------------------
# STEP 3 — right column: the 6 tabs of artifacts
# ---------------------------------------------------------------------------
VERDICT_CHIP = {   # verification verdict -> (label, badge css class)
    "verified":   ("Verified", "badge-ready"),
    "miscited":   ("Mis-cited", "badge-clarify"),
    "unverified": ("Unverified", "badge-blocked"),
}


def source_panel(item: dict, quote_key: str, transcript_lines: list, verdict: str):
    """Expandable panel showing the exact transcript lines an item cites —
    the visible half of traceability (the verifier chip is the other half)."""
    cited = [i for i in (item.get("source_lines") or [])
             if isinstance(i, int) and 1 <= i <= len(transcript_lines)]
    if not cited:
        if verdict != "verified":
            st.caption("⚠️ No valid source lines were cited for this item.")
        return
    label = f"Source: line{'s' if len(cited) > 1 else ''} " + ", ".join(f"L{i:03d}" for i in cited)
    with st.expander(label):
        for i in cited:
            st.markdown(f"`L{i:03d}` {transcript_lines[i - 1]}")


def show_story_card(s: dict, data: dict, transcript_lines: list, verdict: str):
    """One user story as a card: status badge, verification chip, story,
    source quote, owner, line-referenced source panel, acceptance criteria."""
    status_class = {
        "Ready": "badge-ready",
        "Blocked": "badge-blocked",
        "Needs clarification": "badge-clarify",
    }.get(s["status"], "badge-normal")
    vlabel, vclass = VERDICT_CHIP[verdict]

    st.markdown(
        f'<span class="badge chip-id">{s["id"]}</span> '
        f'<span class="badge {status_class}">{s["status"]}</span> '
        f'<span class="badge {vclass}">{vlabel}</span>',
        unsafe_allow_html=True,
    )
    st.markdown(f"**{s['story']}**")
    st.markdown(f"> “{s['source_quote']}”", unsafe_allow_html=True)
    st.caption(f"Owner: {s['owner']}")
    source_panel(s, "source_quote", transcript_lines, verdict)

    # Acceptance criteria live with their story (design decision: ACs fold
    # into story cards instead of being a separate tab).
    acs = next((a for a in data["acceptance_criteria"] if a["story_id"] == s["id"]), None)
    if acs and acs["criteria"]:
        with st.expander(f"Acceptance Criteria · {len(acs['criteria'])}"):
            for c in acs["criteria"]:
                st.markdown(f"- {c}")
    elif edit_mode:
        st.caption("No acceptance criteria extracted for this story.")


with right:
    if "result" in st.session_state and st.session_state["result"]:
        data = st.session_state["result"]
        tlines = st.session_state.get("transcript_lines", [])
        verdicts = verify_all(data, tlines) if tlines else {}

        if edit_mode:
            st.warning("Edit mode — changes here are what exports. Switch back to review as cards.")
        elif verdicts:
            # Traceability summary — the quality-score seed for Phase B.
            total = len(verdicts)
            v = sum(1 for x in verdicts.values() if x == "verified")
            m = sum(1 for x in verdicts.values() if x == "miscited")
            u = sum(1 for x in verdicts.values() if x == "unverified")
            st.markdown(
                f"**Traceability check:** "
                f'<span class="badge badge-ready">Verified {v}/{total}</span> '
                + (f'<span class="badge badge-clarify">Mis-cited {m}</span> ' if m else "")
                + (f'<span class="badge badge-blocked">Unverified {u}</span>' if u else ""),
                unsafe_allow_html=True,
            )
            if u or m:
                # Name the flagged items explicitly — a finding the user
                # can't locate is a finding wasted (PO feedback, v3.0.1).
                flagged = [f"**{k}** ({'mis-cited' if v == 'miscited' else 'unverified'})"
                           for k, v in verdicts.items() if v != "verified"]
                st.caption("Flagged items: " + ", ".join(flagged) +
                           " — Mis-cited = quote exists but lines are wrong · "
                           "Unverified = quote not found in the source (possible hallucination)")

        tabs = st.tabs([
            "Context Summary", "User Stories", "Business Rules",
            "Edge Cases", "Open Questions", "Assumptions",
        ])

        # --- TAB 1: Context Summary ---------------------------------------
        with tabs[0]:
            if edit_mode:
                for i, bullet in enumerate(data["context_summary"]):
                    data["context_summary"][i] = st.text_input(
                        f"Bullet {i+1}", value=bullet, key=f"cs_{i}")
            else:
                st.subheader("Context Summary")
                for b in data["context_summary"]:
                    st.markdown(f"- {b}")
                st.divider()
                st.subheader("Out of Scope")
                for o in data["out_of_scope"]:
                    st.markdown(f"- {o}")
            if edit_mode:
                edited = st.text_area("Out of scope — one item per line",
                                      "\n".join(data["out_of_scope"]),
                                      key="oos", height=100)
                data["out_of_scope"] = [l for l in edited.splitlines() if l.strip()]

        # --- TAB 2: User Stories ------------------------------------------
        with tabs[1]:
            counts = {opt: sum(1 for s in data["user_stories"] if s["status"] == opt)
                      for opt in STATUS_OPTIONS}
            if edit_mode:
                for i, s in enumerate(data["user_stories"]):
                    with st.expander(f"{s['id']} — {s['story'][:70]}", expanded=False):
                        s["story"] = st.text_area("Story", s["story"], key=f"st_{i}")
                        s["source_quote"] = st.text_area("Source quote", s["source_quote"], key=f"sq_{i}")
                        s["owner"] = st.text_input("Owner/POC", s["owner"], key=f"ow_{i}")
                        current = s["status"] if s["status"] in STATUS_OPTIONS else STATUS_OPTIONS[2]
                        s["status"] = st.selectbox("Status", STATUS_OPTIONS,
                                                   index=STATUS_OPTIONS.index(current), key=f"ss_{i}")
                st.markdown("#### Acceptance Criteria")
                for i, ac in enumerate(data["acceptance_criteria"]):
                    joined = "\n".join(ac["criteria"])
                    edited = st.text_area(f"{ac['story_id']} — one criterion per line",
                                          joined, key=f"ac_{i}", height=120)
                    ac["criteria"] = [l for l in edited.splitlines() if l.strip()]
            else:
                st.subheader(f"{len(data['user_stories'])} User Stories Extracted")
                # Filter chips: click a status to see only those stories.
                flt = st.segmented_control(
                    "Filter", ["All"] + STATUS_OPTIONS, default="All",
                    format_func=lambda o: f"{o} ({counts.get(o, 0)})" if o != "All" else f"All ({len(data['user_stories'])})",
                    label_visibility="collapsed",
                )
                shown = [s for s in data["user_stories"] if flt == "All" or s["status"] == flt]
                if not shown:
                    st.info(f"No stories with status “{flt}”.")
                for i, s in enumerate(shown):
                    with st.container(border=True):
                        show_story_card(s, data, tlines, verdicts.get(s["id"], "unverified"))

        # --- TAB 3: Business Rules ----------------------------------------
        with tabs[2]:
            if edit_mode:
                edited = st.text_area("One rule per line",
                                      "\n".join(data["business_rules"]),
                                      key="br", height=160)
                data["business_rules"] = [l for l in edited.splitlines() if l.strip()]
            else:
                st.subheader(f"Business Rules ({len(data['business_rules'])} Defined)")
                for i, r in enumerate(data["business_rules"]):
                    with st.container(border=True):
                        st.markdown(f'<span class="badge chip-id">BR-{i+1:02d}</span>', unsafe_allow_html=True)
                        st.markdown(r)

        # --- TAB 4: Edge Cases --------------------------------------------
        with tabs[3]:
            if edit_mode:
                for i, e in enumerate(data["edge_cases"]):
                    c1, c2 = st.columns([1, 5])
                    e["tag"] = c1.selectbox("Tag", ["stated", "inferred"],
                                            index=0 if e["tag"] == "stated" else 1, key=f"et_{i}")
                    e["description"] = c2.text_input("Edge case", e["description"], key=f"ed_{i}")
            else:
                st.subheader(f"Identified Edge Cases ({len(data['edge_cases'])})")
                st.caption("stated = found in the transcript · inferred = AI's reasoning beyond the text")
                for e in data["edge_cases"]:
                    with st.container(border=True):
                        tag_class = "tag-stated" if e["tag"] == "stated" else "tag-inferred"
                        st.markdown(f'<span class="badge {tag_class}">{e["tag"]}</span>', unsafe_allow_html=True)
                        st.markdown(e["description"])

        # --- TAB 5: Open Questions ----------------------------------------
        with tabs[4]:
            if edit_mode:
                for i, q in enumerate(data["open_questions"]):
                    with st.expander(f"{q['id']} — {q['question'][:70]}", expanded=False):
                        q["question"] = st.text_area("Question", q["question"], key=f"q_{i}")
                        q["quote"] = st.text_area("Source quote", q["quote"], key=f"qq_{i}")
                        q["speaker"] = st.text_input("Speaker", q["speaker"], key=f"qs_{i}")
                        q["blocking"] = st.checkbox("Blocking", value=q["blocking"], key=f"qb_{i}")
                        q["follow_up"] = st.text_area("Follow-up action", q["follow_up"], key=f"qf_{i}")
            else:
                n_blocking = sum(1 for q in data["open_questions"] if q["blocking"])
                st.subheader(f"Open Stakeholder Questions ({len(data['open_questions'])})")
                if n_blocking:
                    st.error(f"⚠️ {n_blocking} blocking question(s) — these hold their related stories as Blocked.")
                for q in data["open_questions"]:
                    with st.container(border=True):
                        sev = badge("Blocker", "badge-blocker") if q["blocking"] else badge("Normal", "badge-normal")
                        vlabel, vclass = VERDICT_CHIP[verdicts.get(q["id"], "unverified")]
                        st.markdown(
                            f'<span class="badge chip-id">{q["id"]}</span> {sev} '
                            f'<span class="badge {vclass}">{vlabel}</span>',
                            unsafe_allow_html=True)
                        st.markdown(f"**{q['question']}**")
                        st.markdown(f"> “{q['quote']}” — *{q['speaker']}*", unsafe_allow_html=True)
                        st.caption(f"Follow-up: {q['follow_up']}")
                        source_panel(q, "quote", tlines, verdicts.get(q["id"], "unverified"))

        # --- TAB 6: Assumptions -------------------------------------------
        with tabs[5]:
            if edit_mode:
                for i, a in enumerate(data["assumptions"]):
                    with st.expander(f"({a['level']}) {a['assumption'][:70]}", expanded=False):
                        a["assumption"] = st.text_area("Assumption", a["assumption"], key=f"as_{i}")
                        a["level"] = st.selectbox("Level", ["Assumable", "Minor"],
                                                  index=0 if a["level"] == "Assumable" else 1, key=f"al_{i}")
                        a["risk_if_wrong"] = st.text_area("Risk if wrong", a["risk_if_wrong"], key=f"ar_{i}")
            else:
                st.subheader(f"Assumptions & Risks ({len(data['assumptions'])})")
                for a in data["assumptions"]:
                    with st.container(border=True):
                        st.markdown(f'<span class="badge level-chip">{a["level"]}</span>', unsafe_allow_html=True)
                        st.markdown(f"**{a['assumption']}**")
                        st.caption(f"Risk if wrong: {a['risk_if_wrong']}")

        # --- STEP 4: export ------------------------------------------------
        st.divider()
        exp = st.columns(3)
        exp[0].download_button("Export JSON", to_json(data),
                               file_name="requirements.json", mime="application/json")
        exp[1].download_button("Export Markdown", to_markdown(data),
                               file_name="requirements.md", mime="text/markdown")
        with exp[2].expander("Raw JSON"):
            st.json(data)
    else:
        st.info("👈 Paste or upload a transcript on the left and click **Analyze** — "
                "or press **Load sample** to see a full demo instantly.")
