import os
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
from knowledge_base import VectorKB


app = FastAPI(title="Embeddings Service", version="0.1.0")

# Configuration from environment variables
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "phase2_data")
CACHE_FILE = os.getenv("EMBEDDINGS_CACHE_FILE")
MODEL = os.getenv("EMBEDDINGS_MODEL")

# Initialize the knowledge base with cached embeddings (if available)
kb = None

@app.on_event("startup")
async def startup_event():
    global kb
    kb = await VectorKB.create(folder=DATA_DIR, model=MODEL, cache_file=CACHE_FILE)

class Query(BaseModel):
    text: str
    top_k: int = 3

@app.post("/get-context")
async def get_context(query: Query):
    """ Returns the most relevant sections for the given query """
    results = await kb.search(query.text, top_k=query.top_k)
    return {"chunks": results}