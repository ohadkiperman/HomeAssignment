# Chat Bot Assignment 🧑‍⚕️💬

This project implements a **medical Q&A system** based on RAG (Retrieval-Augmented Generation) with integration to Azure OpenAI.  
The system is built using a microservices architecture:

- **embeddings_service** – Stores and retrieves embeddings  
- **q&a_service** – Handles Q&A logic using embeddings and LLM  
- **user_info_service** – Manages user information  
- **frontend** – User interface built with Streamlit  

---

## 🏗️ Architecture

The system is composed of four main services:

- **Frontend (Streamlit)** – The main user interface.  
- **Q&A Service (FastAPI)** – Responsible for Q&A logic.  
- **Embeddings Service (FastAPI)** – Handles embedding storage and retrieval.  
- **User Info Service (FastAPI)** – Manages user-related information.  
- **OpenAI / Azure OpenAI** – External LLM used for generating answers.  

### Data Flow:
1. The user interacts via the **Frontend**.  
2. The request is sent to the **Q&A Service**.  
3. The Q&A Service queries the **Embeddings Service** to fetch context.  
4. The Q&A Service queries the **User Info Service** for user data.  
5. The Q&A Service sends a request to **OpenAI / Azure OpenAI** and returns the response to the Frontend.  

---

## 📂 Project Structure
```bash
## 📂 Project Structure
Chat_Bot_Assignment/
├─ docker-compose.yml
├─ .env
├─ README.md
│
├─ embeddings_service/
│   ├─ Dockerfile
│   ├─ requirements.txt
│   ├─ main.py
│   └─ knowledge_base.py
│
├─ q&a_service/
│   ├─ Dockerfile
│   ├─ requirements.txt
│   ├─ main.py
│   ├─ kb.py
│   └─ prompts.py
│
├─ user_info_service/
│   ├─ Dockerfile
│   ├─ requirements.txt
│   └─ main.py
│
└─ frontend/
    ├─ Dockerfile
    ├─ requirements.txt
    ├─ app.py
    ├─ api.py
    └─ state.py

```

---

## 🛠️ Requirements
- Python 3.10+  
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)  
- OpenAI / Azure OpenAI API key  

---

## ⚙️ Setup (Local)

### Clone & Environment
```bash
git clone https://github.com/<your-org>/<your-repo>.git
cd Chat_Bot_Assignment
python -m venv .venv
source .venv/bin/activate    

cd embeddings_service
pip install -r requirements.txt
```

*Repeat for q&a_service, user_info_service, and frontend)*

### Configuration

Create a `.env` file in the project root based on `.env.example`.

Required values:
- `AZURE_OPENAI_ENDPOINT` – your Azure OpenAI endpoint
- `AZURE_OPENAI_API_KEY` – your Azure OpenAI key
- `AZURE_OPENAI_API_VERSION` – API version (keep `2024-10-21`)
- `AZURE_OPENAI_CHAT_DEPLOYMENT` – name of chat model deployment (e.g., `gpt-4o`)
- `AZURE_OPENAI_EMBED_DEPLOYMENT` – name of embeddings deployment (e.g., `ada-002-embeddings`)

Other values (`LOG_LEVEL`, `EMBEDDINGS_*`) can usually stay with their defaults.


### Run Locally

Start each service separately:

```bash
# Embeddings Service
cd embeddings_service
uvicorn main:app --reload --port 8000

# Q&A Service
cd q&a_service
uvicorn main:app --reload --port 8001

# User Info Service
cd user_info_service
uvicorn main:app --reload --port 8002

# Frontend
cd frontend
streamlit run app.py
```

## 🐳 Run with Docker

Build and run all services together:

```bash
docker-compose up --build
```




