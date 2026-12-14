import time
import streamlit as st
from api import Api, ApiError

st.set_page_config(page_title="Asistente de Documentos", page_icon="📚", layout="wide")
ss = st.session_state
ss.setdefault("api", None)
ss.setdefault("sid", None)


# ======================= LOGIN / REGISTRO =======================
def pantalla_auth():
    st.title("📚 Asistente de Documentos")
    st.caption("Interfaz propia sobre la API REST de AgentOS (Agno)")
    tab_in, tab_up = st.tabs(["Iniciar sesión", "Registrarse"])
    with tab_in:
        u = st.text_input("Usuario", key="li_u")
        p = st.text_input("Contraseña", type="password", key="li_p")
        if st.button("Entrar", type="primary"):
            try:
                d = Api.login(u, p)
                ss.api = Api(d["access_token"], d["user_id"])
                st.rerun()
            except ApiError as e:
                st.error(str(e))
    with tab_up:
        u = st.text_input("Nuevo usuario (3-40 caracteres)", key="re_u")
        p = st.text_input("Nueva contraseña (mín. 6)", type="password", key="re_p")
        if st.button("Crear cuenta"):
            try:
                d = Api.register(u, p)
                ss.api = Api(d["access_token"], d["user_id"])
                st.rerun()
            except ApiError as e:
                st.error(str(e))


# ======================= CHAT =======================
def pagina_chat():
    api: Api = ss.api
    try:
        sesiones = api.list_sessions()
    except ApiError as e:
        st.error(f"No se pudo listar sesiones: {e}")
        sesiones = []

    with st.sidebar:
        if st.button("➕ Nueva conversación", use_container_width=True):
            ss.sid = api.create_session()["session_id"]
            st.rerun()
        st.subheader("Mis sesiones")
        for s in sesiones:
            sid, nombre = s["session_id"], s.get("session_name") or sid[:8]
            c1, c2 = st.columns([5, 1])
            if c1.button(("🟢 " if sid == ss.sid else "💬 ") + nombre[:28], key=f"o_{sid}", use_container_width=True):
                ss.sid = sid
                st.rerun()
            if c2.button("🗑", key=f"d_{sid}"):
                api.delete_session(sid)
                if ss.sid == sid:
                    ss.sid = None
                st.rerun()
        if ss.sid:
            st.divider()
            nuevo = st.text_input("Renombrar sesión actual", key=f"rn_{ss.sid}")
            if st.button("Renombrar") and nuevo.strip():
                api.rename_session(ss.sid, nuevo.strip())
                st.rerun()

    st.title("💬 Conversación")
    if not ss.sid:
        st.info("Crea o abre una sesión desde la barra lateral.")
        return

    for rol, texto in api.history(ss.sid):
        with st.chat_message(rol):
            st.markdown(texto)

    if prompt := st.chat_input("Pregunta sobre tus documentos..."):
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Pensando..."):
                try:
                    r = api.run(ss.sid, prompt)
                    st.markdown(r.get("content", ""))
                    if r.get("tools"):
                        with st.expander("🔧 Herramientas usadas"):
                            for t in r["tools"]:
                                st.code(f'{t.get("tool_name")}({t.get("tool_args")})')
                except ApiError as e:
                    st.error(str(e))
        # Si la sesion aun se llama "Nueva conversacion", nombrarla con la 1a pregunta
        actual = next((s for s in sesiones if s["session_id"] == ss.sid), {})
        if (actual.get("session_name") or "").startswith("Nueva"):
            api.rename_session(ss.sid, prompt[:40])
        st.rerun()


# ======================= DOCUMENTOS =======================
def pagina_docs():
    api: Api = ss.api
    st.title("📄 Base de conocimiento (PgVector)")
    with st.expander("Cargar documento", expanded=True):
        f = st.file_uploader("Archivo (PDF, TXT, MD, CSV, DOCX)")
        c1, c2, c3 = st.columns(3)
        chunker = c1.selectbox("Estrategia de chunking", ["RecursiveChunker", "FixedSizeChunker", "SemanticChunker", "DocumentChunker"])
        size = c2.number_input("Tamaño del chunk (caracteres)", 100, 5000, 800, 50)
        overlap = c3.number_input("Solapamiento", 0, 1000, 100, 10)
        if f and st.button("Procesar e indexar", type="primary"):
            try:
                r = api.upload(f, f.name, chunker, size, overlap)
                with st.spinner("Generando embeddings e indexando..."):
                    for _ in range(60):
                        s = api.content_status(r["id"])
                        if s["status"] in ("completed", "failed"):
                            break
                        time.sleep(1)
                (st.success if s["status"] == "completed" else st.error)(f"Estado: {s['status']} {s.get('status_message') or ''}")
            except ApiError as e:
                st.error(str(e))

    st.subheader("Documentos indexados")
    for c in api.contents():
        a, b, d = st.columns([5, 2, 1])
        a.write(f"**{c['name']}**")
        b.write(c["status"])
        if d.button("🗑", key=f"dc_{c['id']}"):
            api.delete_content(c["id"])
            st.rerun()

    st.subheader("Verificar recuperación")
    q = st.text_input("Consulta de prueba")
    k = st.slider("Pasajes a recuperar", 1, 10, 4)
    if q:
        for i, x in enumerate(api.search(q, k), 1):
            with st.container(border=True):
                st.caption(f"Pasaje {i} · {x.get('name')}")
                st.write(x["content"])


# ======================= ROUTER =======================
if not ss.api:
    pantalla_auth()
else:
    with st.sidebar:
        st.caption(f"👤 {ss.api.user_id}")
        pag = st.radio("Sección", ["Chat", "Documentos"], horizontal=True)
        if st.button("Cerrar sesión"):
            ss.api, ss.sid = None, None
            st.rerun()
        st.divider()
    pagina_chat() if pag == "Chat" else pagina_docs()
