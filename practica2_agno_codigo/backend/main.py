from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from agno.agent import Agent
from agno.db.postgres import PostgresDb
from agno.knowledge.knowledge import Knowledge
from agno.models.openai import OpenAIChat
from agno.os import AgentOS
from agno.tools.duckduckgo import DuckDuckGoTools
from agno.vectordb.pgvector import PgVector, SearchType

import auth
from config import DB_URL
from embedder import get_embedder

# ---------- Base de datos (sesiones, memoria, contenidos) ----------
db = PostgresDb(db_url=DB_URL, session_table="agent_sessions", knowledge_table="knowledge_contents")

# ---------- Base vectorial real: PostgreSQL + pgvector ----------
vector_db = PgVector(
    table_name="documentos_rag",
    db_url=DB_URL,
    embedder=get_embedder(),
    search_type=SearchType.hybrid,
)
knowledge = Knowledge(name="Documentos del usuario", vector_db=vector_db, contents_db=db, max_results=5)

# ---------- Agente ----------
asistente = Agent(
    id="asistente-rag",
    name="Asistente de Documentos",
    model=OpenAIChat(id="gpt-4o-mini"),
    description="Asistente que responde usando los documentos cargados y la web.",
    instructions=[
        "Responde siempre en espanol.",
        "Busca primero en la base de conocimiento y responde solo con lo que encuentres alli.",
        "Indica de que documento proviene la informacion.",
        "Si la base de conocimiento no tiene la respuesta, usa la busqueda web y aclaralo.",
        "Si no sabes algo, dilo; no inventes datos.",
    ],
    knowledge=knowledge,
    search_knowledge=True,
    tools=[DuckDuckGoTools()],
    db=db,
    add_history_to_context=True,
    num_history_runs=5,
    markdown=True,
)

# ---------- App base (login/registro) + AgentOS ----------
base_app = FastAPI(title="Practica 2 - API propia + AgentOS")
base_app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
base_app.include_router(auth.router)

PUBLICAS = ("/auth/", "/docs", "/openapi.json", "/redoc", "/health")


@base_app.middleware("http")
async def exigir_token(request: Request, call_next):
    if request.method == "OPTIONS" or request.url.path.startswith(PUBLICAS):
        return await call_next(request)
    header = request.headers.get("authorization", "")
    try:
        user = auth.decode_token(header.removeprefix("Bearer ").strip())
    except Exception:
        return JSONResponse({"detail": "Token invalido o ausente"}, status_code=401)
    uid = request.query_params.get("user_id")
    if uid and uid != user:
        return JSONResponse({"detail": "user_id no coincide con el token"}, status_code=403)
    return await call_next(request)


agent_os = AgentOS(agents=[asistente], knowledge=[knowledge], base_app=base_app)
app = agent_os.get_app()

if __name__ == "__main__":
    agent_os.serve(app="main:app", host="0.0.0.0", port=7777, reload=False)
