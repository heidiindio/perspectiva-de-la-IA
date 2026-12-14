# Practica #2 - Interfaz propia sobre AgentOS (Agno) con PgVector

Backend: Agno + AgentOS (FastAPI) + PostgreSQL/pgvector. Interfaz: Streamlit.

## Ejecucion
1. `docker compose up -d`                       # PostgreSQL + pgvector (puerto 5532)
2. `cp .env.example .env`  y coloca tu OPENAI_API_KEY
3. Backend:  `cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python main.py`
4. Interfaz: `cd frontend && pip install -r requirements.txt && streamlit run app.py`
5. API interactiva: http://localhost:7777/docs  |  UI: http://localhost:8501
