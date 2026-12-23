import os
import uuid

import httpx
import streamlit as st

API = os.environ.get("GUARD_API", "http://127.0.0.1:8000")
ESCALATE_REPLY = ("For your security, please do not share OTP, CVV or PIN. "
                  "I am connecting you to a human agent.")
BOT_REPLY = "(Chatbot reply would appear here once the LLM is connected.)"

st.set_page_config(page_title="BFSI Guardrail Demo", layout="wide")
st.title("BFSI Guardrail Demo")

if "sid" not in st.session_state:
    st.session_state.sid = str(uuid.uuid4())
    st.session_state.chat = []
    st.session_state.last = None

with st.sidebar:
    st.header("Guard decision")
    last = st.session_state.last
    if last is None:
        st.caption("Send a message to see the decision.")
    else:
        st.metric("Action", last["action"].upper())
        st.caption("Sent to chatbot (masked)")
        st.code(last["masked"] or "(nothing forwarded)")
        st.caption("Reason")
        st.write(last["reason"])
        st.caption(f"Rule version: {last['rule_version']}")
        if last.get("latency_ms") is not None:
            st.caption(f"Guard latency: {last['latency_ms']} ms")
        st.caption("Findings")
        st.json(last["findings"])
    st.divider()
    st.caption(f"Session: {st.session_state.sid[:8]}")
    if st.button("New session"):
        for key in ("sid", "chat", "last"):
            st.session_state.pop(key, None)
        st.rerun()

for msg in st.session_state.chat:
    st.chat_message(msg["role"]).write(msg["content"])

prompt = st.chat_input("Type a message (synthetic data only)")
if prompt:
    st.session_state.chat.append({"role": "user", "content": prompt})
    try:
        resp = httpx.post(f"{API}/guard", json={"session_id": st.session_state.sid, "text": prompt}, timeout=10)
        resp.raise_for_status()
        result = resp.json()
        st.session_state.last = result
        reply = ESCALATE_REPLY if result["action"] == "escalate" else BOT_REPLY
    except (httpx.HTTPError, ValueError):
        reply = "Guard service unavailable. Message not forwarded."
    st.session_state.chat.append({"role": "assistant", "content": reply})
    st.rerun()
