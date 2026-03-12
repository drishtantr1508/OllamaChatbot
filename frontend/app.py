import streamlit as st
import requests
import os
from dotenv import load_dotenv

# Load env variables
load_dotenv()
API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Ollama RAG Chat", page_icon="🤖", layout="wide")

# --- Helper Functions ---
def check_connection():
    try:
        response = requests.get(f"{API_URL}/")
        return response.status_code == 200
    except:
        return False

def get_conversations():
    try:
        response = requests.get(f"{API_URL}/conversations/")
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        print(f"Error fetching conversations: {e}")
    return []

def create_conversation(title="New Chat"):
    try:
        response = requests.post(f"{API_URL}/conversations/?title={title}")
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        st.error(f"Error creating conversation: {e}")
    return None

def delete_conversation_api(conv_id):
    try:
        requests.delete(f"{API_URL}/conversations/{conv_id}")
        return True
    except Exception as e:
        st.error(f"Error deleting conversation: {e}")
        return False

def delete_message_api(msg_id):
    try:
        requests.delete(f"{API_URL}/messages/{msg_id}")
        return True
    except Exception as e:
        st.error(f"Error deleting message: {e}")
        return False

# --- Sidebar ---
with st.sidebar:
    st.title("💬 Ollama Chat")
    
    # Status Check
    if check_connection():
        st.caption("🟢 Backend Connected")
    else:
        st.caption("🔴 Backend Disconnected")
        st.error("Please check if backend is running on port 8000")

    st.divider()

    if st.button("➕ New Conversation", use_container_width=True):
        new_chat = create_conversation()
        if new_chat:
            st.session_state.current_conversation_id = new_chat["id"]
            st.rerun()

    st.subheader("History")
    conversations = get_conversations()
    
    # Session State Init
    if "current_conversation_id" not in st.session_state:
        st.session_state.current_conversation_id = None
        if conversations:
            st.session_state.current_conversation_id = conversations[0]["id"]

    # Display Conversations
    if conversations:
        for conv in conversations:
            col1, col2 = st.columns([0.8, 0.2])
            with col1:
                # Highlight current
                if st.session_state.current_conversation_id == conv["id"]:
                    st.markdown(f"**🔹 {conv['title']}**")
                else:
                    if st.button(f"{conv['title']}", key=f"conv_{conv['id']}", use_container_width=True):
                        st.session_state.current_conversation_id = conv["id"]
                        st.rerun()
            with col2:
                if st.button("🗑️", key=f"del_{conv['id']}"):
                    if delete_conversation_api(conv["id"]):
                        if st.session_state.current_conversation_id == conv["id"]:
                            st.session_state.current_conversation_id = None
                        st.rerun()
    else:
        st.caption("No conversations yet.")

# --- Main Content ---
if st.session_state.get("current_conversation_id"):
    st.header(f"Conversation {st.session_state.current_conversation_id}")
    
    # Load Messages
    try:
        response = requests.get(f"{API_URL}/conversations/{st.session_state.current_conversation_id}/messages/")
        if response.status_code == 200:
            messages = response.json()
            if not messages:
                st.info("Start the conversation by typing a message below.")
            
            for msg in messages:
                with st.chat_message(msg["role"]):
                    col1, col2 = st.columns([0.9, 0.1])
                    with col1:
                        st.markdown(msg["content"])
                        # Display attached document info if any
                        # Note: We need to check if the message model has these fields exposed in API response
                        if msg.get("document_filename"):
                             st.caption(f"📎 Attached: {msg['document_filename']}")

                    with col2:
                         if st.button("🗑️", key=f"del_msg_{msg['id']}", help="Delete message"):
                            if delete_message_api(msg["id"]):
                                st.rerun()

    except Exception as e:
        st.error(f"Error loading messages: {e}")

    # --- Chat Input Area ---
    # Initialize uploader key if not present
    if "uploader_key" not in st.session_state:
        st.session_state.uploader_key = 0

    # File Uploader (Popover)
    with st.popover("📎", help="Attach a document"):
        uploaded_file = st.file_uploader(
            "Upload file", 
            type=["pdf", "txt"], 
            key=f"chat_upload_{st.session_state.uploader_key}", 
            label_visibility="collapsed"
        )

    # Chat Input
    if prompt := st.chat_input("Type your message..."):
        with st.chat_message("user"):
            st.markdown(prompt)
            if uploaded_file:
                st.caption(f"📎 Uploading: {uploaded_file.name}")

        with st.chat_message("assistant"):
            message_placeholder = st.empty()
            full_response = ""
            
            # Prepare Multipart Request
            files = None
            if uploaded_file:
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
            
            data = {
                "conversation_id": st.session_state.current_conversation_id,
                "content": prompt
            }
            
            try:
                with requests.post(
                    f"{API_URL}/chat", 
                    data=data,  # data for form fields
                    files=files, # files for multipart
                    stream=True
                ) as r:
                    if r.status_code == 200:
                        for chunk in r.iter_content(chunk_size=None, decode_unicode=True):
                            if chunk:
                                full_response += chunk
                                message_placeholder.markdown(full_response + "▌")
                        message_placeholder.markdown(full_response)
                        
                        # Reset file uploader by changing its key
                        st.session_state.uploader_key += 1
                        st.rerun()
                        
                    else:
                        st.error(f"Error: {r.status_code} - {r.text}")
            except Exception as e:
                st.error(f"Connection error: {e}")

else:
    st.info("👈 Select or create a conversation in the sidebar.")
