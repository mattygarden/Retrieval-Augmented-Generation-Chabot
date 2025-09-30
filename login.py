import streamlit as st
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

credentials = os.getenv("MY_CREDENTIALS")
username, password = credentials.split(",")
db_credentials = {username.strip(): password.strip()}

def login():
    # Restituisce True se l'utente inserisce credenziali corrette
    c1, c2, c3 = st.columns([3.5, 7, 3.5])
    with c1:
        st.write(" ")
    with c2:
        img_path = Path(__file__).parent / "Logo_Positivo_Orizzontale.png"

        if not img_path.exists():
            st.error(f"immagine non trovata: {img_path}")

        st.image(str(img_path), width = 900)
    
    with c3:
        st.write(" ")
    
    def password_enterd():
        # Controlla se la password é corretta
        if st.session_state["username"] in db_credentials and db_credentials[st.session_state["username"]] == st.session_state["password"]:
            st.session_state["password_correct"] = True
            del st.session_state["password"]
        
        else:
            st.session_state["password_correct"] = False

    if "password_correct" not in st.session_state:
        # primo avvio, mostra input per username e password
        st.text_input("Username", key = "username")
        st.text_input("Password", type = "password", on_change = password_enterd, key = "password")
        return False, None
    
    elif not st.session_state["password_correct"]:
        # Password non corretta, mostra inpute + errore
        st.text_input("Username", key = "username")
        st.text_input("Password", type = "password", on_change = password_enterd, key = "password")
        st.error("😕 Utente sconosciuto o password non corretta")
        return False, None
    else:
        # Password corretta
        return True, st.session_state["username"]