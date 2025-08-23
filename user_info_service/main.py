from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Literal, Dict, Any
import os, uuid, logging, asyncio
from dotenv import load_dotenv
from openai import AsyncAzureOpenAI

app = FastAPI(title="User Info Service", version="0.1.0")

# Load environment variables
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))
AZURE_OPENAI_CHAT_DEPLOYMENT = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT")

# Create Azure OpenAI client
client = AsyncAzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
)

os.makedirs("logs", exist_ok=True)

# Logging configuration
logging.basicConfig(
    filename="logs/user_info.log",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(correlation_id)s | %(message)s"
)

logger = logging.getLogger("user_info")


class ContextFilter(logging.Filter):
    """Ensures every log record has a correlation_id attribute."""
    def filter(self, record):
        if not hasattr(record, "correlation_id"):
            record.correlation_id = "-"
        return True

logger.addFilter(ContextFilter())


# ==== MODELS ====
class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str

class CollectInfoRequest(BaseModel):
    conversation: List[Message]

class CollectInfoResponse(BaseModel):
    bot_response: str
    user_info: Dict[str, Any] | None = None
    correlation_id: str

# ==== Helper functions ====
async def ask_openai(messages):
    """Send messages to Azure OpenAI and return the assistant's reply."""
    # def _call_openai():
    #     return client.chat.completions.create(
    #             model=AZURE_OPENAI_CHAT_DEPLOYMENT,
    #             messages=messages,
    #             max_tokens=200,)
    # response = await asyncio.to_thread(_call_openai)
    # return response.choices[0].message.content
    response = await client.chat.completions.create(
            model=AZURE_OPENAI_CHAT_DEPLOYMENT,
            messages=messages,
            max_tokens=200,)
    return response.choices[0].message.content

# ==== ENDPOINTS ====
@app.post("/collect_info", response_model=CollectInfoResponse)
async def collect_info(req: CollectInfoRequest):
    """
    Collects user profile information step by step using LLM prompts.
    The assistant will validate and confirm details before returning.
    """
    correlation_id = str(uuid.uuid4())

    system_prompt = """
You are a bilingual (Hebrew/English) intake assistant for Israeli health funds (קופות חולים).
Your job is to collect and validate EXACTLY these fields:

- first_name, last_name
- id_number (string of exactly 9 digits)
- gender ('M'|'F' or 'ז'|'נ')
- age (0–120)
- hmo_name ('מכבי'|'מאוחדת'|'כללית' OR 'Maccabi'|'Meuhedet'|'Clalit')
- hmo_card_number (9 digits)
- membership_tier ('זהב'|'כסף'|'ארד' OR 'Gold'|'Silver'|'Bronze')

### Rules
- Mirror the user's language (Heb/Eng).
- Always ask for **3 fields together** (e.g., first_name + last_name + id_number, or gender + age + hmo_name).
- If user input is unclear or invalid → re-ask for that field only.
- Validate each field, do not continue until all are valid.

### When ALL fields are valid:
1. Show the user a short, friendly **summary in natural language** of all the details you collected.  
   Example (in Hebrew):
   "מעולה, הנה מה שרשמתי: יוסי כהן, גיל 35, גבר, חבר במכבי, מסלול זהב, מספר כרטיס 123456789."  

2. **Always end your reply** with a JSON block on a single line, inside ```json ... ``` fences, exactly in this format:

```json
{"event":"READY_TO_CONFIRM","profile":{
  "first_name":"...","last_name":"...","id_number":"...","gender":"...",
  "age":0,"hmo_name":"...","hmo_card_number":"...","membership_tier":"..."
}}"""

    try:
        logger.info("📩 Incoming request to collect_info",
                    extra={"correlation_id": correlation_id})

        system_prompt = system_prompt
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend([m.dict() for m in req.conversation])

        await asyncio.sleep(5)

        ai_reply = await ask_openai(messages)

        logger.info("✅ OpenAI response generated successfully",
                    extra={"correlation_id": correlation_id})

        return CollectInfoResponse(
            bot_response=ai_reply,
            user_info=None,
            correlation_id=correlation_id,
        )

    except Exception as e:
        logger.error(f"❌ Error in collect_info: {e}",
                     extra={"correlation_id": correlation_id})
        raise