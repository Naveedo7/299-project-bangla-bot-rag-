import streamlit as st
import ollama
from gtts import gTTS
import sqlite3
import pandas as pd
import os
import time
import bcrypt
from audio_recorder_streamlit import audio_recorder

# --- 1. Database & Security Setup ---
DB_NAME = "chat_history.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # Table for messages
    c.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_name TEXT,
            role TEXT,
            content TEXT
        )
    ''')
    # NEW: Table for users
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password TEXT
        )
    ''')
    conn.commit()
    conn.close()

# NEW: Security Functions
def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password, hashed_password):
    return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))

def create_user(username, password):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        hashed_pw = hash_password(password)
        c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, hashed_pw))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False # Username already exists
    finally:
        conn.close()

def authenticate_user(username, password):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT password FROM users WHERE username = ?", (username,))
    result = c.fetchone()
    conn.close()
    if result:
        return verify_password(password, result[0])
    return False

def load_messages():
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM messages", conn)
    conn.close()
    return df

def save_message(user_name, role, content):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("INSERT INTO messages (user_name, role, content) VALUES (?, ?, ?)", (user_name, role, content))
    conn.commit()
    conn.close()

init_db()

# --- Load Custom Dataset ---
@st.cache_data
def load_dataset():
    file_name = "Dataset_Proverbs.csv"
    try:
        return pd.read_csv(file_name) 
    except FileNotFoundError:
        return None

df_idioms = load_dataset()

# --- 2. Session State Initialization ---
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.current_user = None

st.set_page_config(page_title="Bangla Assistant- Group Chat", layout="centered")

# --- 3. Authentication UI (The "Gate") ---
if not st.session_state.logged_in:
    st.title("🔒 Bangla Assistant- Group Chat: Login")
    
    # Create tabs for Login and Sign Up
    tab1, tab2 = st.tabs(["Login", "Sign Up"])
    
    with tab1:
        with st.form("login_form"):
            login_user = st.text_input("Username")
            login_pass = st.text_input("Password", type="password")
            if st.form_submit_button("Login"):
                if authenticate_user(login_user, login_pass):
                    st.session_state.logged_in = True
                    st.session_state.current_user = login_user
                    st.rerun() # Refresh the page to show the chat
                else:
                    st.error("❌ Invalid username or password.")
                    
    with tab2:
        with st.form("signup_form"):
            new_user = st.text_input("Choose a Username")
            new_pass = st.text_input("Choose a Password", type="password")
            if st.form_submit_button("Create Account"):
                if len(new_user) > 2 and len(new_pass) > 3:
                    if create_user(new_user, new_pass):
                        st.success("✅ Account created! You can now log in.")
                    else:
                        st.error("⚠️ Username already exists. Choose another.")
                else:
                    st.warning("Username must be > 2 chars and password > 3 chars.")
                    
    # The st.stop() command prevents the rest of the app from running if not logged in
    st.stop()


# =====================================================================
# THE CODE BELOW ONLY RUNS IF THE USER IS SUCCESSFULLY LOGGED IN
# =====================================================================

# --- 4. Main Chat Interface ---
st.title("💬 Bangla Assistant- Group Chat")
st.write(f"Welcome, **{st.session_state.current_user}**! Type **@bot [idiom]** to ask the AI.")

st.sidebar.title("Chat Settings")
st.sidebar.success(f"Logged in as: {st.session_state.current_user}")

if st.sidebar.button("Log Out"):
    st.session_state.logged_in = False
    st.session_state.current_user = None
    st.rerun()

available_models = [model.model for model in ollama.list().models]
selected_model = st.sidebar.selectbox("Choose the Bot's Brain", available_models)

# --- 5. Display the Shared Chat History ---
@st.fragment(run_every="2s")
def display_live_chat():
    chat_history = load_messages()
    for index, row in chat_history.iterrows():
        avatar_role = "assistant" if row['role'] == "assistant" else "user"
        with st.chat_message(avatar_role):
            st.caption(f"{row['user_name']}") 
            if row['content'].startswith("AUDIO_MSG:"):
                audio_file_path = row['content'].replace("AUDIO_MSG:", "")
                if os.path.exists(audio_file_path):
                    st.audio(audio_file_path, format="audio/wav")
                else:
                    st.error("Audio file missing.")
            else:
                st.markdown(row['content'])

display_live_chat()

# --- 6. Chat Input & Voice Recorder ---
col1, col2 = st.columns([5, 1])

with col1:
    user_input = st.chat_input("Type a message or ask @bot...")

with col2:
    audio_bytes = audio_recorder(text="", icon_size="2x")

if user_input:
    save_message(st.session_state.current_user, "user", user_input)
    st.rerun()

# Fix for the Infinite Audio Loop
if "last_audio" not in st.session_state:
    st.session_state.last_audio = None

if audio_bytes and audio_bytes != st.session_state.last_audio:
    st.session_state.last_audio = audio_bytes
    file_name = f"voice_note_{int(time.time())}.wav"
    with open(file_name, "wb") as f:
        f.write(audio_bytes)
    save_message(st.session_state.current_user, "user", f"AUDIO_MSG:{file_name}")
    st.rerun()

# --- 7. The Bot Trigger Logic (UPDATED FOR RAG) ---
chat_history_for_bot = load_messages()
if not chat_history_for_bot.empty:
    last_message = chat_history_for_bot.iloc[-1]
    
    if last_message['role'] == 'user' and not last_message['content'].startswith("AUDIO_MSG:") and "@bot" in last_message['content'].lower():
        clean_idiom_request = last_message['content'].lower().replace("@bot", "").strip(" .?!")
        
        with st.chat_message("assistant"):
            st.caption("Bangla Bot 🤖")
            with st.spinner("Thinking..."):
                database_context = ""
                
                # Retrieve Factual Context from CSV Database
                if df_idioms is not None and clean_idiom_request != "":
                    match = df_idioms[df_idioms['Input'].str.contains(clean_idiom_request, na=False, case=False)]
                    if not match.empty:
                        database_context = match.iloc[0]['Output']

                # Build the Strict Formatter Prompt
                if database_context != "":
                    system_prompt = f"""You are a strict data formatter. 
                    I am giving you a matched definition from a database. 
                    
                    DATABASE MATCH:
                    {database_context}
                    
                    YOUR TASK:
                    Repeat the DATABASE MATCH exactly as it is written above. 
                    Do NOT add conversational filler, greetings, or extra explanations. 
                    Output ONLY the literal and metaphorical meanings provided in the match."""
                else:
                    system_prompt = """You are a helpful Bengali assistant. The user asked about an idiom that is NOT in your database. 
                    Politely reply in Bengali that you do not have the definition for this specific idiom in your records. (e.g., 'দুঃখিত, এই বাগধারাটি আমার ডাটাবেসে নেই।')"""
                
                messages_for_ai = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": clean_idiom_request}
                ]
                
                # --- Generate AI Response with Strict RAG Parameters ---
                response_stream = ollama.chat(
                    model=selected_model, 
                    messages=messages_for_ai,
                    options={
                        "temperature": 0.0, # Zero temperature = zero creativity. Pure formatting.
                    },
                    stream=True 
                )
                
                ai_reply = st.write_stream(chunk['message']['content'] for chunk in response_stream)
                save_message("Bangla Bot 🤖", "assistant", ai_reply)
                
                try:
                    tts = gTTS(text=ai_reply, lang='bn')
                    tts.save("response.mp3")
                    st.audio("response.mp3", format="audio/mp3", autoplay=True)
                except:
                    pass