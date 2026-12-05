from typing import Optional, List
from sqlmodel import create_engine, SQLModel, Session, select
from models import Document, User, Conversation, Message
from sqlalchemy import text

DATABASE_URL = "sqlite:///db.sqlite"
engine = create_engine(DATABASE_URL)


def init_db():
    """Crea las tablas si no existen y aplica migraciones ligeras (ALTER TABLE)."""
    SQLModel.metadata.create_all(engine)
    # Migraciones: asegurar las columnas file_path y user_id en document
    with engine.connect() as conn:
        try:
            res = conn.execute(text("PRAGMA table_info('document')"))
            cols = [row[1] for row in res]
            
            # Migración 1: columna file_path
            if "file_path" not in cols:
                conn.execute(text("ALTER TABLE document ADD COLUMN file_path TEXT"))
                print("✅ Migración aplicada: añadida columna file_path a document")
            
            # Migración 2: columna user_id
            if "user_id" not in cols:
                conn.execute(text("ALTER TABLE document ADD COLUMN user_id INTEGER"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS idx_document_user_id ON document(user_id)"))
                print("✅ Migración aplicada: añadida columna user_id a document con índice")

            # Migración 3: columnas para auth (is_verified, verification_token, reset_token, reset_token_expires)
            res_user = conn.execute(text("PRAGMA table_info('user')"))
            user_cols = [row[1] for row in res_user]
            
            if "is_verified" not in user_cols:
                conn.execute(text("ALTER TABLE user ADD COLUMN is_verified BOOLEAN DEFAULT 0"))
                print("✅ Migración aplicada: añadida columna is_verified a user")
            
            if "verification_token" not in user_cols:
                conn.execute(text("ALTER TABLE user ADD COLUMN verification_token TEXT"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS idx_user_verification_token ON user(verification_token)"))
                print("✅ Migración aplicada: añadida columna verification_token a user")

            if "reset_token" not in user_cols:
                conn.execute(text("ALTER TABLE user ADD COLUMN reset_token TEXT"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS idx_user_reset_token ON user(reset_token)"))
                print("✅ Migración aplicada: añadida columna reset_token a user")

            if "reset_token_expires" not in user_cols:
                conn.execute(text("ALTER TABLE user ADD COLUMN reset_token_expires TIMESTAMP"))
                print("✅ Migración aplicada: añadida columna reset_token_expires a user")

            # Asegurar índices para tablas nuevas (conversations, messages) si existen
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_conversation_user_id ON conversation(user_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_conversation_updated_at ON conversation(updated_at)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_message_conversation_id ON message(conversation_id)"))
            
            conn.commit()
        except Exception as e:
            print(f"⚠️ Error en migración de base de datos: {e}")
            # No interrumpir el arranque por fallos de migración
            pass


def get_session():
    """Genera una sesión de base de datos."""
    with Session(engine) as session:
        yield session


def add_document(filename: str, description: str, user_id: int, session: Session) -> Document:
    """Añade un nuevo documento a la base de datos asociado a un usuario específico."""
    doc = Document(original_filename=filename, description=description, user_id=user_id)
    session.add(doc)
    session.commit()
    session.refresh(doc)
    return doc


def update_document_file_path(doc_id: int, file_path: str, session: Session) -> None:
    """Actualiza la ruta física del archivo del documento."""
    doc = session.get(Document, doc_id)
    if not doc:
        return
    doc.file_path = file_path
    session.add(doc)
    session.commit()


def get_document(doc_id: int, session: Session) -> Document | None:
    """Obtiene un documento por ID o None si no existe."""
    return session.get(Document, doc_id)


def list_documents(session: Session) -> list[Document]:
    """Devuelve una lista de todos los documentos (para admin/debug)."""
    return session.exec(select(Document)).all()

def list_user_documents(user_id: int, session: Session) -> list[Document]:
    """Devuelve una lista de documentos pertenecientes a un usuario específico."""
    return session.exec(select(Document).where(Document.user_id == user_id)).all()


def get_user_by_email(email: str, session: Session) -> Optional[User]:
    """Busca un usuario por su dirección de email."""
    return session.exec(select(User).where(User.email == email)).first()

# --- Conversaciones y mensajes ---

def create_conversation(user_id: int, session: Session, title: Optional[str] = None) -> Conversation:
    conv = Conversation(user_id=user_id, title=title or "Nueva conversación")
    session.add(conv)
    session.commit()
    session.refresh(conv)
    return conv


def list_user_conversations(user_id: int, session: Session) -> List[Conversation]:
    return session.exec(
        select(Conversation).where(Conversation.user_id == user_id).order_by(Conversation.updated_at.desc())
    ).all()


def get_conversation_by_id_and_user(conversation_id: int, user_id: int, session: Session) -> Optional[Conversation]:
    return session.exec(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user_id)
    ).first()


def delete_conversation(conversation_id: int, user_id: int, session: Session) -> bool:
    conv = get_conversation_by_id_and_user(conversation_id, user_id, session)
    if not conv:
        return False
    session.delete(conv)
    session.commit()
    return True


def update_conversation_title(conversation_id: int, user_id: int, title: str, session: Session) -> Optional[Conversation]:
    conv = get_conversation_by_id_and_user(conversation_id, user_id, session)
    if not conv:
        return None
    conv.title = (title or '').strip() or 'Nueva conversación'
    from datetime import datetime
    conv.updated_at = datetime.utcnow()
    session.add(conv)
    session.commit()
    session.refresh(conv)
    return conv


def add_message(conversation_id: int, role: str, content: str, session: Session) -> Message:
    msg = Message(conversation_id=conversation_id, role=role, content=content)
    session.add(msg)
    # actualizar updated_at de la conversación y titular si corresponde
    conv = session.get(Conversation, conversation_id)
    if conv:
        from datetime import datetime
        conv.updated_at = datetime.utcnow()
        # Si es el primer mensaje del usuario y el título es genérico, poner título a partir del contenido
        if role == 'user' and (not conv.title or conv.title.strip() == '' or conv.title.strip().lower() == 'nueva conversación'):
            title = (content[:60] + '…') if len(content) > 60 else content
            conv.title = title.strip() or 'Nueva conversación'
        session.add(conv)
    session.commit()
    session.refresh(msg)
    return msg


def list_messages_for_conversation(conversation_id: int, user_id: int, session: Session) -> List[Message]:
    # validar pertenencia
    conv = get_conversation_by_id_and_user(conversation_id, user_id, session)
    if not conv:
        return []
    return session.exec(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.asc())
    ).all()


def update_user_password_hash(email: str, new_hash: str, session: Session) -> bool:
    """Actualiza el hash de contraseña de un usuario (para migración bcrypt -> argon2)."""
    try:
        user = session.exec(select(User).where(User.email == email)).first()
        if user:
            user.hashed_password = new_hash
            session.add(user)
            session.commit()
            return True
        return False
    except Exception as e:
        session.rollback()
        print(f"Error actualizando hash de contraseña para {email}: {e}")
        return False


def get_user_document(doc_id: int, user_id: int, session: Session) -> Document | None:
    """Obtiene un documento específico si pertenece al usuario dado."""
    return session.exec(
        select(Document).where(Document.id == doc_id, Document.user_id == user_id)
    ).first()


def delete_document(doc_id: int, user_id: int, session: Session) -> Document | None:
    """
    Busca y elimina un documento por su ID, solo si pertenece al usuario especificado.
    Devuelve el objeto del documento eliminado para acciones posteriores (como borrar archivos),
    o None si no se encuentra o no pertenece al usuario.
    """
    doc_to_delete = session.exec(
        select(Document).where(Document.id == doc_id, Document.user_id == user_id)
    ).first()

    if doc_to_delete:
        session.delete(doc_to_delete)
        session.commit()
        return doc_to_delete
    
    return None
