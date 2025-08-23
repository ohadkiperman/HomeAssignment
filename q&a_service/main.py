from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Literal, Dict, Any
import uuid, os, json ,logging
from dotenv import load_dotenv
from openai import AsyncAzureOpenAI
from prompts import QA_SYSTEM_PROMPT ,EXPAND_PROMPT
import requests


app = FastAPI(title="Q&A service", version="0.1.0")
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Logs directory
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

# Load environment variables
load_dotenv(os.path.join(BASE_DIR, ".env"))
AZURE_OPENAI_CHAT_DEPLOYMENT = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT")

# URL of the embeddings service endpoint
EMBEDDINGS_URL = os.getenv("EMBEDDINGS_URL")

# Create Azure OpenAI client
client = AsyncAzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
)

os.makedirs(LOG_DIR, exist_ok=True)

# Basic logging config
logging.basicConfig(
    filename=os.path.join(LOG_DIR, "q&a_service.log"),
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger("q&a_service")

class ContextFilter(logging.Filter):
    """Ensures every log record has a correlation_id attribute."""
    def filter(self, record):
        if not hasattr(record, "correlation_id"):
            record.correlation_id = "-"
        return True

logger.addFilter(ContextFilter())
# ==== MODELS ====
# Single chat message schema
class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str

# Incoming chat request
class ChatRequest(BaseModel):
    phase: Literal["info", "qa"]        # שלב: איסוף מידע או שאלות/תשובות
    messages: List[Message]             # ההיסטוריה כולה
    user_info: Dict[str, Any] | None = None

# Chat response
class ChatResponse(BaseModel):
    reply: str
    correlation_id: str

# ==== Helper functions ====
async def ask_openai(messages: List[Dict[str, str]]) -> str:
    """Send the composed message list to Azure OpenAI and return the reply text."""
    response = await client.chat.completions.create(
        model=AZURE_OPENAI_CHAT_DEPLOYMENT,
        messages=messages,   # שולחים את כל ההיסטוריה, לא רק את ההודעה האחרונה
        max_tokens=200,
    )
    return response.choices[0].message.content

def last_user_message(messages):
    """Return the latest user message content from the history."""
    for m in reversed(messages):
        if m.role == "user":
            return m.content
    return ""

async def expand_query(query):
    """Use a system prompt to expand/enrich the user's query before retrieval."""

    resp = await client.chat.completions.create(
        model=AZURE_OPENAI_CHAT_DEPLOYMENT,
        messages=[
            {"role": "system", "content": EXPAND_PROMPT},
            {"role": "user", "content": query}
        ]
    )
    return resp.choices[0].message.content.strip()

async def summarize_history(messages: List[Dict[str, str]]) -> str:
    """Summarize the existing conversation history into a short paragraph (Hebrew prompt)."""
    history_text = "\n".join([f"{m['role']}: {m['content']}" for m in messages])

    resp = await client.chat.completions.create(
        model=AZURE_OPENAI_CHAT_DEPLOYMENT,
        messages=[
            {"role": "system", "content": "סכם את ההיסטוריה הבאה בעברית בפסקה קצרה וברורה."},
            {"role": "user", "content": history_text}
        ],
        max_tokens=200,
    )
    return resp.choices[0].message.content.strip()
# ==== ENDPOINTS ====
@app.post("/Q&A", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """Main Q&A endpoint: expands query, retrieves context, composes prompt, asks OpenAI."""

    correlation_id = str(uuid.uuid4())

    try:
        logger.info(f"📩 Incoming QA request | correlation_id={correlation_id}")

        # ---------- QA ----------
        # 1) latest user message
        user_q = last_user_message(req.messages)
        logger.info(f"❓ User question: {user_q[:50]}...| correlation_id={correlation_id}")
        # Expand user question with user profile (if any) and then via LLM
        user_q_ex = f"{req.user_info}\nשאלה: {user_q}"
        user_q_ex = await expand_query(user_q_ex)
        logger.info(f"🔎 Expanded query: {user_q_ex[:80]}...| correlation_id={correlation_id}")
        # Call embeddings/KB service to retrieve top-k context
        logger.info(f"📤 Sending query to KB service | url={EMBEDDINGS_URL} | query={user_q_ex[:80]}...")
        resp = requests.post(EMBEDDINGS_URL, json={"text": user_q_ex, "top_k": 10})
        logger.info(f"📥 Response {resp.status_code} from KB service")
        resp.raise_for_status()
        hits = resp.json()["chunks"]
        print(hits)
        logger.info(f"📚 Found {len(hits)} hits in KB| correlation_id={correlation_id}")
        # Build context block from the retrieved hits
        context = ("\n\n".join([f"[{i + 1}] file={fn}\n{snip}" for i, (fn, snip) in enumerate(hits)])
                   if hits else "(no matching context found)")
        # System prompt with user profile
        profile_str = json.dumps(req.user_info or {}, ensure_ascii=False)
        sys_prompt = QA_SYSTEM_PROMPT.format(user_profile=profile_str)
        # Summarize previous conversation (Hebrew prompt retained)
        summary = await summarize_history([m.dict() for m in req.messages])
        # Compose final messages for the LLM
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": f"""
                        --- תקציר שיחה קודם ---
                        {summary}

                        --- קונטקסט מה־KB ---
                        {context}

                        --- פרטי משתמש ---
                        {req.user_info}

                        --- שאלה ---
                        {user_q_ex}

                        אם אין תשובה בקונטקסט – תגיד 'לא נמצא מידע בבסיס הידע'.
                    """}
        ]

        #
        # print("\n=== Final Prompt (QA) ===")
        # for m in messages:
        #     print(m["role"].upper(), ":", m["content"][:], "...")

        ai_reply = await ask_openai(messages)
        logger.info(f"✅ OpenAI response generated successfully| correlation_id={correlation_id}")


        return ChatResponse(reply=ai_reply, correlation_id=correlation_id)
    except Exception as e:
        logger.error(f"❌ Error in QA service: {e}| correlation_id={correlation_id}")

        raise
