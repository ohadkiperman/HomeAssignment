import streamlit as st
import json
from state import ChatStateManager
from api import MedBotAPI

# --- Init ---
st.set_page_config(page_title="MedBot", page_icon="💬")
st.title("💬 MedBot – Medical Services Chatbot")

if "state" not in st.session_state:
    st.session_state.state = ChatStateManager()
state = st.session_state.state
api = MedBotAPI()

# --- Debug sidebar ---
with st.sidebar.expander("🔎 Debug"):
    st.write("phase:", state.phase)
    st.write("messages count:", len(state.messages))
    st.write("user_info present:", state.user_info is not None)
    if state.user_info:
        st.json(state.user_info)

# --- UI: show conversation ---
for msg in state.messages:
    st.chat_message(msg["role"]).write(msg["content"])

# --- Input ---
if prompt := st.chat_input("כתוב הודעה כאן..."):
    state.add_message("user", prompt)
    st.chat_message("user").write(prompt)

    # --- Phase handling ---
    # The conversation has two phases:
    # 1. "info" → collect user profile information.
    # 2. "qa"   → once profile is confirmed, switch to Q&A mode.
    if state.phase == "info":
        data = api.collect_info(state.messages)
        if "error" in data:
            st.error(f"שגיאה: {data['error']}")
        else:
            reply = data.get("bot_response", "⚠️ No response")
            state.add_message("assistant", reply)
            st.chat_message("assistant").write(reply)

            # --- Profile confirmation ---
            # The backend signals readiness with "READY_TO_CONFIRM".
            # At this point, the user profile is considered complete,
            # and we transition to Q&A phase.
            if "READY_TO_CONFIRM" in reply:
                try:
                    start = reply.find("{")
                    end = reply.rfind("}") + 1
                    parsed = json.loads(reply[start:end])
                    if parsed.get("event") == "READY_TO_CONFIRM":
                        state.transition_to_qa(parsed["profile"])
                        st.success("✅ פרטי המשתמש נשמרו!")
                except Exception as e:
                    st.error(f"Parsing error: {e}")
    elif state.phase == "qa":
        data = api.chat(state.messages, state.user_info)
        if "error" in data:
            st.error(f"שגיאה: {data['error']}")
        else:
            reply = data.get("reply", "⚠️ No reply")
            state.add_message("assistant", reply)
            st.chat_message("assistant").write(reply)

