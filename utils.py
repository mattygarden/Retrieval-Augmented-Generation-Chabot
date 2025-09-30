# from prompts import getkeywords_query_prompt, answer_prompt
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from dotenv import load_dotenv
import os
from langchain.schema import Document
from typing_extensions import List, TypedDict
from langchain_chroma import Chroma
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv
import os
from typing_extensions import TypedDict
from prompts import getkeywords_query_prompt, answer_prompt

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")


llm_keywords = ChatGoogleGenerativeAI(
    model = "gemini-2.5-flash-lite",
    temperature = 0,
    google_api_key = api_key)


llm_generation = ChatGoogleGenerativeAI(
    model = "gemini-2.5-flash",
    temperature = 0,
    google_api_key = api_key)


embeddings = GoogleGenerativeAIEmbeddings(
    # model = "models/embedding-001",
    model = "text-embedding-004",
    google_api_key = api_key)


class State(TypedDict):
    domanda: str
    contesto: List[Document]
    risposta: str
    db: any


def get_keyword_query(query):
    prompt = ChatPromptTemplate.from_template(getkeywords_query_prompt)
    messages = prompt.invoke({"query": query})
    response = llm_keywords.invoke(messages)
    lowered = response.content.lower()
    return lowered


def combined_retrieval(state: State):
    query = state["domanda"]
    database = state["db"]
    query_keywords = get_keyword_query(query)  # e.g. ["technoprobe", "fondazione"]

    def keyword_match(meta: dict) -> bool:
        keyword_str = (meta or {}).get("keywords", "")
        return any(w.lower() in keyword_str.lower() for w in query_keywords)

    # 1) Semantic search
    semantic_results = database.similarity_search(query=query, k=2)

    # 2) Broad search + keyword filter
    wide_results = database.similarity_search(query="", k=100)
    keyword_results = [d for d in wide_results if keyword_match(d.metadata)]

    # 3) Merge & dedupe while preserving Document objects
    def _key(doc: Document):
        # stable key from content + metadata (avoids unhashable dict)
        return (
            doc.page_content,
            tuple(sorted((doc.metadata or {}).items()))
        )

    seen = set()
    merged_docs: List[Document] = []
    for doc in (*semantic_results, *keyword_results):
        k = _key(doc)
        if k not in seen:
            seen.add(k)
            merged_docs.append(doc)

    return {"contesto": merged_docs}


def generate(state: State):
    docs_content = "\n\n".join(doc.page_content for doc in state["contesto"])
    prompt = ChatPromptTemplate.from_template(answer_prompt)
    messages = prompt.invoke({
        "domanda": state["domanda"],
        "contesto": docs_content})
    
    response = llm_generation.invoke(messages)
    return {"risposta": response.content}


def build_graph():
    builder = StateGraph(State).add_sequence([combined_retrieval, generate])
    builder.add_edge(START, "combined_retrieval")
    builder.add_edge("generate", END)
    return builder.compile()


def create_vector_db():
    vector_store = Chroma(
        collection_name = "Knowledge_base_Technoprobe",
        embedding_function = embeddings)
    
    return vector_store
