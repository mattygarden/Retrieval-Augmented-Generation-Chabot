from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from dotenv import load_dotenv
import os
from langchain.schema import Document
import requests
from bs4 import BeautifulSoup
from langchain_text_splitters import TokenTextSplitter
from prompts import getkeywords_prompt

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")


llm_keywords = ChatGoogleGenerativeAI(
    model = "gemini-2.5-flash-lite",
    temperature = 0,
    google_api_key = api_key)


embeddings = GoogleGenerativeAIEmbeddings(
    # model = "models/embeddings-001",
    model = "text-embedding-004",
    google_api_key = api_key)


splitter = TokenTextSplitter(
    chunk_size = 300,
    chunk_overlap = 60)


def scrape(url, page):
    response = requests.get(url)
    soup = BeautifulSoup(response.text, "html.parser")
    
    for sel in ['div[class*="cookie"]', 'div[class*="banner"]', 'div[class*="footer"]', 'header', 'nav', 'aside']:
        for el in soup.select(sel):
            el.decompose()
    
    tags = soup.find_all(["h1", "h2", "p"])

    output_parts = []
    for tag in tags:
        if tag.name in {"h1", "h2", "p"}:
            output_parts.append(tag.get_text(strip = True))
    
    raw_text = " ".join(output_parts).strip()
    chunks_aut = splitter.split_text(raw_text)
    docs_aut = [Document(page_content = para, metadata = {"pagina": f"{page}"}) for para in chunks_aut]

    return docs_aut


prompt_keywords = ChatPromptTemplate.from_template(getkeywords_prompt)

def get_keywords(docs):
    for doc in docs:
        content = doc.page_content
        prompt = prompt_keywords

        messages = prompt.invoke({"content": content})
        response = llm_keywords.invoke(messages)
        lowered_keywords = response.content.lower()
        doc.metadata["keywords"] = lowered_keywords
    
    return docs