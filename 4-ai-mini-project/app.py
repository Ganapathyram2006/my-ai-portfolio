import json
import os
import re

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq, RateLimitError, AuthenticationError

MODEL = "openai/gpt-oss-20b"
BASE = os.path.dirname(os.path.abspath(__file__))
REQUIRED = ["headline_id", "published_at", "source", "headline", "snippet"]
CATEGORIES = ["Politics", "Business", "Tech", "Sports", "Science", "Entertainment", "Other"]
OPINION_WORDS = ["shocking", "historic", "amazing", "disastrous", "slammed", "stunning",
                 "incredible", "outrageous", "massive", "brilliant", "terrible", "blasted",
                 "unprecedented", "dramatic", "alarming"]

st.set_page_config(page_title="News Daily Brief", layout="wide")
st.title("News Headline Categorizer & Daily Brief")
st.info("AI categories and summaries can be wrong. Check the cited headlines before "
        "relying on the brief. Use synthetic data only.")

# ---------- API key ----------
load_dotenv()
try:
    api_key = st.secrets["GROQ_API_KEY"]
except Exception:  # secrets.toml may not exist locally
    api_key = None
api_key = api_key or os.getenv("GROQ_API_KEY")
if not api_key:
    st.error("GROQ_API_KEY is missing. Add it to .env or Streamlit Secrets.")
    st.stop()

# max_retries=1: the SDK waits (honouring retry-after) and retries once
client = Groq(api_key=api_key, max_retries=1)


def ask_ai(prompt_file, rows):
    """Return (list, None) on success or (None, error message)."""
    try:
        with open(os.path.join(BASE, "prompts", prompt_file), encoding="utf-8") as f:
            system = f.read()
        resp = client.chat.completions.create(
            model=MODEL,
            temperature=0,
            reasoning_effort="low",
            max_completion_tokens=3000,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": json.dumps(rows, ensure_ascii=False)}],
        )
        text = (resp.choices[0].message.content or "").strip()
        text = re.sub(r"^```(?:json)?|```$", "", text).strip()
        if not text:
            return None, "The AI returned an empty result."
        data = json.loads(text)
        if not isinstance(data, list) or not data:
            return None, "The AI did not return a non-empty JSON list."
        return data, None
    except json.JSONDecodeError:
        return None, "The AI returned invalid JSON. Please try again."
    except RateLimitError:
        return None, "Rate limit reached even after one retry. Wait a minute and try again."
    except AuthenticationError:
        return None, "Groq rejected the API key."
    except Exception as e:
        return None, f"Groq call failed: {type(e).__name__}"


def classify(day):
    results = st.session_state.results
    todo = day[~day.headline_id.isin(list(results))]  # retry only missing rows
    problems = []
    bar = st.progress(0.0)
    for start in range(0, len(todo), 20):
        batch = todo.iloc[start:start + 20]
        data, err = ask_ai("classify.txt",
                           batch[["headline_id", "headline", "snippet"]].to_dict("records"))
        bar.progress(min((start + 20) / len(todo), 1.0))
        if err:
            problems.append(err)
            continue
        sent = set(batch.headline_id)
        ids = [str(x.get("headline_id")) for x in data if isinstance(x, dict)]
        for item in data:
            if not isinstance(item, dict):
                problems.append("Rejected a non-object item.")
                continue
            hid = str(item.get("headline_id"))
            if hid not in sent:
                problems.append(f"Rejected unknown ID {hid}.")
            elif ids.count(hid) > 1:
                problems.append(f"Rejected repeated ID {hid}.")
            elif item.get("category") not in CATEGORIES:
                problems.append(f"Rejected invalid category for {hid}.")
            elif not all(isinstance(item.get(k), bool) for k in ("is_clickbait", "is_satire")):
                problems.append(f"Rejected invalid flags for {hid}.")
            else:
                results[hid] = item
    bar.empty()
    st.session_state.problems = problems
    st.session_state.brief = None  # old brief no longer matches


def numbers(text):
    return {n.replace(",", "") for n in re.findall(r"\d+(?:[.,]\d+)*", text)}


def has_word(word, text):
    return re.search(rf"\b{word}\b", text, re.IGNORECASE) is not None


def check_brief(items, sent):
    """sent: {headline_id: row}. Returns (kept, dropped)."""
    kept, dropped, total = [], [], 0
    for item in items:
        if not isinstance(item, dict):
            dropped.append((str(item), "not an object"))
            continue
        sentence = str(item.get("sentence", "")).strip()
        ids = item.get("headline_ids")
        if not sentence or not isinstance(ids, list) or not ids:
            dropped.append((sentence, "no sentence or no cited IDs"))
            continue
        if any(str(i) not in sent for i in ids):
            dropped.append((sentence, "cites an ID that was not sent"))
            continue
        rows = [sent[str(i)] for i in ids]
        source_text = " ".join(f"{r['headline']} {r['snippet']}" for r in rows)
        missing = numbers(sentence) - numbers(source_text)
        if missing:
            dropped.append((sentence, f"numbers not in cited text: {', '.join(missing)}"))
            continue
        bad = []
        for word in OPINION_WORDS:
            if has_word(word, sentence):
                # allowed only if quoted from a cited headline AND that source is named
                ok = any(has_word(word, r["headline"]) and
                         r["source"].lower() in sentence.lower() for r in rows)
                if not ok:
                    bad.append(word)
        if bad:
            dropped.append((sentence, f"opinion words: {', '.join(bad)}"))
            continue
        words = len(sentence.split())
        if total + words > 200:
            dropped.append((sentence, "would exceed 200 words"))
            continue
        total += words
        kept.append((sentence, [str(i) for i in ids]))
    return kept, dropped


# ---------- Load and validate ----------
upload = st.file_uploader("Upload headlines CSV", type="csv")
use_sample = st.checkbox("Use sample data")
if not use_sample and upload is None:
    st.stop()

try:
    source_file = os.path.join(BASE, "data", "headlines.csv") if use_sample else upload
    if not use_sample:
        upload.seek(0)
    df = pd.read_csv(source_file, dtype=str)
except Exception:
    st.error("The file is empty, missing or unreadable.")
    st.stop()

if df.empty:
    st.error("The file has no data rows.")
    st.stop()
missing_cols = [c for c in REQUIRED if c not in df.columns]
if missing_cols:
    st.error(f"Missing required columns: {', '.join(missing_cols)}")
    st.stop()
df = df[REQUIRED].fillna("")
if (df.headline_id.str.strip() == "").any() or df.headline_id.duplicated().any():
    st.error("headline_id values must be present and unique.")
    st.stop()

st.subheader("Preview")
st.dataframe(df, hide_index=True)

parsed = df.published_at.apply(lambda v: pd.to_datetime(v, errors="coerce"))
df["date"] = parsed.apply(lambda t: None if pd.isna(t) else t.date())
if df.date.isna().any():
    st.warning(f"{df.date.isna().sum()} rows have an unreadable published_at and are excluded.")
df["published_at_parsed"] = pd.to_datetime(
    parsed.apply(lambda t: pd.NaT if pd.isna(t) else t.replace(tzinfo=None)))

empty = df.headline.str.strip() == ""
if empty.any():
    st.warning(f"Dropped {empty.sum()} rows with an empty headline.")
df = df[~empty]

norm = df.headline.str.lower().str.split().str.join(" ")
dupes = norm.duplicated()
st.write(f"Duplicate headlines removed: **{dupes.sum()}**")
df = df[~dupes]

dates = sorted(df.date.dropna().unique(), reverse=True)
if not dates:
    st.error("No rows with a valid date.")
    st.stop()
chosen = st.selectbox("Date", dates)
day = df[df.date == chosen].copy()
st.write(f"Headlines for this date: **{len(day)}**")

# ---------- Session state: reset when file or date changes ----------
signature = (str(chosen), hash(day.to_csv(index=False)))
if st.session_state.get("signature") != signature:
    st.session_state.update(signature=signature, results={}, problems=[], brief=None)
results = st.session_state.results

# ---------- AI buttons ----------
if st.button("Classify headlines"):
    classify(day)

day["category"] = day.headline_id.map(
    lambda i: results.get(i, {}).get("category", "Not categorised"))
day["is_clickbait"] = day.headline_id.map(
    lambda i: results.get(i, {}).get("is_clickbait", False))
day["clickbait_reason"] = day.headline_id.map(
    lambda i: results.get(i, {}).get("clickbait_reason") or "")
day["is_satire"] = day.headline_id.map(
    lambda i: results.get(i, {}).get("is_satire", False))

for p in st.session_state.problems:
    st.warning(p)
uncategorised = day[day.category == "Not categorised"]
if results and len(uncategorised):
    st.warning(f"{len(uncategorised)} rows are Not categorised. Click Classify to retry them.")
    st.dataframe(uncategorised[["headline_id", "headline", "category"]], hide_index=True)

if st.button("Create daily brief", disabled=not results):
    usable = day[(day.category != "Not categorised") & ~day.is_clickbait & ~day.is_satire]
    top = (usable.sort_values("published_at_parsed", ascending=False)
           .groupby("category").head(5))
    records = top[["headline_id", "source", "headline", "snippet"]].to_dict("records")
    if not records:
        st.warning("No eligible headlines for a brief.")
    else:
        with st.spinner("Writing brief..."):
            data, err = ask_ai("brief.txt", records)
        if err:
            st.error(err)
        else:
            sent = {r["headline_id"]: r for r in records}
            kept, dropped = check_brief(data, sent)
            st.session_state.brief = (kept, dropped, sent)

if not results:
    st.stop()

# ---------- Output ----------
st.subheader("Category counts")
st.bar_chart(day.category.value_counts())

st.subheader("Headlines")
cats = st.multiselect("Category", sorted(day.category.unique()))
srcs = st.multiselect("Source", sorted(day.source.unique()))
view = day[day.category.isin(cats or day.category.unique()) &
           day.source.isin(srcs or day.source.unique())]
st.write(f"Showing {len(view)} of {len(day)}")
st.dataframe(view[["headline_id", "source", "category", "headline"]], hide_index=True)

st.subheader("Clickbait")
st.dataframe(day[day.is_clickbait][["headline_id", "source", "headline", "clickbait_reason"]],
             hide_index=True)
st.subheader("Satire")
st.dataframe(day[day.is_satire][["headline_id", "source", "headline"]], hide_index=True)

st.download_button("Download categorised CSV",
                   day.drop(columns=["date", "published_at_parsed"]).to_csv(index=False),
                   "categorised.csv", "text/csv")

st.subheader("Daily brief")
if st.session_state.brief:
    kept, dropped, sent = st.session_state.brief
    for sentence, ids in kept:
        st.text(sentence)
        with st.expander(f"Sources: {', '.join(ids)}"):
            for i in ids:
                st.text(f"{i} | {sent[i]['source']}: {sent[i]['headline']}\n{sent[i]['snippet']}")
    st.caption(f"{sum(len(s.split()) for s, _ in kept)} words")
    for sentence, reason in dropped:
        st.warning(f"Dropped ({reason}): {sentence}")
    if kept:
        st.download_button("Download brief (txt)",
                           "\n".join(f"{s} [{', '.join(i)}]" for s, i in kept),
                           "brief.txt")
    else:
        st.error("No sentence passed the checks.")
