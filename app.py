"""
Meeting Intelligence — Streamlit UI
Run with:  streamlit run app.py
"""
import html
import os
import re
import shutil
import tempfile
import time
import uuid
from datetime import datetime
import shutil
import yt_dlp
import streamlit as st

st.write("yt-dlp:", yt_dlp.version.__version__)
st.write("FFmpeg:", shutil.which("ffmpeg"))
st.write("Deno:", shutil.which("deno"))

import streamlit as st
from dotenv import load_dotenv

load_dotenv()  # must run before the core imports (transcriber reads SARVAM_API_KEY at import)

from utils.audio_processor import process_input
from core.transcriber import transcribe_chunk
from core.summarize import summarizer, generate_title
from core.extractor import extract_action_items, extract_key_decisions, extract_questions
from core.rag import build_rag_chain, ask_question
import core.vector_store as vector_store_module

# ──────────────────────────── Page config ────────────────────────────
st.set_page_config(
    page_title="Meeting Intelligence",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

AUDIO_VIDEO_TYPES = ["mp3", "wav", "m4a", "aac", "flac", "ogg", "mp4", "mkv", "mov", "webm"]
SUGGESTED_QUESTIONS = [
    "What were the main topics discussed?",
    "Who is responsible for what?",
    "Were any deadlines mentioned?",
    "What are the next steps?",
]

# ──────────────────────────── Styling ────────────────────────────
st.markdown(
    """
<style>
:root {
    --accent: #6C5CE7;
    --accent-2: #00B8D9;
    --card-bg: rgba(127,127,127,0.07);
    --card-border: rgba(127,127,127,0.22);
}
.block-container { padding-top: 1.5rem; max-width: 1180px; }

.hero {
    padding: 2rem 2.2rem; border-radius: 22px; color: #fff; position: relative; overflow: hidden;
    background: linear-gradient(120deg, #5B4BD5 0%, #8E6CF0 50%, #00B8D9 100%);
    box-shadow: 0 12px 32px rgba(108,92,231,0.28); margin-bottom: 1.4rem;
}
.hero::after {
    content:""; position:absolute; right:-60px; top:-60px; width:220px; height:220px;
    background: rgba(255,255,255,.12); border-radius: 50%;
}
.hero h1 { margin:0; font-size:2.1rem; font-weight:800; letter-spacing:-.5px; color:#fff; }
.hero p  { margin:.45rem 0 0 0; font-size:1.02rem; opacity:.93; max-width: 720px; }

.metric-card {
    background: var(--card-bg); border: 1px solid var(--card-border);
    border-radius: 16px; padding: .95rem 1.15rem;
}
.metric-card .label { font-size:.74rem; text-transform:uppercase; letter-spacing:.09em; opacity:.62; }
.metric-card .value { font-size:1.7rem; font-weight:700; margin-top:.1rem; }

.pill {
    display:inline-block; padding:.22rem .8rem; border-radius:999px; font-size:.75rem;
    background: rgba(108,92,231,.16); color: var(--accent); font-weight:700; letter-spacing:.04em;
}
.result-title { font-size:1.7rem; font-weight:800; margin:.35rem 0 1rem 0; letter-spacing:-.3px; }

.card {
    background: var(--card-bg); border: 1px solid var(--card-border);
    border-radius: 16px; padding: 1.1rem 1.4rem; margin-bottom: 1rem;
}
.transcript-box {
    background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 14px;
    padding: 1.1rem 1.3rem; max-height: 460px; overflow-y: auto; line-height: 1.75; font-size: .96rem;
}
.transcript-box mark { background: #FFD54F; color:#111; border-radius:4px; padding:0 3px; }

.badge {
    display:inline-flex; align-items:center; justify-content:center;
    width:28px; height:28px; border-radius:50%; font-weight:700; font-size:.85rem;
    background: linear-gradient(120deg,#6C5CE7,#00B8D9); color:#fff;
}

.empty-state { text-align:center; padding:2.6rem 1rem 1rem 1rem; opacity:.9; }
.empty-state .big { font-size:3.2rem; }
.step-row { display:flex; gap:.9rem; margin-top:1.2rem; flex-wrap:wrap; }
.step {
    flex:1; min-width:190px; background:var(--card-bg); border:1px solid var(--card-border);
    border-radius:14px; padding:1rem 1.1rem; font-size:.93rem;
}
.step b { display:block; margin-bottom:.25rem; }

div.stButton > button, div.stDownloadButton > button { border-radius:12px; font-weight:600; }
div.stButton > button[kind="primary"], div.stDownloadButton > button[kind="primary"] {
    background: linear-gradient(120deg,#6C5CE7,#8E6CF0); border:none; color:#fff;
}
button[data-baseweb="tab"] { font-weight:600; }
#MainMenu, footer { visibility:hidden; }

/* ───────────── Animations ───────────── */
@property --num { syntax: '<integer>'; initial-value: 0; inherits: false; }

@keyframes fadeUp      { from { opacity:0; transform:translateY(18px); } to { opacity:1; transform:none; } }
@keyframes fadeIn      { from { opacity:0; } to { opacity:1; } }
@keyframes gradientShift { 0% { background-position:0% 50%; } 50% { background-position:100% 50%; } 100% { background-position:0% 50%; } }
@keyframes floaty      { 0%,100% { transform:translateY(0) scale(1); } 50% { transform:translateY(14px) scale(1.06); } }
@keyframes bob         { 0%,100% { transform:translateY(0); } 50% { transform:translateY(-10px); } }
@keyframes pulseGlow   { 0% { box-shadow:0 0 0 0 rgba(108,92,231,.55); } 70% { box-shadow:0 0 0 14px rgba(108,92,231,0); } 100% { box-shadow:0 0 0 0 rgba(108,92,231,0); } }
@keyframes popIn       { 0% { transform:scale(.6); opacity:0; } 75% { transform:scale(1.08); opacity:1; } 100% { transform:scale(1); } }
@keyframes countUp     { from { --num:0; } to { --num:var(--target); } }
@keyframes dots        { 0% { content:''; } 25% { content:'.'; } 50% { content:'..'; } 75% { content:'...'; } }
@keyframes spinRing    { to { transform:rotate(360deg); } }
@keyframes lineFill    { from { width:0; } to { width:100%; } }

/* hero */
.hero { background: linear-gradient(120deg,#5B4BD5,#8E6CF0,#00B8D9,#5B4BD5);
        background-size: 300% 300%; animation: gradientShift 14s ease infinite, fadeUp .7s ease both; }
.hero::after { animation: floaty 7s ease-in-out infinite; }
.hero h1 { animation: fadeUp .8s .05s ease both; }
.hero p  { animation: fadeUp .9s .2s ease both; }

/* entrance + hover motion */
.metric-card, .card, .step, .transcript-box { animation: fadeUp .6s ease both; transition: transform .25s ease, box-shadow .25s ease, border-color .25s ease; }
.metric-card:hover, .step:hover, .card:hover { transform: translateY(-4px); border-color: rgba(108,92,231,.55);
        box-shadow: 0 12px 26px rgba(108,92,231,.18); }
.metric-card .count { display:inline-block; animation: countUp 1.3s ease-out forwards; counter-reset: num var(--num); }
.metric-card .count::after { content: counter(num); }

div[data-baseweb="tab-panel"] { animation: fadeUp .45s ease both; }
[data-testid="stChatMessage"] { animation: fadeUp .4s ease both; border-radius: 14px; }
[data-testid="stVerticalBlockBorderWrapper"] { animation: fadeUp .5s ease both; transition: transform .2s ease, border-color .2s ease; }
[data-testid="stVerticalBlockBorderWrapper"]:hover { border-color: rgba(108,92,231,.5); transform: translateX(3px); }
[data-testid="stSidebar"] { animation: fadeIn .6s ease both; }

div.stButton > button, div.stDownloadButton > button { transition: transform .18s ease, box-shadow .18s ease; }
div.stButton > button:hover, div.stDownloadButton > button:hover { transform: translateY(-2px); box-shadow: 0 8px 18px rgba(108,92,231,.25); }
div.stButton > button:active, div.stDownloadButton > button:active { transform: scale(.97); }
div.stButton > button[kind="primary"] { animation: pulseGlow 2.4s infinite; }

.pill { animation: popIn .6s ease both; }
.empty-state .big { display:inline-block; animation: bob 3.2s ease-in-out infinite; }
.badge { animation: popIn .5s ease both; }

/* topic chips */
.chip { display:inline-block; margin:.25rem .4rem .25rem 0; padding:.3rem .85rem; border-radius:999px; font-size:.85rem;
        background:rgba(108,92,231,.12); border:1px solid rgba(108,92,231,.32); animation: popIn .5s ease both;
        transition: transform .2s ease, background .2s ease; }
.chip:hover { transform: translateY(-3px) scale(1.05); background: rgba(108,92,231,.25); }
.chip small { opacity:.6; margin-left:.3rem; }

/* live processing stepper */
.stepper { display:flex; align-items:center; margin: .4rem 0 .2rem 0; animation: fadeIn .4s ease both; }
.st-step { display:flex; flex-direction:column; align-items:center; gap:.35rem; min-width:88px; }
.st-dot { width:36px; height:36px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:700;
          border:2px solid rgba(127,127,127,.4); opacity:.6; transition: all .3s ease; }
.st-label { font-size:.78rem; opacity:.65; }
.st-step.done .st-dot { background: linear-gradient(120deg,#6C5CE7,#00B8D9); border-color: transparent; color:#fff; opacity:1; animation: popIn .5s ease both; }
.st-step.active .st-dot { border-color:#6C5CE7; opacity:1; color:#6C5CE7; animation: pulseGlow 1.6s infinite; position:relative; }
.st-step.active .st-dot::before { content:""; position:absolute; inset:-6px; border-radius:50%; border:2px solid transparent;
          border-top-color:#00B8D9; animation: spinRing 1s linear infinite; }
.st-step.active .st-label, .st-step.done .st-label { opacity:1; font-weight:600; }
.st-line { flex:1; height:3px; background: rgba(127,127,127,.25); border-radius:3px; margin:0 .2rem 1.1rem .2rem; overflow:hidden; }
.st-line.done { background: linear-gradient(90deg,#6C5CE7,#00B8D9); animation: lineFill .6s ease both; }
.st-detail { font-size:.9rem; opacity:.8; margin-bottom:.4rem; }
.dots::after { content:''; animation: dots 1.4s steps(4,end) infinite; }

@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }


/* ───────────── Premium motion + depth layer ───────────── */
.stApp {
  background-image:
    radial-gradient(circle at 12% 8%, rgba(124,58,237,.19), transparent 27%),
    radial-gradient(circle at 88% 18%, rgba(6,182,212,.13), transparent 25%),
    linear-gradient(rgba(148,163,184,.025) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148,163,184,.025) 1px, transparent 1px);
  background-size: auto, auto, 34px 34px, 34px 34px;
  background-position: center;
}
@keyframes aurora { 0%,100% { background-position:0% 50%; } 50% { background-position:100% 50%; } }
@keyframes rise { from { opacity:0; transform:translateY(22px) scale(.985); } to { opacity:1; transform:translateY(0) scale(1); } }
@keyframes orbit { from { transform:rotate(0deg) translateX(16px) rotate(0deg); } to { transform:rotate(360deg) translateX(16px) rotate(-360deg); } }
@keyframes wave { 0%,100% { transform:scaleY(.35); opacity:.65; } 50% { transform:scaleY(1); opacity:1; } }
@keyframes shimmer { 0% { background-position:-200% 0; } 100% { background-position:200% 0; } }
@keyframes breathe { 0%,100% { box-shadow:0 0 0 0 rgba(34,211,238,.0); } 50% { box-shadow:0 0 24px 2px rgba(34,211,238,.15); } }
.hero {
  isolation:isolate;
  background:linear-gradient(115deg,#32106F 0%,#5B21B6 34%,#3348B8 68%,#087E9B 100%);
  background-size:220% 220%; animation:aurora 16s ease infinite, rise .8s ease both;
  min-height:225px;
}
.hero::before {
  content:""; position:absolute; z-index:-1; width:260px; height:260px;
  right:7%; top:-115px; border-radius:50%; border:1px solid rgba(255,255,255,.17);
  box-shadow:0 0 0 24px rgba(255,255,255,.025),0 0 0 52px rgba(255,255,255,.02);
  animation:orbit 22s linear infinite;
}
.hero::after { filter:blur(1px); animation:floaty 8s ease-in-out infinite; }
.hero-kicker { display:inline-flex; align-items:center; gap:8px; font-size:11px; font-weight:800; letter-spacing:2px; color:#E9D5FF; margin-bottom:13px; }
.live-dot { width:8px; height:8px; border-radius:50%; background:#6EE7B7; box-shadow:0 0 12px #6EE7B7; display:inline-block; }
.hero-bottom { display:flex; align-items:center; gap:9px; flex-wrap:wrap; margin-top:22px; }
.hero-chip { display:inline-flex; align-items:center; gap:7px; padding:8px 12px; border:1px solid rgba(255,255,255,.2); border-radius:30px; background:rgba(255,255,255,.10); color:#fff; font-size:12px; backdrop-filter:blur(8px); }
.waveform { display:flex; align-items:center; gap:4px; height:34px; margin-left:auto; }
.waveform span { width:4px; height:12px; border-radius:5px; background:#C4B5FD; transform-origin:center; animation:wave 1s ease-in-out infinite; }
.waveform span:nth-child(2n) { animation-delay:.15s; }
.waveform span:nth-child(3n) { animation-delay:.3s; }
.waveform span:nth-child(4n) { animation-delay:.45s; }
.metric-card { backdrop-filter:blur(14px); background:linear-gradient(145deg,rgba(30,41,70,.86),rgba(15,23,42,.9)); animation:rise .65s ease both; }
.metric-card:nth-child(2) { animation-delay:.08s; }
.metric-card:nth-child(3) { animation-delay:.16s; }
.metric-card:nth-child(4) { animation-delay:.24s; }
.metric-card:nth-child(5) { animation-delay:.32s; }
.card { backdrop-filter:blur(12px); }
.step { backdrop-filter:blur(12px); transition:all .25s ease; }
.step:hover { transform:translateY(-6px); border-color:rgba(34,211,238,.4); box-shadow:0 14px 35px rgba(8,145,178,.12); }
.stTabs [data-baseweb="tab"] { transition:all .2s ease; }
.stTabs [data-baseweb="tab"]:hover { color:#C4B5FD; transform:translateY(-2px); }
.stProgress > div > div > div { background:linear-gradient(90deg,#8B5CF6,#22D3EE); background-size:200% 100%; animation:shimmer 2.5s linear infinite; }
[data-testid="stChatMessage"] { backdrop-filter:blur(10px); animation:rise .35s ease both; }
.stFileUploader section { border:1px dashed rgba(167,139,250,.5); border-radius:16px; background:rgba(139,92,246,.055); transition:all .2s ease; }
.stFileUploader section:hover { border-color:#22D3EE; background:rgba(34,211,238,.06); }
/* compact section headers */
.section-eyebrow { color:#A78BFA; font-size:11px; font-weight:800; letter-spacing:1.8px; text-transform:uppercase; margin-bottom:5px; }
/* Accessible motion preference */
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation-duration:.01ms !important; animation-iteration-count:1 !important; scroll-behavior:auto !important; transition-duration:.01ms !important; } }

</style>
""",
    unsafe_allow_html=True,
)


# ──────────────────────────── Helpers ────────────────────────────
def init_state():
    st.session_state.setdefault("result", None)
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("history", [])
    st.session_state.setdefault("pending_q", None)


def as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return "\n".join(f"{i}. {v}" for i, v in enumerate(value, 1))
    return str(value).strip()


def parse_items(text: str) -> list:
    """Split a numbered list ('1. ...', '2) ...') into items. Sub-bullets stay inside their item."""
    parts = re.split(r"(?m)^\s*\d+[.)]\s+", text)
    return [p.strip() for p in parts[1:] if p.strip()]


def is_empty_result(text: str) -> bool:
    t = text.strip().lower()
    return (not t) or (t.startswith("no ") and "found" in t) or t in {"none", "n/a"}


def build_report(r: dict) -> str:
    return (
        f"# {r['title']}\n\n"
        f"_Generated {datetime.now():%d %b %Y, %H:%M}_\n\n"
        f"## Summary\n{as_text(r['summary'])}\n\n"
        f"## Action Items\n{as_text(r['action_items'])}\n\n"
        f"## Key Decisions\n{as_text(r['key_decisions'])}\n\n"
        f"## Open Questions\n{as_text(r['open_questions'])}\n\n"
        f"---\n\n## Full Transcript\n{r['transcript']}\n"
    )


METRIC_ORDER = ["Words", "Read time", "Action items", "Decisions", "Open questions"]


def metric(label: str, value: str):
    delay = METRIC_ORDER.index(label) * 0.1 if label in METRIC_ORDER else 0
    plain = value.replace(",", "")
    if plain.isdigit():  # animated count-up
        inner = f'<span class="count" style="--target:{plain}"></span>'
    else:
        inner = value
    st.markdown(
        f'<div class="metric-card" style="animation-delay:{delay:.1f}s"><div class="label">{label}</div>'
        f'<div class="value">{inner}</div></div>',
        unsafe_allow_html=True,
    )


def fmt_seconds(s: float) -> str:
    return f"{int(s // 60)}m {int(s % 60)}s" if s >= 60 else f"{s:.0f}s"


STAGES = ["Audio", "Transcribe", "Insights", "Chat index"]


def stepper_html(active: int, detail: str = "") -> str:
    parts = []
    for i, name in enumerate(STAGES):
        cls = "done" if i < active else ("active" if i == active else "")
        icon = "✓" if i < active else str(i + 1)
        parts.append(f'<div class="st-step {cls}"><div class="st-dot">{icon}</div><div class="st-label">{name}</div></div>')
        if i < len(STAGES) - 1:
            parts.append(f'<div class="st-line {"done" if i < active else ""}"></div>')
    d = f'<div class="st-detail">{html.escape(detail)}<span class="dots"></span></div>' if detail else ""
    return f'<div class="stepper">{"".join(parts)}</div>{d}'


_STOP = set("""about above after again also always another because been before being between both could does doing done down
during each even every from further good have having here into just kind know like make many more most much need okay only other
over really right said same should since some something still such than that their them then there these they thing things think
this those through very want were what when where which while will with would yeah your you're we're they're it's that's don't
""".split())


def top_keywords(text: str, n: int = 12) -> list:
    freq = {}
    for w in re.findall(r"[A-Za-z][A-Za-z'-]{3,}", text.lower()):
        if w not in _STOP:
            freq[w] = freq.get(w, 0) + 1
    ranked = sorted(freq.items(), key=lambda kv: -kv[1])
    return [(w, c) for w, c in ranked if c > 1][:n]


# ──────────────────────────── Pipeline with live progress ────────────────────────────
def run_with_progress(source: str, language: str) -> dict:
    t0 = time.time()
    result = {"_id": uuid.uuid4().hex[:8]}
    stepper = st.empty()
    bar = st.progress(0, text="Starting…")

    with st.status("Processing your meeting…", expanded=True) as status:
        try:
            # 1 — audio
            st.write("🎧 Preparing audio…")
            stepper.markdown(stepper_html(0, "Downloading / converting audio"), unsafe_allow_html=True)
            bar.progress(3, text="Preparing audio…")
            chunks = process_input(source)

            # 2 — transcription (per-chunk progress)
            engine = "Sarvam AI" if language.lower() == "hinglish" else "Whisper"
            texts = []
            for i, ch in enumerate(chunks):
                msg = f"Transcribing with {engine} — part {i + 1}/{len(chunks)}…"
                st.write("📝 " + msg)
                stepper.markdown(stepper_html(1, msg.rstrip("…")), unsafe_allow_html=True)
                bar.progress(10 + int(50 * i / max(1, len(chunks))), text=msg)
                texts.append(transcribe_chunk(ch, language=language))
            transcript = " ".join(texts).strip()

            for ch in chunks:  # tidy up temporary chunk files
                try:
                    os.remove(ch)
                except OSError:
                    pass

            if not transcript:
                raise ValueError("Transcription came back empty. Check the audio source and language.")
            result["transcript"] = transcript

            # 3 — LLM steps
            llm_steps = [
                ("✨ Writing title…", 64, "title", lambda: generate_title(transcript)),
                ("📋 Summarizing…", 74, "summary", lambda: summarizer(transcript)),
                ("✅ Extracting action items…", 83, "action_items", lambda: extract_action_items(transcript)),
                ("🔑 Finding key decisions…", 90, "key_decisions", lambda: extract_key_decisions(transcript)),
                ("❓ Collecting open questions…", 95, "open_questions", lambda: extract_questions(transcript)),
            ]
            for label, pct, key, fn in llm_steps:
                st.write(label)
                stepper.markdown(stepper_html(2, label.split(" ", 1)[1].rstrip("…")), unsafe_allow_html=True)
                bar.progress(pct, text=label)
                result[key] = fn()

            # 4 — RAG index. A unique collection per meeting stops Chroma from mixing
            # transcripts of different meetings in the same persisted collection.
            st.write("💬 Building chat index…")
            stepper.markdown(stepper_html(3, "Building chat index"), unsafe_allow_html=True)
            bar.progress(98, text="Building chat index…")
            vector_store_module.COLLECTION_NAME = f"transcripts_{result['_id']}"
            result["rag_chain"] = build_rag_chain(transcript)

            result["_elapsed"] = time.time() - t0
            result["_language"] = language
            result["_created"] = datetime.now()
            bar.progress(100, text="Done")
            status.update(label=f"Done in {fmt_seconds(result['_elapsed'])}", state="complete", expanded=False)
            stepper.markdown(stepper_html(len(STAGES), "All done"), unsafe_allow_html=True)
            time.sleep(0.9)
            stepper.empty()
            bar.empty()
            return result
        except Exception:
            status.update(label="Something went wrong", state="error", expanded=True)
            stepper.empty()
            bar.empty()
            raise


# ──────────────────────────── Sidebar ────────────────────────────
def sidebar():
    with st.sidebar:
        st.markdown("## 🎙️ Meeting Intelligence")
        st.caption("Recordings → summaries, tasks & answers.")
        st.divider()

        mode = st.radio(
            "Input source",
            ["🔗 YouTube / URL", "📁 Upload file", "🗂️ Local file path"],
        )

        source, uploaded = "", None
        if mode.startswith("🔗"):
            source = st.text_input("Video URL", placeholder="https://www.youtube.com/watch?v=…")
        elif mode.startswith("📁"):
            uploaded = st.file_uploader("Audio / video file", type=AUDIO_VIDEO_TYPES)
        else:
            source = st.text_input("Path on this machine", placeholder="C:\\meetings\\standup.mp3")

        language = st.selectbox(
            "Spoken language",
            ["english", "hinglish"],
            help="english → Whisper (runs locally). hinglish → Sarvam AI (Hindi + English, translated to English).",
        )
        st.caption("🧠 Engine: **" + ("Sarvam AI" if language == "hinglish" else "Whisper (local)") + "**")

        go = st.button("🚀 Analyze meeting", type="primary", use_container_width=True)

        if st.session_state.history:
            st.divider()
            st.markdown("**🕘 Previous analyses**")
            for idx in range(len(st.session_state.history) - 1, -1, -1):
                h = st.session_state.history[idx]
                active = st.session_state.result is not None and h["_id"] == st.session_state.result["_id"]
                label = ("▶ " if active else "") + h["title"][:32]
                if st.button(label, key=f"hist_{h['_id']}", use_container_width=True):
                    if st.session_state.result is not None:
                        st.session_state.result["_messages"] = st.session_state.messages
                    st.session_state.result = h
                    st.session_state.messages = h.get("_messages", [])
                    st.rerun()

        if st.session_state.result is not None:
            st.divider()
            if st.button("🗑️ Clear all", use_container_width=True):
                st.session_state.result = None
                st.session_state.messages = []
                st.session_state.history = []
                st.rerun()

    return mode, source, uploaded, language, go


# ──────────────────────────── Views ────────────────────────────
def hero():
    st.markdown("""
    <div class="hero">
      <div class="hero-kicker"><span class="live-dot"></span> AI-POWERED MEETING WORKSPACE</div>
      <h1>Meeting Intelligence</h1>
      <p>Turn conversations into clarity. Get executive summaries, decisions, action items
      and grounded answers from every meeting — all in one intelligent workspace.</p>
      <div class="hero-bottom">
        <span class="hero-chip">✦ Smart summaries</span>
        <span class="hero-chip">↗ Action extraction</span>
        <span class="hero-chip">⌕ Transcript search</span>
        <span class="hero-chip">◉ RAG-powered chat</span>
        <div class="waveform" aria-hidden="true">
          <span></span><span></span><span></span><span></span><span></span>
          <span></span><span></span><span></span><span></span><span></span>
          <span></span><span></span><span></span><span></span><span></span>
        </div>
      </div>
    </div>
    """, unsafe_allow_html=True)



def empty_state():
    st.markdown(
        """
<div class="empty-state">
  <div class="big">📭</div>
  <h3>Ready for your next meeting?</h3>
  <p>Drop in a recording or paste a video link to generate your meeting workspace.</p>
</div>
<div class="step-row">
  <div class="step" style="animation-delay:.15s"><b>1 · Add audio</b>YouTube link, file upload or local path.</div>
  <div class="step" style="animation-delay:.30s"><b>2 · Transcribe</b>Whisper for English, Sarvam for Hinglish.</div>
  <div class="step" style="animation-delay:.45s"><b>3 · Insights</b>Summary, action items, decisions, open questions.</div>
  <div class="step" style="animation-delay:.60s"><b>4 · Ask anything</b>Chat with your meeting using RAG.</div>
</div>
""",
        unsafe_allow_html=True,
    )


def render_cards(r: dict, key: str, title: str, icon: str, content, empty_msg: str, checkable=False):
    text = as_text(content)
    if is_empty_result(text):
        st.info(empty_msg, icon="ℹ️")
        return

    items = parse_items(text)
    head_l, head_r = st.columns([3, 1])
    head_l.markdown(f"#### {icon} {title}")
    head_r.download_button("⬇️ Download", text, file_name=f"{key}.md",
                           key=f"dl_{key}_{r['_id']}", use_container_width=True)

    if not items:  # model didn't return a numbered list — show as-is
        st.markdown(f'<div class="card">\n\n{text}\n\n</div>', unsafe_allow_html=True)
        return

    if checkable:
        done = sum(st.session_state.get(f"chk_{r['_id']}_{key}_{i}", False) for i in range(len(items)))
        st.progress(done / len(items), text=f"{done} of {len(items)} completed")

    for i, item in enumerate(items):
        with st.container(border=True):
            c1, c2 = st.columns([0.07, 0.93])
            with c1:
                if checkable:
                    st.checkbox("done", key=f"chk_{r['_id']}_{key}_{i}", label_visibility="collapsed")
                else:
                    st.markdown(f'<span class="badge">{i + 1}</span>', unsafe_allow_html=True)
            with c2:
                st.markdown(item)


def render_chat(r: dict):
    st.markdown("#### 💬 Ask your meeting")
    st.caption("Answers come only from this meeting's transcript.")

    if not st.session_state.messages:
        cols = st.columns(2)
        for i, q in enumerate(SUGGESTED_QUESTIONS):
            if cols[i % 2].button(q, key=f"sq_{i}", use_container_width=True):
                st.session_state.pending_q = q
                st.rerun()

    for m in st.session_state.messages:
        with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "🤖"):
            st.markdown(m["content"])

    prompt = st.chat_input("Ask something about this meeting…")
    if st.session_state.pending_q:
        prompt, st.session_state.pending_q = st.session_state.pending_q, None

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="🧑"):
            st.markdown(prompt)
        with st.chat_message("assistant", avatar="🤖"):
            try:
                answer = st.write_stream(r["rag_chain"].stream(prompt))  # live token streaming
            except Exception:
                try:
                    with st.spinner("Thinking…"):
                        answer = str(ask_question(r["rag_chain"], prompt))
                except Exception as e:
                    answer = f"⚠️ Couldn't answer that: `{e}`"
                st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": str(answer)})

    if st.session_state.messages:
        c1, c2, _ = st.columns([1, 1, 3])
        if c1.button("🧹 Clear chat"):
            st.session_state.messages = []
            st.rerun()
        chat_md = "\n\n".join(
            f"**{'You' if m['role'] == 'user' else 'Assistant'}:** {m['content']}"
            for m in st.session_state.messages
        )
        c2.download_button("⬇️ Save chat", chat_md, file_name="chat.md")


def render_transcript(r: dict):
    st.markdown("#### 📜 Full transcript")
    query = st.text_input("🔍 Search", placeholder="Type a word or phrase…", label_visibility="collapsed")
    safe = html.escape(r["transcript"])
    if query.strip():
        pattern = re.compile(re.escape(html.escape(query.strip())), re.I)
        hits = len(pattern.findall(safe))
        st.caption(f"{hits} match(es)")
        safe = pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", safe)
    st.markdown(f'<div class="transcript-box">{safe}</div>', unsafe_allow_html=True)
    st.write("")
    st.download_button("⬇️ Download transcript (.txt)", r["transcript"], file_name="transcript.txt")


def render_results(r: dict):
    words = len(r["transcript"].split())
    n_actions = len(parse_items(as_text(r["action_items"]))) if not is_empty_result(as_text(r["action_items"])) else 0
    n_decisions = len(parse_items(as_text(r["key_decisions"]))) if not is_empty_result(as_text(r["key_decisions"])) else 0
    n_questions = len(parse_items(as_text(r["open_questions"]))) if not is_empty_result(as_text(r["open_questions"])) else 0

    left, right = st.columns([4, 1.3])
    with left:
        st.markdown('<span class="pill">ANALYSIS COMPLETE</span>', unsafe_allow_html=True)
        st.markdown(f'<div class="result-title">{html.escape(str(r["title"]).strip(chr(34)))}</div>',
                    unsafe_allow_html=True)
        st.caption(f"{r['_created']:%d %b %Y, %H:%M} · {r['_language'].title()} · processed in {fmt_seconds(r['_elapsed'])}")
    with right:
        st.write("")
        st.download_button("📥 Full report (.md)", build_report(r), file_name="meeting_report.md",
                           use_container_width=True, type="primary")

    cols = st.columns(5)
    for c, (lbl, val) in zip(cols, [
        ("Words", f"{words:,}"),
        ("Read time", f"~{max(1, round(words / 200))} min"),
        ("Action items", str(n_actions)),
        ("Decisions", str(n_decisions)),
        ("Open questions", str(n_questions)),
    ]):
        with c:
            metric(lbl, val)
    st.write("")

    st.markdown("<div class='section-eyebrow'>YOUR MEETING WORKSPACE</div>", unsafe_allow_html=True)
    tabs = st.tabs(["📋 Summary", f"✅ Actions ({n_actions})", f"🔑 Decisions ({n_decisions})",
                    f"❓ Questions ({n_questions})", "💬 Chat", "📜 Transcript"])
    with tabs[0]:
        st.markdown("#### 📋 Summary")
        st.markdown(f'<div class="card">\n\n{as_text(r["summary"])}\n\n</div>', unsafe_allow_html=True)
        kws = top_keywords(r["transcript"])
        if kws:
            st.markdown("#### 🏷️ Key topics")
            chips = "".join(
                f'<span class="chip" style="animation-delay:{i * 0.06:.2f}s">{html.escape(w)}<small>×{c}</small></span>'
                for i, (w, c) in enumerate(kws)
            )
            st.markdown(chips, unsafe_allow_html=True)
    with tabs[1]:
        render_cards(r, "action_items", "Action Items", "✅", r["action_items"],
                     "No action items were detected.", checkable=True)
    with tabs[2]:
        render_cards(r, "key_decisions", "Key Decisions", "🔑", r["key_decisions"],
                     "No key decisions were detected.")
    with tabs[3]:
        render_cards(r, "open_questions", "Open Questions", "❓", r["open_questions"],
                     "No open questions were detected.")
    with tabs[4]:
        render_chat(r)
    with tabs[5]:
        render_transcript(r)


# ──────────────────────────── App ────────────────────────────
def main():
    init_state()
    mode, source, uploaded, language, go = sidebar()
    hero()

    if go:
        tmp_dir = None
        try:
            if uploaded is not None:
                tmp_dir = tempfile.mkdtemp(prefix="meeting_")
                path = os.path.join(tmp_dir, os.path.basename(uploaded.name))
                with open(path, "wb") as f:
                    f.write(uploaded.getbuffer())
                source = path

            source = (source or "").strip().strip('"')
            if not source:
                st.warning("Please provide a URL, upload a file, or enter a file path first.")
            elif mode.startswith("🗂️") and not os.path.exists(source):
                st.error(f"File not found: `{source}`")
            elif mode.startswith("🔗") and not source.lower().startswith(("http://", "https://")):
                st.warning("That doesn't look like a URL — it must start with http:// or https://")
            else:
                if st.session_state.result is not None:
                    st.session_state.result["_messages"] = st.session_state.messages
                r = run_with_progress(source, language)
                r["_messages"] = []
                st.session_state.history.append(r)
                st.session_state.result = r
                st.session_state.messages = []
                st.toast("Meeting analysed!", icon="🎉")
                st.balloons()
        except Exception as e:
            st.error(f"**Could not process this input.**\n\n`{type(e).__name__}: {e}`")
        finally:
            if tmp_dir:
                shutil.rmtree(tmp_dir, ignore_errors=True)

    if st.session_state.result is None:
        empty_state()
    else:
        render_results(st.session_state.result)


main()
