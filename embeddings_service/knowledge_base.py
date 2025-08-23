import os ,re
import numpy as np
from bs4 import BeautifulSoup
from openai import  AsyncAzureOpenAI
from dotenv import load_dotenv
from sklearn.metrics.pairwise import cosine_similarity

# Load environment variables from .env
load_dotenv()

# Create Azure OpenAI client
client = AsyncAzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
)


def extract_tier_info(text, tier):
    """
     Extracts the text that follows the given tier (Gold/Silver/Bronze),
     until another tier appears or until the end of the text.
     """
    pattern = rf"{tier}:(.*?)(?=זהב:|כסף:|ארד:|$)"
    match = re.search(pattern, text)
    return match.group(1).strip() if match else text

class VectorKB:
    def __init__(self, folder="phase2_data", model="text-embedding-ada-002", cache_file="embeddings.npz"):
        self.model = model
        self.cache_file = cache_file
        self.embeddings = None
        self.chunks = None
        self.meta = None

    @classmethod
    async def create(cls, folder="phase2_data", model="text-embedding-ada-002", cache_file="embeddings.npz"):
        self = cls(model=model, cache_file=cache_file)

        if os.path.exists(cache_file):
            # Load from disk
            data = np.load(cache_file, allow_pickle=True)
            self.embeddings = data["embeddings"]
            self.chunks = data["chunks"].tolist()
            self.meta = data["meta"].tolist()
            print(f"[VectorKB] Loaded {len(self.chunks)} chunks from cache")
        else:
            self.chunks, self.embeddings, self.meta = await self._build_index(folder)
            # Build index and save to cache
            np.savez(cache_file, embeddings=self.embeddings, chunks=self.chunks, meta=self.meta)
            print(f"[VectorKB] Saved {len(self.chunks)} chunks to cache")
        return self

    async def _build_index(self, folder):
        chunks, meta = [], []

        for fname in os.listdir(folder):
            if not fname.endswith(".html"):
                continue

            with open(os.path.join(folder, fname), "r", encoding="utf-8") as f:
                soup = BeautifulSoup(f, "html.parser")

            # --- Paragraphs ---
            for i, p in enumerate(soup.find_all("p"), start=1):
                text = p.get_text(" ", strip=True)
                if text:
                    chunks.append(text)
                    meta.append({"file": fname, "type": "paragraph"})
            # --- Tables ---
            for table in soup.find_all("table"):
                # Each row separately
                for row in table.find_all("tr"):
                    cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
                    row_text = " | ".join(cells)
                    if row_text:
                        chunks.append(row_text)
                        meta.append({"file": fname, "type": "table_row"})

                    # Break down into cell level with tier classification
                    if len(cells) > 1:
                        service_name = cells[0]
                        for col_idx, cell_text in enumerate(cells[1:], start=1):
                            if not cell_text.strip():
                                continue

                            for tier in ["זהב", "כסף", "ארד"]:
                                if tier in cell_text:
                                    tier_info = extract_tier_info(cell_text,
                                                                  tier)
                                    flat_text = f"{service_name} | {tier} | {tier_info}"
                                    chunks.append(flat_text)
                                    meta.append({"file": fname, "type": "table_cell_tier", "col": col_idx, "tier": tier})
            # --- Lists ---
            for li in soup.find_all("li"):
                text = li.get_text(" ", strip=True)
                if text:
                    chunks.append(text)
                    meta.append({"file": fname, "type": "list_item"})
            # --- Special sections: Phone/Customer Service ---
            for h3 in soup.find_all("h3"):
                if "טלפון" in h3.get_text() or "שירות לקוחות" in h3.get_text():
                    ul = h3.find_next_sibling("ul")
                    if ul:
                        phone_html = h3.get_text(" ", strip=True) + " | " + ul.get_text(" ", strip=True)
                        chunks.append(phone_html)
                        meta.append({"file": fname, "type": "contact_info"})
        # Generate embeddings for all chunks at once (batch mode).
        # This is more efficient than sending one request per chunk,
        # since it reduces API calls and speeds up processing.
        resp = await client.embeddings.create(model=self.model, input=chunks)
        embeddings = np.array([d.embedding for d in resp.data], dtype="float32")

        return chunks, embeddings, meta

    async def search(self, query: str, top_k: int = 10, return_scores: bool = False):
        """
         Search for the most relevant chunks given a query using cosine similarity.
         """
        # Create embedding for the query
        emb = await client.embeddings.create(
            model=self.model,
            input=query
        )

        qvec = np.array(emb.data[0].embedding, dtype="float32").reshape(1, -1)
        print('query',query)
        similarity = cosine_similarity(self.embeddings, qvec)  # יצא מטריצה N×1
        similarity = similarity.flatten()

        top_idx = similarity.argsort()[::-1][:top_k]
        results = []
        for i in top_idx:
            if return_scores:
                results.append({
                    "file": self.meta[i]["file"],
                    "snippet": self.chunks[i],
                    "meta": self.meta[i],
                    "score": float(similarity[i])
                })
            else:
                results.append((self.meta[i], self.chunks[i]))
            if len(results) >= top_k:
                break
        return results





