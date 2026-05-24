"""Vision Speak — web UI for image caption, translation, and speech."""

from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

from vision_speak_client import LANGUAGES, folder_path, process_name, run_vision_speak

load_dotenv()

LANGUAGE_META = {
    "Spanish": {"flag": "🇪🇸", "native": "Español"},
    "French": {"flag": "🇫🇷", "native": "Français"},
    "Hindi": {"flag": "🇮🇳", "native": "हिन्दी"},
    "German": {"flag": "🇩🇪", "native": "Deutsch"},
    "Kannada": {"flag": "🇮🇳", "native": "ಕನ್ನಡ"},
    "Tamil": {"flag": "🇮🇳", "native": "தமிழ்"},
    "Telugu": {"flag": "🇮🇳", "native": "తెలుగు"},
    "Malayalam": {"flag": "🇮🇳", "native": "മലയാളം"},
}

THEMES = {
    "dark": {
        "bg": "#0c0b09",
        "surface": "#161411",
        "surface_2": "#1f1c18",
        "border": "rgba(232, 168, 73, 0.14)",
        "text": "#f3ece2",
        "muted": "#9a9288",
        "accent": "#e8a849",
        "accent_soft": "rgba(232, 168, 73, 0.12)",
        "teal": "#5ec4be",
        "teal_soft": "rgba(94, 196, 190, 0.12)",
        "hero_grad": "linear-gradient(135deg, #f3ece2 30%, #e8a849 100%)",
        "app_grad_1": "rgba(232, 168, 73, 0.07)",
        "app_grad_2": "rgba(94, 196, 190, 0.05)",
        "btn_text": "#0c0b09",
        "empty_border": "rgba(154, 146, 136, 0.25)",
        "uploader_border": "rgba(154, 146, 136, 0.3)",
        "audio_border": "rgba(94, 196, 190, 0.22)",
    },
    "light": {
        "bg": "#f7f3ec",
        "surface": "#ffffff",
        "surface_2": "#efe8dc",
        "border": "rgba(180, 130, 40, 0.18)",
        "text": "#1c1814",
        "muted": "#6b6358",
        "accent": "#b8781a",
        "accent_soft": "rgba(184, 120, 26, 0.1)",
        "teal": "#2a8f89",
        "teal_soft": "rgba(42, 143, 137, 0.1)",
        "hero_grad": "linear-gradient(135deg, #1c1814 20%, #b8781a 100%)",
        "app_grad_1": "rgba(184, 120, 26, 0.08)",
        "app_grad_2": "rgba(42, 143, 137, 0.07)",
        "btn_text": "#fffaf2",
        "empty_border": "rgba(107, 99, 88, 0.22)",
        "uploader_border": "rgba(107, 99, 88, 0.28)",
        "audio_border": "rgba(42, 143, 137, 0.25)",
    },
}


def theme_css(theme: str) -> str:
    t = THEMES.get(theme, THEMES["dark"])
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Outfit:wght@300;400;500;600&display=swap');

:root {{
    --bg: {t["bg"]};
    --surface: {t["surface"]};
    --surface-2: {t["surface_2"]};
    --border: {t["border"]};
    --text: {t["text"]};
    --muted: {t["muted"]};
    --accent: {t["accent"]};
    --accent-soft: {t["accent_soft"]};
    --teal: {t["teal"]};
    --teal-soft: {t["teal_soft"]};
    --hero-grad: {t["hero_grad"]};
    --btn-text: {t["btn_text"]};
    --empty-border: {t["empty_border"]};
    --uploader-border: {t["uploader_border"]};
    --audio-border: {t["audio_border"]};
}}

html, body, [class*="css"] {{
    font-family: 'Outfit', sans-serif;
    color: var(--text);
}}

.stApp {{
    background:
        radial-gradient(ellipse 80% 50% at 10% -10%, {t["app_grad_1"]}, transparent 55%),
        radial-gradient(ellipse 60% 40% at 95% 5%, {t["app_grad_2"]}, transparent 50%),
        var(--bg);
}}

#MainMenu, footer, header {{ visibility: hidden; }}
.block-container {{
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1100px;
}}

.vs-topbar {{
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 1rem;
    margin-bottom: 0.25rem;
}}

.vs-hero {{
    margin-bottom: 2.25rem;
    flex: 1;
}}
.vs-hero h1 {{
    font-family: 'Fraunces', serif;
    font-size: clamp(2.4rem, 5vw, 3.4rem);
    font-weight: 700;
    letter-spacing: -0.03em;
    line-height: 1.05;
    margin: 0 0 0.5rem 0;
    background: var(--hero-grad);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}}
.vs-hero p {{
    color: var(--muted);
    font-size: 1.05rem;
    font-weight: 300;
    margin: 0;
    max-width: 36rem;
}}

.vs-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 1.35rem 1.5rem;
    margin-bottom: 1rem;
}}
.vs-card-label {{
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 0.65rem;
}}
.vs-card-label.teal {{ color: var(--teal); }}
.vs-card-body {{
    font-size: 1.02rem;
    line-height: 1.65;
    color: var(--text);
}}

.vs-lang-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    background: var(--accent-soft);
    border: 1px solid var(--border);
    border-radius: 999px;
    padding: 0.35rem 0.85rem;
    font-size: 0.88rem;
    color: var(--accent);
    margin-bottom: 1rem;
}}

.vs-empty {{
    text-align: center;
    padding: 3rem 1.5rem;
    color: var(--muted);
    border: 1px dashed var(--empty-border);
    border-radius: 18px;
    background: var(--surface);
}}
.vs-empty-icon {{
    font-size: 2.5rem;
    margin-bottom: 0.75rem;
    opacity: 0.5;
}}

.vs-audio-wrap {{
    background: var(--teal-soft);
    border: 1px solid var(--audio-border);
    border-radius: 18px;
    padding: 1.25rem 1.5rem;
    margin-top: 0.5rem;
}}
.vs-audio-wrap .vs-card-label {{ color: var(--teal); }}

div[data-testid="stFileUploader"] section {{
    background: var(--surface);
    border: 1px dashed var(--uploader-border);
    border-radius: 16px;
    padding: 0.5rem;
}}
div[data-testid="stFileUploader"] section:hover {{
    border-color: var(--accent);
}}

.stButton > button[kind="primary"] {{
    background: linear-gradient(135deg, var(--accent), color-mix(in srgb, var(--accent) 80%, #000));
    color: var(--btn-text);
    border: none;
    border-radius: 12px;
    font-weight: 600;
    font-family: 'Outfit', sans-serif;
    letter-spacing: 0.02em;
    padding: 0.65rem 1.5rem;
    width: 100%;
    transition: transform 0.15s ease, box-shadow 0.15s ease;
    box-shadow: 0 4px 24px color-mix(in srgb, var(--accent) 30%, transparent);
}}
.stButton > button[kind="primary"]:hover {{
    transform: translateY(-1px);
}}
.stButton > button[kind="primary"]:disabled {{
    background: var(--surface-2);
    color: var(--muted);
    box-shadow: none;
}}

div[data-testid="column"]:has(.vs-theme-toggle) .stButton > button {{
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 999px;
    font-size: 0.88rem;
    padding: 0.45rem 1rem;
    min-height: 2.4rem;
    box-shadow: none;
    white-space: nowrap;
}}
div[data-testid="column"]:has(.vs-theme-toggle) .stButton > button:hover {{
    border-color: var(--accent);
    color: var(--accent);
    transform: none;
}}

div[data-testid="stSelectbox"] label,
div[data-testid="stFileUploader"] label,
div[data-testid="stSelectbox"] [data-baseweb="select"] {{
    color: var(--text);
}}
div[data-testid="stSelectbox"] label,
div[data-testid="stFileUploader"] label {{
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--muted);
}}

[data-testid="stSidebar"] {{
    background: var(--surface);
    border-right: 1px solid var(--border);
}}
[data-testid="stSidebar"] .stMarkdown h3 {{
    font-family: 'Fraunces', serif;
    color: var(--text);
}}

.stAudio {{ margin-top: 0.5rem; }}

h5, h3, h4 {{ color: var(--text) !important; }}
</style>
"""


def _init_state() -> None:
    defaults = {
        "result": None,
        "preview_name": None,
        "preview_bytes": None,
        "last_language": None,
        "theme": "dark",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _theme_toggle() -> None:
    is_dark = st.session_state.theme == "dark"
    label = "☀️ Light mode" if is_dark else "🌙 Dark mode"
    st.markdown('<div class="vs-theme-toggle"></div>', unsafe_allow_html=True)
    if st.button(label, key="theme_toggle_btn", use_container_width=True):
        st.session_state.theme = "light" if is_dark else "dark"
        st.rerun()


def _hero() -> None:
    col_hero, col_toggle = st.columns([5.5, 1.2], vertical_alignment="top")
    with col_hero:
        st.markdown(
            """
            <div class="vs-hero">
                <h1>Vision Speak</h1>
                <p>Upload any image. Get an English caption, a translated version, and spoken audio — powered by UiPath.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_toggle:
        _theme_toggle()


def _card(label: str, body: str, tone: str = "gold") -> None:
    tone_class = " teal" if tone == "teal" else ""
    st.markdown(
        f"""
        <div class="vs-card">
            <div class="vs-card-label{tone_class}">{label}</div>
            <div class="vs-card-body">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _empty_results() -> None:
    st.markdown(
        """
        <div class="vs-empty">
            <div class="vs-empty-icon">✦</div>
            <div>Your caption, translation, and audio will appear here</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_results(result, language_label: str) -> None:
    meta = LANGUAGE_META.get(language_label, {"flag": "🌐", "native": language_label})
    st.markdown(
        f'<div class="vs-lang-pill">{meta["flag"]} {meta["native"]}</div>',
        unsafe_allow_html=True,
    )

    if result.caption_accuracy is not None:
        st.markdown("##### Caption accuracy")
        st.progress(result.caption_accuracy / 100.0)
        st.caption(f"**{result.caption_accuracy:.0f}%** — {result.caption_accuracy_note or 'Compared caption to image.'}")
    elif result.caption_accuracy_note:
        st.caption(result.caption_accuracy_note)

    _card("English caption", result.caption_english or "—")

    translated = result.caption_translated or "—"
    _card(f'{meta["flag"]} Translation', translated, tone="teal")

    if result.audio_bytes:
        st.markdown(
            """
            <div class="vs-audio-wrap">
                <div class="vs-card-label teal">Listen</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.audio(result.audio_bytes, format="audio/mpeg")
    elif result.audio_blob:
        st.warning("Audio was generated but could not be loaded for playback.")

    with st.expander("Job details"):
        st.caption(f"Orchestrator job #{result.job_id}")
        if result.caption_accuracy is not None:
            st.caption(f"Caption accuracy score: {result.caption_accuracy:.0f}%")
        st.code(
            f"imageBlob: {result.image_blob}\naudioBlob: {result.audio_blob or '(generated locally)'}",
            language="text",
        )


def main() -> None:
    st.set_page_config(
        page_title="Vision Speak",
        page_icon="✦",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _init_state()
    st.markdown(theme_css(st.session_state.theme), unsafe_allow_html=True)
    _hero()

    with st.sidebar:
        st.markdown("### Settings")
        folder = st.text_input("Orchestrator folder", value=folder_path())
        proc = st.text_input("Process name", value=process_name())
        st.caption(os.getenv("UIPATH_URL", "UIPATH_URL not set"))
        if st.button("Token expired?"):
            st.code("uipath auth --force", language="bash")

    col_upload, col_results = st.columns([1, 1.15], gap="large")

    with col_upload:
        st.markdown("##### Upload")
        uploaded = st.file_uploader(
            "Drop an image here",
            type=["png", "jpg", "jpeg", "webp"],
            label_visibility="collapsed",
        )

        if uploaded is not None:
            st.session_state.preview_bytes = uploaded.getvalue()
            st.session_state.preview_name = uploaded.name
            st.image(st.session_state.preview_bytes, caption=uploaded.name, use_container_width=True)
        elif st.session_state.preview_bytes:
            st.image(
                st.session_state.preview_bytes,
                caption=st.session_state.preview_name or "Previous image",
                use_container_width=True,
            )

        language_options = list(LANGUAGES.keys())
        language_labels = [
            f'{LANGUAGE_META[lang]["flag"]}  {lang}  ·  {LANGUAGE_META[lang]["native"]}'
            for lang in language_options
        ]
        choice = st.selectbox("Speak in", language_labels, label_visibility="visible")
        language_label = language_options[language_labels.index(choice)]
        target_language = LANGUAGES[language_label]

        measure_accuracy = st.checkbox(
            "Score caption accuracy",
            value=True,
            help="After the caption is generated, compare it to the image and show a 0–100% score.",
        )

        generate = st.button(
            "Generate & Speak",
            type="primary",
            disabled=uploaded is None and st.session_state.preview_bytes is None,
            use_container_width=True,
        )

    with col_results:
        st.markdown("##### Results")

        if generate:
            file_bytes = None
            filename = "image.png"
            if uploaded is not None:
                file_bytes = uploaded.getvalue()
                filename = uploaded.name
            elif st.session_state.preview_bytes:
                file_bytes = st.session_state.preview_bytes
                filename = st.session_state.preview_name or filename

            if file_bytes is None:
                st.warning("Upload an image first.")
            else:
                try:
                    with st.status("Working on your image…", expanded=True) as status:
                        st.write("Uploading to storage bucket")
                        st.write("Running Vision Speak RPA")
                        st.write("Translating caption")
                        st.write("Generating speech")
                        st.write("Scoring caption accuracy")
                        result = run_vision_speak(
                            file_bytes,
                            filename,
                            target_language,
                            measure_accuracy=measure_accuracy,
                            folder=folder,
                            release_name=proc,
                        )
                        status.update(label="Done", state="complete", expanded=False)
                    st.session_state.result = result
                    st.session_state.last_language = language_label
                except Exception as exc:
                    st.error(str(exc))
                    if "401" in str(exc) or "token" in str(exc).lower():
                        st.info("Run `uipath auth --force` in the project folder.")
                    st.stop()

        if st.session_state.result:
            _render_results(st.session_state.result, st.session_state.last_language or language_label)
        else:
            _empty_results()


if __name__ == "__main__":
    main()
