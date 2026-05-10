import os
import re
from typing import Any

import requests
import streamlit as st

API_URL = os.getenv("EV_API_URL", "http://localhost:8000").rstrip("/")
PREDICT_ENDPOINT = f"{API_URL}/api/v1/predict"
HEALTH_ENDPOINT = f"{API_URL}/health"
CHAT_ENDPOINT = f"{API_URL}/api/v1/chat"

st.set_page_config(page_title="EV Range Assistant", page_icon="⚡", layout="centered")

if "messages" not in st.session_state:
    st.session_state.messages = []

def init_session_state():
    """Initialize session state for conversation tracking."""
    if "context" not in st.session_state:
        st.session_state.context = {
            "distance": None,
            "duration": None,
            "soc_start": None,
            "ambient_temp": None,
            "cabin_temp": None,
            "drive_style": None,
            "terrain": None,
        }
    if "conversation_id" not in st.session_state:
        import uuid
        st.session_state.conversation_id = str(uuid.uuid4())


def call_chat_api(message: str) -> dict[str, Any] | None:
    """Call the /api/v1/chat endpoint with the user message."""
    try:
        payload = {
            "message": message,
            "conversation_id": st.session_state.conversation_id,
            "context": st.session_state.context,
        }
        response = requests.post(CHAT_ENDPOINT, json=payload, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        st.error(f"API error: {str(e)}")
        return None


with st.sidebar:
    st.title("⚡ EV Range Assistant")
    st.markdown("BMW i3 trip estimator based on the trained ML model")
    st.divider()
    st.markdown("**Example inputs**")
    st.markdown("- `I need to drive 40 km at -3C with 60% battery on highway.`")
    st.markdown("- `Trip of 18 km, 75 percent battery, city driving, flat terrain.`")
    st.divider()
    try:
        health = requests.get(HEALTH_ENDPOINT, timeout=3).json()
        st.success(f"API connected · v{health['version']}")
    except requests.RequestException:
        st.error("API unreachable. Start the FastAPI service first.")
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()

st.title("⚡ EV Range Assistant")
st.caption("Ask about a BMW i3 trip in simple English or French.")

# Initialize session state
init_session_state()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Example: I need to drive 40 km, it is -3C, I have 60% battery")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Analyzing your trip..."):
            chat_response = call_chat_api(prompt)
            if chat_response is None:
                message = "Unable to reach the API. Start the FastAPI server on port 8000 or set EV_API_URL."
            else:
                st.session_state.context.update(chat_response.get("extracted_params", {}))
                message = chat_response["reply"]
                if chat_response["status"] == "prediction_ready":
                    message = f"✅ **Prediction Ready**\n\n{message}"
                elif chat_response["status"] == "needs_clarification":
                    message = f"❓ **Need more info**\n\n{message}"
                elif chat_response["status"] == "error":
                    message = f"❌ **Error**\n\n{message}"

        st.markdown(message)

    st.session_state.messages.append({"role": "assistant", "content": message})
