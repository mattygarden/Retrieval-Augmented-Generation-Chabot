from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
from langchain.schema import Document
from typing_extensions import List, TypedDict, Annotated
from operator import add
from pydantic import BaseModel
from typing import Optional, Dict, Literal
from langgraph.graph import START, StateGraph, END
import datetime
import os
from utils import create_vector_db, build_graph
from scraping_functions import scrape, get_keywords

load_dotenv()
app = FastAPI()

api_key = os.getenv("GEMINI_API_KEY")

knowledge_base = create_vector_db()

graph = build_graph()

class ChatMessage(BaseModel):
    role: str
    message: str


class ChatState(BaseModel):
    chat_id: str


class ChatbotResponseMessage(BaseModel):
    text_output: str
    chat_state: ChatState


class Messages(BaseModel):
    role: str
    content: str


class AskRequestMessage(BaseModel):
    messages: Messages


class AskRequestBody(BaseModel):
    ask_request_message: AskRequestMessage
    chat_state: ChatState


class State(TypedDict):
    domanda: str
    contesto: List[Document] # or Annotated[List[Dict], add]
    risposta: str
    db: any


class PageAndUrl(BaseModel):
    page_and_url: str


kb_pages: List[Dict[str, str]] = []


@app.get("/")
def out_time():
    return datetime.datetime.now()



@app.post("/ask", response_model=ChatbotResponseMessage)
async def ask(payload: AskRequestBody):
    message_dict = payload.ask_request_message.model_dump()
    thread_id = payload.chat_state.chat_id
    config = {"configurable": {"thread_id": thread_id}}

    graph_input = {"domanda": message_dict["messages"]["content"],
                   "db": knowledge_base}
    
    try:
        result = await graph.ainvoke(graph_input, config = config)
    except Exception as e:
        raise HTTPException(status_code = 500, detail = str(e))
    
    return ChatbotResponseMessage(
        text_output =result["risposta"],
        chat_state = payload.chat_state)



@app.post("/scrape-url")
def scrape_and_update(payload: PageAndUrl):
    try:
        pagina, url = payload.page_and_url.split(",", 1)
        pagina = pagina.strip().lower()
        url = url.strip()
        if not pagina or not url:
            raise ValueError("Missing pagina or url")
    except ValueError:
        raise HTTPException(status_code=400, detail="Expected 'pagina, url' in page_and_url")

    if any(p["pagina"] == pagina and p["url"] == url for p in kb_pages):
        return {"message": "page already in the knowledge base", "pages": kb_pages}

    try:
        docs = scrape(url, pagina)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Scrape failed for {url}: {e!s}")

    try:
        docs_kw = get_keywords(docs)
        if not isinstance(docs_kw, list) or not docs_kw:
            raise TypeError("get_keywords returned empty or non-list")
        try:
            from langchain_core.documents import Document
        except Exception:
            from langchain.schema import Document
        if not isinstance(docs_kw[0], Document):
            raise TypeError(f"Expected LangChain Document, got {type(docs_kw[0])}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Keyword enrichment failed: {e!s}")

    try:
        knowledge_base.add_documents(docs_kw)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Adding documents failed: {e!s}")

    kb_pages.append({"pagina": pagina, "url": url})
    return {"message": "knowledge base updated", "pages": kb_pages}