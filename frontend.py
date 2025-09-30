import streamlit as st
import requests
import uuid
from streamlit_option_menu import option_menu
from login import login

API_URL = "http://127.0.0.1:8000/"


def spacer(where, rows: int = 3):
    for i in range(rows):
        where.write('')


def call_scraper(page_and_url: str):
    api = API_URL.rstrip("/") + "/scrape-url"
    try:
        response = requests.post(api, json={"page_and_url": page_and_url})
        response.raise_for_status()
        return response.json()

    except requests.HTTPError as e:
        resp = e.response  # requests attaches the Response object here
        status = resp.status_code if resp is not None else "HTTPError"
        body = resp.text if resp is not None else str(e)
        raise RuntimeError(f"HTTP {status} {api} -> {body}") from e
    

if "kb_pages" not in st.session_state:
    st.session_state.kb_pages = []
if "last_message" not in st.session_state:
    st.session_state.last_message = ""


def SideBar():
    st.sidebar.title("Aggiorna la conoscenza dell'assistente qui!")
    page = st.sidebar.text_input("Scrivi qui la pagina:")
    url = st.sidebar.text_input("Scrivi qui l'url:")
    
    if st.sidebar.button("Aggiorna"):
        if page.strip() and url.strip():
            page_and_url = page + "," + url
            result = call_scraper(page_and_url.strip())

            st.session_state.last_message = result.get("message", "Aggiornato.")
            st.session_state.kb_pages = result.get("pages", st.session_state.kb_pages)
        else:
            st.sidebar.warning("Inserisci una stringa nel formato: pagina, url")
    
    if st.session_state.last_message:
        st.sidebar.success(st.session_state.last_message)
    
    if st.session_state.kb_pages:
        st.sidebar.write("**Pagine in knowledge base:**")
        for p in st.session_state.kb_pages:
            st.sidebar.markdown(f"- **{p['pagina']}**, {p['url']}")


if "messages" not in st.session_state:
    st.session_state.messages = []
if "chat_state" not in st.session_state:
    st.session_state.chat_state = {"chat_id": str(uuid.uuid4())}
if "username" not in st.session_state:
    st.session_state.username = ""
if "password" not in st.session_state:
    st.session_state.password = ""


check, user = login()


if check:
    st.set_page_config(page_title = "Chatbot UI")
    SideBar()
    selected = st.session_state.get("selected", "Chatbot")

    for m in st.session_state.messages:
        st.chat_message(m["role"]).markdown(m["content"])

    msg = st.chat_input("Scrivi un messaggio...")

    if msg:
        st.session_state.messages.append({"role": "user", "content": msg})
        st.chat_message("user").markdown(msg)

        payload = {
            "ask_request_message": {
                "messages": {
                    "role": "user",          # fisso: l’input viene dall’utente
                    "content": msg           # il testo digitato
                }
            },
            "chat_state": {
                "chat_id": st.session_state.chat_state["chat_id"]  # persiste tra le    richieste
            }
        }

        headers = {"Content-Type": "application/json"}

        try:
            r = requests.post(API_URL.rstrip("/") + "/ask", headers=headers,    json=payload, timeout=60)
            r.raise_for_status()
            data = r.json()

            reply = data.get("text_output", "")
            new_cs = data.get("chat_state")

            # Leggi i campi del tuo response model
            if isinstance(new_cs, dict) and new_cs.get("chat_id"):
                st.session_state.chat_state["chat_id"] = new_cs["chat_id"]

        except requests.HTTPError as e:
            # Se pydantic rifiuta il payload, FastAPI risponde 422
            if r is not None and r.status_code == 422:
                reply = f"⚠️ 422 Unprocessable Entity: schema non conforme.\nDettagli:   {r.text}"
            else:
                reply = f"⚠️ Errore HTTP: {e}"
        except requests.ConnectionError:
            reply = "❌ Impossibile connettersi al backend: controlla l'URL."
        except requests.Timeout:
            reply = "⏳ Timeout dal backend."
        except Exception as e:
            reply = f"⚠️ Errore inatteso: {e}"

        st.chat_message("assistant").markdown(reply or "(risposta vuota)")
        st.session_state.messages.append({"role": "assistant", "content": reply or ""})

    # else:
    #     if not st.session_state.get("welcome_shown"):
    #         st.chat_message("assistant").markdown("Ciao! Chiedimi qualcosa su Technoprobe!")
    #         st.session_state.welcome_shown = True
    else:
        if not st.session_state.get("welcome_shown"):
            st.chat_message("assistant").markdown("👋 Ciao, sono il tuo assistente virtuale di Technoprobe.\nSono qui per offrirti supporto e rispondere a tutte le tue domande su probe cards, soluzioni di test e servizi. 😊\nIl mio obiettivo è rendere la tua esperienza più semplice e veloce, aiutandoti a trovare subito ciò che ti serve. 🔬")
            st.session_state.welcome_shown = True
else:
    st.stop()
