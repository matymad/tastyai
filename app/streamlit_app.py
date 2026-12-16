"""Browser chat over the orchestrator. This process does not start MCP."""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st

from app.async_bridge import AsyncBridge
from app.session import (
    assistant_reply,
    card_view,
    langfuse_session_url,
    new_thread_id,
    sidebar_facts,
)
from tastyai.agents.orchestrator.graph import run_orchestrator_turn
from tastyai.config import load_settings

st.set_page_config(page_title="TastyAI", layout="centered")


def _ensure_session() -> None:
    if "bridge" not in st.session_state:
        st.session_state.bridge = AsyncBridge()
    if "user_id" not in st.session_state:
        st.session_state.user_id = "demo"
    if "thread_id" not in st.session_state:
        st.session_state.thread_id = new_thread_id()
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "graph_state" not in st.session_state:
        st.session_state.graph_state = {}


def _render_sidebar() -> None:
    with st.sidebar:
        st.header("Session")
        user_id = st.text_input("User id", value=st.session_state.user_id)
        st.session_state.user_id = user_id.strip() or st.session_state.user_id
        if st.button("New conversation"):
            st.session_state.thread_id = new_thread_id()
            st.session_state.messages = []
            st.session_state.graph_state = {}
            st.rerun()
        facts = sidebar_facts(st.session_state.graph_state)
        st.subheader("Language")
        st.write(facts["language"] or "—")
        st.subheader("Constraints")
        if facts["constraints"]:
            st.json(facts["constraints"])
        else:
            st.write("None")
        link = langfuse_session_url(_langfuse_base(), st.session_state.thread_id)
        if link:
            st.link_button("Open in Langfuse", link)


def _render_transcript() -> None:
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    card = card_view(st.session_state.graph_state)
    if card["markdown"]:
        st.markdown(card["markdown"])
    if card["image_path"]:
        st.image(card["image_path"])


def _take_message() -> None:
    prompt = st.chat_input("Message")
    if not prompt:
        return
    st.session_state.messages.append({"role": "user", "content": prompt})
    state = st.session_state.bridge.submit(
        run_orchestrator_turn(
            prompt,
            session_id=st.session_state.thread_id,
            user_id=st.session_state.user_id,
        )
    )
    st.session_state.graph_state = state
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": assistant_reply(state.get("messages") or []),
        }
    )
    st.rerun()


def _langfuse_base() -> str | None:
    try:
        return load_settings().langfuse_base_url
    except Exception:  # noqa: BLE001
        return None


_ensure_session()
_render_sidebar()
_render_transcript()
_take_message()
