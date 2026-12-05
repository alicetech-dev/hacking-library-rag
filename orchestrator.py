import os
import httpx
import uuid
from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()

# Cargo el modelo de embeddings una sola vez (se descarga la primera vez)
print("Cargando el modelo de embedding local...")
EMBEDDING_MODEL = SentenceTransformer(os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2"))
print("Modelo de embedding cargado exitosamente.")

# Configuro Qdrant (valores por defecto de desarrollo)
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_COLLECTION_NAME = os.getenv("QDRANT_COLLECTION_NAME", "ctf_documents")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")  # Opcional, útil si el endpoint requiere autenticación

# Uso HTTP (prefer_grpc=False) para compatibilidad con túneles/HTTPs
QDRANT_CLIENT = QdrantClient(
    url=QDRANT_URL,
    api_key=QDRANT_API_KEY,
    timeout=float(os.getenv("QDRANT_TIMEOUT_SECONDS", "120")),
    prefer_grpc=False
)


def get_embedding(text: str) -> list[float]:
    """Genero el embedding del texto con el modelo local."""
    return EMBEDDING_MODEL.encode(text).tolist()


def _extract_ai_text(ai) -> str | None:
    """Extraigo texto de respuestas heterogéneas del worker/modelo."""
    if ai is None:
        return None
    if isinstance(ai, str):
        s = ai.strip()
        return s if s else None
    if isinstance(ai, dict):
        # Campos directos comunes
        for k in ("response", "output_text", "text", "answer"):
            v = ai.get(k)
            if isinstance(v, str) and v.strip():
                return v
        # OpenAI-like choices
        choices = ai.get("choices")
        if isinstance(choices, list) and choices:
            ch0 = choices[0]
            if isinstance(ch0, dict):
                msg = ch0.get("message")
                if isinstance(msg, dict):
                    content = msg.get("content")
                    if isinstance(content, str) and content.strip():
                        return content
                txt = ch0.get("text")
                if isinstance(txt, str) and txt.strip():
                    return txt
        # data[0].text / data[0].output_text
        data = ai.get("data")
        if isinstance(data, list) and data:
            d0 = data[0]
            if isinstance(d0, dict):
                for k in ("text", "output_text"):
                    v = d0.get(k)
                    if isinstance(v, str) and v.strip():
                        return v
        # output[].content[].text (Cloudflare)
        output = ai.get("output")
        if isinstance(output, list) and output:
            collected = []
            for item in output:
                if isinstance(item, dict):
                    # Filtrar reasoning si existe
                    if item.get("type") == "reasoning":
                        continue
                    content = item.get("content")
                    if isinstance(content, list):
                        for seg in content:
                            if isinstance(seg, dict):
                                # Filtrar reasoning_text si existe
                                if seg.get("type") == "reasoning_text":
                                    continue
                                t = seg.get("text")
                                if isinstance(t, str) and t:
                                    collected.append(t)
            if collected:
                text = "".join(collected).strip()
                return text if text else None
        # content[] at root
        content = ai.get("content")
        if isinstance(content, list):
            collected = []
            for seg in content:
                if isinstance(seg, dict):
                    t = seg.get("text")
                    if isinstance(t, str) and t:
                        collected.append(t)
            if collected:
                text = "".join(collected).strip()
                return text if text else None
    # Array simple de objetos con .text
    if isinstance(ai, list) and ai:
        first = ai[0]
        if isinstance(first, dict):
            t = first.get("text")
            if isinstance(t, str) and t.strip():
                return t
    return None


async def get_ai_completion_with_raw(prompt: str):
    """Pido respuesta al worker y devuelvo (answer, raw)."""
    worker_url = os.getenv("WORKER_URL")
    if not worker_url:
        return "Error: WORKER_URL no está configurado.", None

    payload = {"messages": [{"role": "user", "content": prompt}]}
    worker_model = os.getenv("WORKER_MODEL")
    if worker_model:
        payload["model"] = worker_model
    headers = {}
    worker_api_key = os.getenv("WORKER_API_KEY")
    if worker_api_key:
        # Soporte opcional de autenticación para el worker
        headers["Authorization"] = f"Bearer {worker_api_key}"

    async with httpx.AsyncClient(timeout=float(os.getenv("WORKER_TIMEOUT_SECONDS", "300"))) as client:
        try:
            response = await client.post(worker_url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            # Algunos workers devuelven {response: str}, otros {answer: str}
            answer = data.get("response") or data.get("answer")
            raw = data.get("raw")
            # Si no hay answer pero tenemos raw o una estructura directamente, intentamos extraer
            if not (isinstance(answer, str) and answer.strip()):
                extracted = None
                if raw is not None:
                    extracted = _extract_ai_text(raw)
                if not extracted:
                    extracted = _extract_ai_text(data)
                answer = extracted or "Error: No se recibió una respuesta válida."
            return answer, raw
        except httpx.HTTPStatusError as e:
            # Intentar recuperar texto del cuerpo de error del worker (que puede incluir raw)
            status = e.response.status_code if e.response is not None else "?"
            raw = None
            answer = None
            try:
                if e.response is not None:
                    # Intentar parsear JSON completo del error
                    err_json = e.response.json()
                    raw = err_json.get("raw") if isinstance(err_json, dict) else None
                    # Primero intentamos extraer del raw
                    if raw is not None:
                        answer = _extract_ai_text(raw)
                    # Si no, intentamos extraer directamente del JSON de error por si vino el objeto del modelo ahí
                    if not answer:
                        answer = _extract_ai_text(err_json)
            except Exception:
                pass
            if answer:
                return answer, raw
            # Si no pudimos extraer, devolvemos el mensaje con un fragmento del body
            body_snippet = None
            try:
                body_snippet = e.response.text[:300] if e.response is not None else None
            except Exception:
                body_snippet = None
            return f"Error al contactar el worker de IA: HTTP {status}. {body_snippet if body_snippet else ''}".strip(), None
        except Exception as e:
            return f"Error al contactar el worker de IA: {e}", None

async def get_ai_completion(prompt: str) -> str:
    """Compat: solo la respuesta textual (sin raw)."""
    answer, _ = await get_ai_completion_with_raw(prompt)
    return answer


def upsert_chunks_to_qdrant(document_id: int, user_id: int, chunks_with_meta: list[dict], progress_callback: callable = None):
    """Vectorizo y upserto en lotes; reporto progreso. Tamaños y reintentos por variables de entorno."""
    import time

    qdrant_batch_size = int(os.getenv("UPSERT_BATCH_SIZE", "32"))
    embedding_batch_size = int(os.getenv("EMBEDDING_BATCH_SIZE", "64"))
    max_retries = int(os.getenv("UPSERT_MAX_RETRIES", "3"))
    base_sleep_ms = int(os.getenv("UPSERT_BASE_SLEEP_MS", "200"))

    total_chunks = len(chunks_with_meta)
    chunks_saved = 0  # Contador de chunks guardados en Qdrant
    pending_qdrant_points: list[models.PointStruct] = []

    def flush_to_qdrant(points_batch: list[models.PointStruct]):
        nonlocal chunks_saved
        if not points_batch:
            return
        attempt = 0
        while True:
            try:
                QDRANT_CLIENT.upsert(
                    collection_name=QDRANT_COLLECTION_NAME,
                    points=points_batch,
                    wait=True
                )
                # Actualizar contador y notificar progreso después de guardar
                chunks_saved += len(points_batch)
                if progress_callback:
                    progress_percentage = (chunks_saved / total_chunks) * 100
                    progress_callback(progress_percentage, f"Guardando en base de datos: {chunks_saved}/{total_chunks} fragmentos")
                return
            except Exception as e:
                attempt += 1
                if attempt > max_retries:
                    print(
                        f"ADVERTENCIA: Fallaron los upserts a Qdrant tras {max_retries} reintentos. " +
                        f"URL: {QDRANT_URL}. Último error: {e}"
                    )
                    # No lanzar excepción, solo registrar y continuar si es posible
                    return
                sleep_s = (base_sleep_ms / 1000.0) * (2 ** (attempt - 1))
                time.sleep(sleep_s)

    # Fase 1: genero todos los embeddings (reporto 0-50%)
    if progress_callback:
        progress_callback(0, f"Generando embeddings para {total_chunks} fragmentos...")
    
    all_points = []
    for i in range(0, total_chunks, embedding_batch_size):
        batch_chunks_meta = chunks_with_meta[i:i + embedding_batch_size]
        texts_to_embed = [chunk["text"] for chunk in batch_chunks_meta]

    # Genero embeddings del lote en una sola llamada
        batch_embeddings = EMBEDDING_MODEL.encode(texts_to_embed).tolist()

    # Reporto progreso de generación (0-50%)
        if progress_callback:
            processed_chunks = i + len(batch_chunks_meta)
            progress_percentage = (processed_chunks / total_chunks) * 50  # 0-50%
            progress_callback(progress_percentage, f"Generando embeddings: {processed_chunks}/{total_chunks}")

    # Creo PointStruct por chunk
        for j, chunk_meta in enumerate(batch_chunks_meta):
            embedding = batch_embeddings[j]
            point_id = str(uuid.uuid4())
            
            payload = {
                "document_id": document_id,
                "user_id": user_id,
                "text": chunk_meta["text"],
                "chunk_index": chunk_meta["chunk_index"]
            }
            
            all_points.append(models.PointStruct(
                id=point_id,
                vector=embedding,
                payload=payload
            ))

    # Fase 2: guardo en Qdrant en lotes (reporto 50-100%)
    if progress_callback:
        progress_callback(50, "Iniciando guardado en base de datos...")
    
    for i in range(0, len(all_points), qdrant_batch_size):
        batch = all_points[i:i + qdrant_batch_size]
        flush_to_qdrant(batch)


def search_qdrant(query: str, user_id: int, selected_doc_ids: list[int] | None = None) -> list[dict]:
    """Busco en Qdrant los fragmentos más relevantes filtrando por usuario (y opcionalmente por documentos)."""
    try:
        must_conditions = [
            models.FieldCondition(
                key="user_id",
                match=models.MatchValue(value=user_id)
            )
        ]

        if selected_doc_ids:
            must_conditions.append(
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchAny(any=selected_doc_ids)
                )
            )

        final_filter = models.Filter(must=must_conditions)

        query_vector = get_embedding(query)
        search_result = QDRANT_CLIENT.search(
            collection_name=QDRANT_COLLECTION_NAME,
            query_vector=query_vector,
            query_filter=final_filter,
            limit=10,  # Devolver los 10 resultados más relevantes
            with_payload=True
        )
        # Devolver los payloads completos para tener acceso a chunk_index y document_id
        return [hit.payload for hit in search_result if hit.payload]
    except Exception as e:
        print(
            "ADVERTENCIA: Falló la búsqueda en Qdrant. "
            f"URL: {QDRANT_URL}. Devolveremos sin contexto.\n"
            f"Detalle del error: {e}"
        )
        return []


def init_qdrant():
    """Inicializo la colección en Qdrant y creo índices si faltan."""
    try:
        collection_info = QDRANT_CLIENT.get_collection(collection_name=QDRANT_COLLECTION_NAME)
        print("La colección de Qdrant ya existe.")
        
        # Verificar y crear índice para user_id si no existe
        try:
            QDRANT_CLIENT.create_payload_index(
                collection_name=QDRANT_COLLECTION_NAME,
                field_name="user_id",
                field_schema=models.PayloadSchemaType.INTEGER
            )
            print("✅ Índice creado para campo user_id")
        except Exception as idx_error:
            # El índice puede ya existir, no es error crítico
            if "already exists" in str(idx_error).lower() or "index already exists" in str(idx_error).lower():
                print("✅ Índice para user_id ya existe")
            else:
                print(f"⚠️ No se pudo crear índice para user_id: {idx_error}")
        
        # Verificar y crear índice para chunk_index si no existe (optimiza ventana de contexto)
        try:
            QDRANT_CLIENT.create_payload_index(
                collection_name=QDRANT_COLLECTION_NAME,
                field_name="chunk_index",
                field_schema=models.PayloadSchemaType.INTEGER
            )
            print("✅ Índice creado para campo chunk_index")
        except Exception as idx_error:
            if "already exists" in str(idx_error).lower() or "index already exists" in str(idx_error).lower():
                print("✅ Índice para chunk_index ya existe")
            else:
                print(f"⚠️ No se pudo crear índice para chunk_index: {idx_error}")
        
        # Verificar y crear índice para document_id si no existe (optimiza ventana de contexto)
        try:
            QDRANT_CLIENT.create_payload_index(
                collection_name=QDRANT_COLLECTION_NAME,
                field_name="document_id",
                field_schema=models.PayloadSchemaType.INTEGER
            )
            print("✅ Índice creado para campo document_id")
        except Exception as idx_error:
            if "already exists" in str(idx_error).lower() or "index already exists" in str(idx_error).lower():
                print("✅ Índice para document_id ya existe")
            else:
                print(f"⚠️ No se pudo crear índice para document_id: {idx_error}")
        
        return
    except Exception as e:
        # Puede ser que no exista la colección o que no haya conexión. Intentamos crearla.
        print(f"La colección de Qdrant no existe o no se pudo consultar ({e}). Intentando crearla...")
        try:
            QDRANT_CLIENT.create_collection(
                collection_name=QDRANT_COLLECTION_NAME,
                vectors_config=models.VectorParams(
                    size=EMBEDDING_MODEL.get_sentence_embedding_dimension(),
                    distance=models.Distance.COSINE
                )
            )
            print("✅ Colección creada.")
            
            # Crear índice para user_id inmediatamente
            try:
                QDRANT_CLIENT.create_payload_index(
                    collection_name=QDRANT_COLLECTION_NAME,
                    field_name="user_id",
                    field_schema=models.PayloadSchemaType.INTEGER
                )
                print("✅ Índice creado para campo user_id")
            except Exception as idx_error:
                print(f"⚠️ No se pudo crear índice para user_id: {idx_error}")
            
            # Crear índice para chunk_index inmediatamente
            try:
                QDRANT_CLIENT.create_payload_index(
                    collection_name=QDRANT_COLLECTION_NAME,
                    field_name="chunk_index",
                    field_schema=models.PayloadSchemaType.INTEGER
                )
                print("✅ Índice creado para campo chunk_index")
            except Exception as idx_error:
                print(f"⚠️ No se pudo crear índice para chunk_index: {idx_error}")
            
            # Crear índice para document_id inmediatamente
            try:
                QDRANT_CLIENT.create_payload_index(
                    collection_name=QDRANT_COLLECTION_NAME,
                    field_name="document_id",
                    field_schema=models.PayloadSchemaType.INTEGER
                )
                print("✅ Índice creado para campo document_id")
            except Exception as idx_error:
                print(f"⚠️ No se pudo crear índice para document_id: {idx_error}")
                
        except Exception as ce:
            # Si tampoco podemos crearla, no detenemos la app: mostramos advertencia clara.
            print(
                "ADVERTENCIA: No se pudo conectar/crear la colección en Qdrant. "
                f"URL: {QDRANT_URL}. La aplicación seguirá ejecutándose, pero las "
                "operaciones de carga/búsqueda fallarán hasta que Qdrant esté accesible.\n"
                f"Detalle del error: {ce}"
            )

def delete_document_from_qdrant(document_id: int, user_id: int):
    """Borro todos los puntos de Qdrant asociados a (document_id, user_id)."""
    try:
        QDRANT_CLIENT.delete(
            collection_name=QDRANT_COLLECTION_NAME,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=document_id)
                        ),
                        models.FieldCondition(
                            key="user_id",
                            match=models.MatchValue(value=user_id)
                        )
                    ]
                )
            )
        )
        print(f"Vectores para el documento {document_id} eliminados de Qdrant.")
    except Exception as e:
        print(
            f"ADVERTENCIA: Falló la eliminación de vectores en Qdrant para el documento {document_id}. "
            f"URL: {QDRANT_URL}. Puede que queden datos huérfanos.\n"
            f"Detalle del error: {e}"
        )

