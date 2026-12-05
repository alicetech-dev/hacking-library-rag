import os
import fitz  # PyMuPDF
import io
import tempfile
import uuid
from dotenv import load_dotenv

# Cargar variables de entorno al inicio
load_dotenv()

from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException, status, APIRouter
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select
from typing import List
import json
from datetime import timedelta

import database
import models
from qdrant_client import models as qdrant_models
import orchestrator
import auth
import asyncio
from fastapi import BackgroundTasks, Request
import utils
import email_utils
import uuid
from datetime import datetime

# Gestor de tareas en memoria (prototipo). En producción usar Redis/Celery.
task_manager = {}

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Inicializo DB y Qdrant al arrancar
    database.init_db()
    orchestrator.init_qdrant()
    yield
    # Punto de cierre si más adelante necesito cleanup

app = FastAPI(lifespan=lifespan)

# --- Router de Autenticación ---
auth_router = APIRouter()

@auth_router.post("/register", response_model=models.User)
async def register_user(
    user: models.UserCreate, 
    background_tasks: BackgroundTasks,
    request: Request,
    session: Session = Depends(database.get_session)
):
    db_user = database.get_user_by_email(user.email, session)
    if db_user:
        raise HTTPException(status_code=400, detail="El email ya está registrado")
    
    hashed_password = auth.get_password_hash(user.password)
    
    # Generar token de verificación
    verification_token = str(uuid.uuid4())
    
    db_user = models.User(
        email=user.email, 
        hashed_password=hashed_password,
        verification_token=verification_token,
        is_verified=False
    )
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    
    # Enviar correo de verificación en segundo plano
    if APP_BASE_URL:
        base_url = f"{APP_BASE_URL.rstrip('/')}/static/auth.html"
    else:
        base_url = str(request.base_url).rstrip("/") + "/static/auth.html"
        
    background_tasks.add_task(
        email_utils.send_verification_email, 
        user.email, 
        verification_token, 
        base_url
    )
    
    return db_user

@auth_router.post("/verify-email")
async def verify_email(
    verification_request: models.EmailVerificationRequest,
    session: Session = Depends(database.get_session)
):
    statement = select(models.User).where(models.User.verification_token == verification_request.token)
    results = session.exec(statement)
    user = results.first()
    
    if not user:
        raise HTTPException(status_code=400, detail="Token de verificación inválido")
    
    user.is_verified = True
    user.verification_token = None  # Consumir el token
    session.add(user)
    session.commit()
    
    return {"message": "Email verificado exitosamente"}

@auth_router.post("/forgot-password")
async def forgot_password(
    reset_request: models.PasswordResetRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    session: Session = Depends(database.get_session)
):
    user = database.get_user_by_email(reset_request.email, session)
    if not user:
        # Por seguridad, no indicamos si el usuario existe o no
        return {"message": "Si el correo existe, se ha enviado un enlace de recuperación"}
    
    # Generar token de recuperación
    reset_token = str(uuid.uuid4())
    user.reset_token = reset_token
    user.reset_token_expires = datetime.utcnow() + timedelta(minutes=30)
    session.add(user)
    session.commit()
    
    # Enviar correo
    if APP_BASE_URL:
        base_url = f"{APP_BASE_URL.rstrip('/')}/static/auth.html"
    else:
        base_url = str(request.base_url).rstrip("/") + "/static/auth.html"

    background_tasks.add_task(
        email_utils.send_password_reset_email, 
        user.email, 
        reset_token, 
        base_url
    )
    
    return {"message": "Si el correo existe, se ha enviado un enlace de recuperación"}

@auth_router.post("/reset-password")
async def reset_password(
    reset_confirm: models.PasswordResetConfirm,
    session: Session = Depends(database.get_session)
):
    statement = select(models.User).where(models.User.reset_token == reset_confirm.token)
    results = session.exec(statement)
    user = results.first()
    
    if not user:
        raise HTTPException(status_code=400, detail="Token inválido o expirado")
    
    if user.reset_token_expires and user.reset_token_expires < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Token expirado")
    
    # Actualizar contraseña
    user.hashed_password = auth.get_password_hash(reset_confirm.new_password)
    user.reset_token = None
    user.reset_token_expires = None
    session.add(user)
    session.commit()
    
    return {"message": "Contraseña actualizada exitosamente"}

@auth_router.post("/token", response_model=models.Token)
async def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(database.get_session)
):
    user = database.get_user_by_email(form_data.username, session)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Verificar contraseña y actualizar hash si es necesario
    is_valid, new_hash = auth.verify_and_upgrade_password(form_data.password, user.hashed_password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Si se generó un nuevo hash (migración de bcrypt a argon2), actualizarlo
    if new_hash:
        database.update_user_password_hash(user.email, new_hash, session)
        print(f"✅ Migrado hash de contraseña para usuario {user.email} de bcrypt a Argon2")
    
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

# Incluir el router de autenticación en la app principal
app.include_router(auth_router, prefix="/auth", tags=["authentication"]) 

# Configuraciones por entorno
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "200"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
APP_BASE_URL = os.getenv("APP_BASE_URL", "")

# Montar el directorio estático para servir el frontend
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def get_auth():
    """Sirvo la página de autenticación (home)."""
    return FileResponse("static/auth.html")

@app.get("/dashboard")
async def get_dashboard():
    """Sirvo la aplicación principal (dashboard)."""
    return FileResponse("static/index.html")

@app.get("/api/health")
async def health_check():
    """Endpoint de salud para monitoreo."""
    return {"status": "ok"}

@app.get("/api/styles/syntax.css")
async def get_syntax_css():
    """Devuelve el CSS para el resaltado de sintaxis."""
    from fastapi.responses import Response
    css = utils.get_pygments_css(style='monokai')
    return Response(content=css, media_type="text/css")

@app.post("/api/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    description: str = Form(...),
    file: UploadFile = File(...),
    session: Session = Depends(database.get_session),
    current_user: dict = Depends(auth.get_current_user)
):
    """Subo un documento, disparo el procesamiento en background y devuelvo un task_id."""
    task_id = str(uuid.uuid4())
    
    # Guardo el archivo temporal antes de procesar
    try:
        max_bytes = MAX_UPLOAD_MB * 1024 * 1024
        received = 0
        original_name = os.path.basename(file.filename)
        if not original_name:
            raise HTTPException(status_code=400, detail="Nombre de archivo inválido")

        base_upload_dir = os.getenv("UPLOAD_DIR") or os.path.join(tempfile.gettempdir(), "qdrant_db_uploads")
        os.makedirs(base_upload_dir, exist_ok=True)
        
    # Uso un nombre temporal con task_id para evitar colisiones
        temp_stored_path = os.path.join(base_upload_dir, f"temp_{task_id}_{original_name}")

        with open(temp_stored_path, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)  # 1MB
                if not chunk:
                    break
                received += len(chunk)
                if received > max_bytes:
                    os.remove(temp_stored_path) # Limpiar archivo temporal
                    raise HTTPException(status_code=413, detail=f"Archivo excede el máximo permitido de {MAX_UPLOAD_MB}MB")
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al guardar el archivo temporal: {e}")

    # Lanzo la tarea en segundo plano
    background_tasks.add_task(
        process_document_background, 
        task_id, 
        description, 
        temp_stored_path, 
        original_name, 
        current_user['email']
    )

    # Registro el estado inicial de la tarea
    task_manager[task_id] = {"status": "pending", "progress": 0, "message": "Tarea en cola..."}

    return {"message": "El procesamiento del documento ha comenzado.", "task_id": task_id}


@app.get("/api/task-status/{task_id}")
async def get_task_status(task_id: str):
    """Consulta el estado de una tarea de procesamiento."""
    status = task_manager.get(task_id)
    if not status:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")
    return status


async def process_document_background(task_id: str, description: str, temp_path: str, original_name: str, user_email: str):
    """Proceso el documento en segundo plano y actualizo el progreso."""
    # Creo una sesión nueva de DB para el hilo de fondo
    session = next(database.get_session())
    
    try:
        task_manager[task_id] = {"status": "processing", "progress": 5, "message": "Iniciando..."}
        
        user = database.get_user_by_email(user_email, session)
        if not user:
            raise Exception("Usuario no encontrado en la tarea de fondo")

    # Creo el registro del documento en la DB
        doc = database.add_document(original_name, description, user.id, session)
        
    # Renombro el archivo temporal a su ruta final
        base_upload_dir = os.path.dirname(temp_path)
        final_path = os.path.join(base_upload_dir, f"{doc.id}_{original_name}")
        os.rename(temp_path, final_path)
        database.update_document_file_path(doc.id, final_path, session)
        
        task_manager[task_id] = {"status": "processing", "progress": 15, "message": "Extrayendo texto..."}

        # Extraigo el texto
        text = ""
        ext = os.path.splitext(original_name)[1].lower()
        if ext in (".pdf", ".epub"):
            with fitz.open(final_path) as pdf_doc:  # PDF/EPUB con PyMuPDF
                for page in pdf_doc:  # Recorro páginas
                    text += page.get_text()
        elif ext in (".md", ".markdown", ".txt"):
            with open(final_path, "rb") as sf:
                data = sf.read()
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError:
                    text = data.decode("latin-1", errors="replace")
        else:
            raise Exception("Tipo de archivo no soportado.")

        # Genero y guardo el Markdown
        md_path = os.path.join(base_upload_dir, f"{doc.id}.md")
        with open(md_path, "w", encoding="utf-8") as mf:
            mf.write(text)

        task_manager[task_id] = {"status": "processing", "progress": 40, "message": "Dividiendo en fragmentos (chunks)..."}

    # Divido el texto en chunks
        def create_chunks_with_metadata(text_content: str, chunk_size: int, chunk_overlap: int):
            from langchain_text_splitters import RecursiveCharacterTextSplitter
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                separators=["\n\n", "\n", " ", ""]
            )
            docs = text_splitter.create_documents([text_content])
            return [{"text": doc.page_content, "chunk_index": i} for i, doc in enumerate(docs)]

        chunks_with_meta = create_chunks_with_metadata(text, CHUNK_SIZE, CHUNK_OVERLAP)
        
        total_chunks = len(chunks_with_meta)
        task_manager[task_id] = {"status": "processing", "progress": 45, "message": f"Procesando {total_chunks} fragmentos..."}

        # Vectorizo y guardo en Qdrant (callback de progreso)
        def progress_update_callback(percentage, message):
            # Mapeo el progreso del orquestador al 45-95% del total
            mapped_progress = 45 + (percentage / 100) * 50
            task_manager[task_id] = {"status": "processing", "progress": int(mapped_progress), "message": message}

        orchestrator.upsert_chunks_to_qdrant(doc.id, user.id, chunks_with_meta, progress_callback=progress_update_callback)

        task_manager[task_id] = {"status": "completed", "progress": 100, "message": "¡Documento procesado con éxito!"}

    except Exception as e:
        task_manager[task_id] = {"status": "failed", "progress": 100, "message": f"Error: {e}"}
        # Limpio el archivo temporal si algo falló
        if os.path.exists(temp_path):
            os.remove(temp_path)
    finally:
        session.close()



@app.post("/api/search", response_model=models.SearchResponse)
async def search(request: models.SearchRequest, session: Session = Depends(database.get_session), current_user: dict = Depends(auth.get_current_user)):
    """Búsqueda semántica con ventana de contexto (±1). Devuelvo respuesta y contexto.
    Si se provee conversation_id, persisto mensajes (usuario y IA) en esa conversación.
    Si no, creo una nueva conversación y retorno su ID en la respuesta.
    """
    # Obtengo al usuario autenticado
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")

    # Validar/crear conversación
    conv_id = request.conversation_id
    if conv_id is not None:
        conv = database.get_conversation_by_id_and_user(conv_id, user.id, session)
        if not conv:
            raise HTTPException(status_code=404, detail="Conversación no encontrada")
    else:
        # título tentativo con primeros caracteres de la pregunta
        title = (request.query[:60] + '…') if len(request.query) > 60 else request.query or "Nueva conversación"
        conv = database.create_conversation(user.id, session, title=title)
        conv_id = conv.id

    # Guardar mensaje del usuario
    database.add_message(conv_id, 'user', request.query, session)
    
    # Busco anclas en Qdrant (payloads con chunk_index)
    anchor_payloads = orchestrator.search_qdrant(request.query, user.id, selected_doc_ids=request.selected_doc_ids)

    if not anchor_payloads:
        ai_answer = "No encontré información relevante en los documentos para responder a tu pregunta."
        # guardar igualmente respuesta IA para continuidad
        database.add_message(conv_id, 'ai', ai_answer, session)
        return models.SearchResponse(
            answer=ai_answer,
            context=[],
            conversation_id=conv_id
        )

    # Aplico ventana de contexto (±1) y deduplico por (document_id, chunk_index)
    context_window_payloads = {}
    window_size = 1

    for payload in anchor_payloads:
        # Valido campos esperados
        if 'chunk_index' not in payload or 'document_id' not in payload:
            # Compatibilidad con chunks antiguos sin chunk_index
            key = (payload.get('document_id', 0), payload.get('chunk_index', -1))
            context_window_payloads[key] = payload
            continue
            
        doc_id = payload['document_id']
        chunk_idx = payload['chunk_index']
        key = (doc_id, chunk_idx)
        context_window_payloads[key] = payload
        
        # Busco vecinos
        for offset in range(-window_size, window_size + 1):
            if offset == 0:  # Ya tenemos el chunk ancla
                continue
            neighbor_idx = chunk_idx + offset
            if neighbor_idx < 0:  # Evito índices negativos
                continue
            
            neighbor_key = (doc_id, neighbor_idx)
            if neighbor_key in context_window_payloads:
                continue
            
            # Búsqueda exacta del vecino por metadatos (scroll)
            try:
                res, _ = orchestrator.QDRANT_CLIENT.scroll(
                    collection_name=orchestrator.QDRANT_COLLECTION_NAME,
                    scroll_filter=qdrant_models.Filter(must=[
                        qdrant_models.FieldCondition(key="user_id", match=qdrant_models.MatchValue(value=user.id)),
                        qdrant_models.FieldCondition(key="document_id", match=qdrant_models.MatchValue(value=doc_id)),
                        qdrant_models.FieldCondition(key="chunk_index", match=qdrant_models.MatchValue(value=neighbor_idx))
                    ]),
                    limit=1
                )
                if res and res[0].payload:
                    context_window_payloads[neighbor_key] = res[0].payload
            except Exception as e:
                print(f"Advertencia: No se pudo recuperar chunk vecino {neighbor_idx}: {e}")

    # Ordeno y construyo el contexto final
    docs_chunks = {}
    for (doc_id, chunk_idx), payload in context_window_payloads.items():
        if doc_id not in docs_chunks:
            docs_chunks[doc_id] = []
        docs_chunks[doc_id].append((chunk_idx, payload))
    
    # Ordeno chunks dentro de cada documento
    context_chunks = []
    for doc_id in sorted(docs_chunks.keys()):
        sorted_chunks = sorted(docs_chunks[doc_id], key=lambda x: x[0])
        for _, payload in sorted_chunks:
            context_chunks.append(payload.get('text', ''))
    
    # Uno con un separador
    context_str = "\n---\n".join([chunk for chunk in context_chunks if chunk])

    # Construyo el prompt (contexto + pregunta)
    prompt = (
        "Eres un asistente de IA experto que ayuda a responder preguntas utilizando tanto el contexto específico "
        "proporcionado de los documentos del usuario como tu conocimiento general.\n\n"
        "INSTRUCCIONES:\n"
        "1. PRIORIZA la información del contexto específico proporcionado - esta es la información más relevante y actualizada\n"
        "2. Utiliza tu conocimiento general para enriquecer la respuesta, proporcionar explicaciones adicionales, "
        "ejemplos, y hacer conexiones que ayuden al usuario\n"
        "3. Si hay contradicciones entre el contexto y tu conocimiento general, da prioridad al contexto específico\n"
        "4. Si el contexto es insuficiente, complementa con tu conocimiento pero indica claramente qué partes "
        "provienen del contexto específico y cuáles de tu conocimiento general\n"
        "5. Si no hay contexto relevante, responde basándote en tu conocimiento general pero menciona que "
        "no encontraste información específica en los documentos proporcionados\n\n"
        f"--- CONTEXTO ESPECÍFICO DE DOCUMENTOS ---\n{context_str}\n\n"
        f"--- PREGUNTA DEL USUARIO ---\n{request.query}\n\n"
        "--- RESPUESTA ---"
    )

    # Pido respuesta al worker
    answer, raw = await orchestrator.get_ai_completion_with_raw(prompt)

    # Reparar tablas rotas en el markdown antes de guardar o renderizar
    # Esto soluciona el problema de bloques de código multilínea dentro de celdas de tabla
    answer = utils.fix_broken_tables(answer)

    # Guardar respuesta de la IA
    database.add_message(conv_id, 'ai', answer, session)

    # Renderizar respuesta a HTML
    answer_html = utils.render_markdown_to_html(answer)

    # Retornar respuesta final, contexto, id de conversación y debug crudo del modelo
    return models.SearchResponse(
        answer=answer, 
        answer_html=answer_html,
        context=context_chunks, 
        conversation_id=conv_id, 
        debug_raw=raw
    )


@app.get("/api/documents", response_model=List[models.DocumentResponse])
async def get_documents(session: Session = Depends(database.get_session), current_user: dict = Depends(auth.get_current_user)):
    """Endpoint para listar los documentos del usuario autenticado con metadatos para ordenar/filtrar."""
    import os, datetime
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    
    docs = database.list_user_documents(user.id, session)
    enriched = []
    for d in docs:
        size_bytes = None
        uploaded_at = None
        ext = None
        try:
            if d.original_filename and '.' in d.original_filename:
                ext = d.original_filename.rsplit('.', 1)[-1].lower()
            if d.file_path and os.path.isfile(d.file_path):
                st = os.stat(d.file_path)
                size_bytes = int(st.st_size)
                uploaded_at = datetime.datetime.fromtimestamp(int(st.st_mtime))
        except Exception:
            pass
        enriched.append(models.DocumentResponse(
            id=d.id,
            original_filename=d.original_filename,
            description=d.description or '',
            size_bytes=size_bytes,
            uploaded_at=uploaded_at,
            ext=ext
        ))
    return enriched

# === Conversaciones y Mensajes ===
@app.get("/api/conversations", response_model=List[models.ConversationResponse])
async def list_conversations(session: Session = Depends(database.get_session), current_user: dict = Depends(auth.get_current_user)):
    """Lista las conversaciones del usuario autenticado, ordenadas por actualización."""
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    convs = database.list_user_conversations(user.id, session)
    # Mapeo simple a modelos de respuesta
    return [models.ConversationResponse(id=c.id, title=c.title, created_at=c.created_at, updated_at=c.updated_at) for c in convs]

@app.post("/api/conversations", response_model=models.ConversationResponse)
async def create_conversation_endpoint(payload: models.ConversationCreate, session: Session = Depends(database.get_session), current_user: dict = Depends(auth.get_current_user)):
    """Crea una nueva conversación opcionalmente con título."""
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    conv = database.create_conversation(user.id, session, title=(payload.title or "Nueva conversación"))
    return models.ConversationResponse(id=conv.id, title=conv.title, created_at=conv.created_at, updated_at=conv.updated_at)

@app.get("/api/conversations/{conversation_id}/messages", response_model=List[models.MessageResponse])
async def list_messages(conversation_id: int, session: Session = Depends(database.get_session), current_user: dict = Depends(auth.get_current_user)):
    """Lista los mensajes de una conversación del usuario autenticado."""
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    msgs = database.list_messages_for_conversation(conversation_id, user.id, session)
    return [models.MessageResponse(role=m.role, content=m.content, created_at=m.created_at) for m in msgs]

@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation_endpoint(conversation_id: int, session: Session = Depends(database.get_session), current_user: dict = Depends(auth.get_current_user)):
    """Elimina una conversación del usuario autenticado y sus mensajes."""
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    ok = database.delete_conversation(conversation_id, user.id, session)
    if not ok:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")
    return {"message": "Conversación eliminada"}

@app.patch("/api/conversations/{conversation_id}", response_model=models.ConversationResponse)
async def update_conversation_endpoint(conversation_id: int, payload: models.ConversationUpdate, session: Session = Depends(database.get_session), current_user: dict = Depends(auth.get_current_user)):
    """Actualiza el título de una conversación (editable por el usuario dueño)."""
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    conv = database.update_conversation_title(conversation_id, user.id, payload.title, session)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")
    return models.ConversationResponse(id=conv.id, title=conv.title, created_at=conv.created_at, updated_at=conv.updated_at)


@app.delete("/api/document/{document_id}", status_code=200)
async def delete_document_endpoint(
    document_id: int,
    session: Session = Depends(database.get_session),
    current_user: dict = Depends(auth.get_current_user)
):
    """Endpoint completo para eliminar un documento y todos sus datos asociados."""
    # 1. Verificar usuario y obtener su ID
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no autenticado")

    # 2. Eliminar de la base de datos principal (SQL). Esta función ya verifica la propiedad.
    # Devuelve el objeto del documento para que podamos obtener las rutas de los archivos.
    doc = database.delete_document(document_id, user.id, session)

    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado o no tienes permisos para eliminarlo")

    # 3. Eliminar los vectores de Qdrant
    orchestrator.delete_document_from_qdrant(doc.id, user.id)

    # 4. Eliminar archivos físicos del disco para no dejar huérfanos
    files_to_delete = []
    if doc.file_path:
        files_to_delete.append(doc.file_path)
    
    # Añadir la ruta del archivo markdown asociado
    base_upload_dir = os.path.dirname(doc.file_path) if doc.file_path else (os.getenv("UPLOAD_DIR") or os.path.join(tempfile.gettempdir(), "qdrant_db_uploads"))
    md_path = os.path.join(base_upload_dir, f"{doc.id}.md")
    files_to_delete.append(md_path)

    for file_path in files_to_delete:
        try:
            if file_path and os.path.isfile(file_path):
                os.remove(file_path)
                print(f"Archivo físico eliminado: {file_path}")
        except OSError as e:
            # No detener el proceso si falla el borrado de un archivo, solo registrarlo
            print(f"ADVERTENCIA: No se pudo eliminar el archivo físico {file_path}. Error: {e}")

    return {"message": f"Documento {doc.id} y todos sus datos asociados han sido eliminados."}


@app.get("/api/download/{document_id}")
async def download_document(document_id: int, session: Session = Depends(database.get_session), current_user: dict = Depends(auth.get_current_user)):
    """Devuelve el archivo físico asociado al documento para descarga.
    Prioriza la ruta almacenada en la base de datos; si no existe, intenta la ruta legacy.
    Solo permite descargar documentos del usuario autenticado.
    """
    print(f"🔽 DOWNLOAD - Iniciando descarga para documento {document_id}")
    print(f"🔽 DOWNLOAD - Usuario autenticado: {current_user.get('email', 'N/A')}")
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    
    doc = database.get_user_document(document_id, user.id, session)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado o no tienes permisos para acceder a él")

    candidate_paths = []
    # 1) Ruta almacenada
    if getattr(doc, "file_path", None):
        candidate_paths.append(doc.file_path)
        print(f"📁 Download - Ruta almacenada: {doc.file_path}")
    
    # 2) Fallback legacy: uploads/{id}_{original_filename} bajo CWD o UPLOAD_DIR
    safe_name = os.path.basename(doc.original_filename)
    legacy_dirs = [
        os.path.join(os.getcwd(), "uploads"),
        os.getenv("UPLOAD_DIR") or os.path.join(tempfile.gettempdir(), "qdrant_db_uploads"),
    ]
    print(f"📁 Download - CWD: {os.getcwd()}")
    print(f"📁 Download - UPLOAD_DIR env: {os.getenv('UPLOAD_DIR')}")
    print(f"📁 Download - Temp dir: {tempfile.gettempdir()}")
    
    for d in legacy_dirs:
        legacy_path = os.path.join(d, f"{doc.id}_{safe_name}")
        candidate_paths.append(legacy_path)
        print(f"📁 Download - Legacy path: {legacy_path}")

    print(f"📁 Download - Rutas candidatas: {candidate_paths}")
    
    path_found = None
    for p in candidate_paths:
        if p and os.path.isfile(p):
            path_found = p
            print(f"✅ Download - Archivo encontrado: {p}")
            # Verificar permisos
            try:
                stat_info = os.stat(p)
                print(f"📊 Download - Permisos: {oct(stat_info.st_mode)[-3:]}")
                print(f"📊 Download - Propietario: {stat_info.st_uid}")
                print(f"📊 Download - Grupo: {stat_info.st_gid}")
                print(f"📊 Download - Tamaño: {stat_info.st_size} bytes")
            except Exception as perm_e:
                print(f"❌ Download - Error verificando permisos: {perm_e}")
            break
        else:
            if p:
                print(f"❌ Download - Archivo no existe: {p}")
                # Verificar si el directorio existe
                dir_path = os.path.dirname(p)
                if os.path.exists(dir_path):
                    print(f"📂 Download - Directorio existe: {dir_path}")
                    try:
                        files_in_dir = os.listdir(dir_path)[:5]  # Solo primeros 5
                        print(f"📂 Download - Archivos en directorio: {files_in_dir}")
                    except Exception as dir_e:
                        print(f"❌ Download - Error listando directorio: {dir_e}")
                else:
                    print(f"❌ Download - Directorio no existe: {dir_path}")

    if not path_found:
        raise HTTPException(status_code=404, detail="Archivo no encontrado en el servidor")

    # Determinar MIME por extensión del archivo original
    ext = os.path.splitext(doc.original_filename)[1].lower()
    mime_map = {
        ".pdf": "application/pdf",
        ".epub": "application/epub+zip",
        ".md": "text/markdown",
        ".markdown": "text/markdown",
        ".txt": "text/plain",
    }
    media_type = mime_map.get(ext, "application/octet-stream")

    return FileResponse(path=path_found, filename=doc.original_filename, media_type=media_type)


@app.get("/api/download_markdown/{document_id}")
async def download_document_markdown(document_id: int, session: Session = Depends(database.get_session), current_user: dict = Depends(auth.get_current_user)):
    """Devuelve la versión Markdown normalizada del documento.
    Si el archivo no existe aún (legacy), intenta generarlo a partir del original.
    Solo permite descargar documentos del usuario autenticado.
    """
    print(f"🔽 DOWNLOAD MD - Iniciando descarga MD para documento {document_id}")
    print(f"🔽 DOWNLOAD MD - Usuario autenticado: {current_user.get('email', 'N/A')}")
    user = database.get_user_by_email(current_user['email'], session)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    
    doc = database.get_user_document(document_id, user.id, session)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado o no tienes permisos para acceder a él")

    base_upload_dir = os.getenv("UPLOAD_DIR") or os.path.join(tempfile.gettempdir(), "qdrant_db_uploads")
    print(f"📁 Download MD - Base upload dir: {base_upload_dir}")
    
    try:
        os.makedirs(base_upload_dir, exist_ok=True)
        print(f"✅ Download MD - Directorio creado/verificado: {base_upload_dir}")
    except Exception as mkdir_e:
        print(f"❌ Download MD - Error creando directorio: {mkdir_e}")
        raise HTTPException(status_code=500, detail="Error creando directorio de trabajo")

    md_path = os.path.join(base_upload_dir, f"{doc.id}.md")
    print(f"📁 Download MD - Ruta MD: {md_path}")

    if not os.path.isfile(md_path):
        print(f"📁 Download MD - Archivo MD no existe, intentando generar...")
    else:
        print(f"✅ Download MD - Archivo MD existe")
        # Intentar generar a partir del original si tenemos su ruta
        source_path = getattr(doc, "file_path", None)
        if source_path and os.path.isfile(source_path):
            try:
                ext = os.path.splitext(doc.original_filename)[1].lower()
                text = ""
                if ext in (".pdf", ".epub"):
                    with fitz.open(source_path) as pdf_doc: # Abre el PDF/EPUB con fitz
                        for page in pdf_doc: # Itera directamente
                            text += page.get_text()
                elif ext in (".md", ".markdown", ".txt"):
                    with open(source_path, "rb") as sf:
                        data = sf.read()
                        try:
                            text = data.decode("utf-8")
                        except UnicodeDecodeError:
                            text = data.decode("latin-1", errors="replace")
                else:
                    text = ""
                if text:
                    with open(md_path, "w", encoding="utf-8") as mf:
                        mf.write(text)
            except Exception:
                pass

    if not os.path.isfile(md_path):
        raise HTTPException(status_code=404, detail="Markdown no disponible para este documento")

    # Nombre sugerido: basename del original con .md
    base_name = os.path.splitext(os.path.basename(doc.original_filename))[0] + ".md"
    return FileResponse(path=md_path, filename=base_name, media_type="text/markdown")
