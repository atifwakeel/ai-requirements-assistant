# AI Requirements Assistant

Turns messy stakeholder transcripts into structured BA artifacts — user stories
with acceptance criteria, edge cases, open questions, and assumptions/risks —
using a tested system prompt and the Gemini API. Built as a learning project
by a Business Analyst.

## Files

| File | What it is |
|---|---|
| `app.py` | The whole app (input → API call → editable output → export) |
| `prompt_v04.txt` | The tested system prompt — the "brain" |
| `requirements.txt` | Python packages the app needs (Streamlit reads this automatically) |

## Deploy (no local install needed)

1. Create a free GitHub account → new repository → upload these 3 files
2. Go to share.streamlit.io → "New app" → pick your repository
3. In app Settings → Secrets, add: `GEMINI_API_KEY = "your-key-here"`
   (free key from aistudio.google.com)
4. Deploy → you get a public URL

## Run locally (optional)

```
pip install -r requirements.txt
streamlit run app.py
```

## Design notes

- The prompt enforces evidence-based extraction: every user story must quote
  its source; ambiguity is classified (blocking vs. missing parameter);
  vague language is routed to open questions, never codified.
- The API is asked for strict JSON so every field is editable before export.
