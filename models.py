from typing import List, Optional, Any
from datetime import datetime
from sqlmodel import Field, SQLModel, Relationship

# --- Modelos para la Base de Datos ---

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    hashed_password: str
    is_verified: bool = Field(default=False)
    verification_token: Optional[str] = Field(default=None, index=True)
    reset_token: Optional[str] = Field(default=None, index=True)
    reset_token_expires: Optional[datetime] = Field(default=None)
    documents: List["Document"] = Relationship(back_populates="owner")
    conversations: List["Conversation"] = Relationship(back_populates="owner")

class Document(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    original_filename: str
    description: str
    file_path: Optional[str] = None  # ruta absoluta donde se almacenó el archivo
    user_id: Optional[int] = Field(default=None, foreign_key="user.id")
    owner: Optional[User] = Relationship(back_populates="documents")

class Conversation(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(default="Nueva conversación")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    user_id: Optional[int] = Field(default=None, foreign_key="user.id", index=True)
    owner: Optional[User] = Relationship(back_populates="conversations")
    messages: List["Message"] = Relationship(back_populates="conversation", sa_relationship_kwargs={"cascade": "all, delete-orphan"})

class Message(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    role: str  # 'user' o 'ai'
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    conversation_id: Optional[int] = Field(default=None, foreign_key="conversation.id", index=True)
    conversation: Optional[Conversation] = Relationship(back_populates="messages")

# --- Modelos para la API ---

class UserCreate(SQLModel):
    email: str
    password: str

class PasswordResetRequest(SQLModel):
    email: str

class PasswordResetConfirm(SQLModel):
    token: str
    new_password: str

class EmailVerificationRequest(SQLModel):
    token: str

class Token(SQLModel):
    access_token: str
    token_type: str

# Modelo para la petición de búsqueda que llega a nuestra API
class SearchRequest(SQLModel):
    query: str
    selected_doc_ids: list[int] | None = None
    conversation_id: Optional[int] = None

# Modelo para la respuesta de búsqueda que nuestra API devuelve
class SearchResponse(SQLModel):
    answer: str
    answer_html: Optional[str] = None
    context: List[str]
    conversation_id: Optional[int] = None
    debug_raw: Optional[Any] = None

# Modelo para la respuesta al listar documentos
class DocumentResponse(SQLModel):
    id: int
    original_filename: str
    description: str
    size_bytes: Optional[int] = None
    uploaded_at: Optional[datetime] = None
    ext: Optional[str] = None

# --- API modelos para conversaciones ---
class ConversationCreate(SQLModel):
    title: Optional[str] = None

class ConversationUpdate(SQLModel):
    title: str

class ConversationResponse(SQLModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime

class MessageCreate(SQLModel):
    content: str
    selected_doc_ids: Optional[List[int]] = None

class MessageResponse(SQLModel):
    role: str
    content: str
    created_at: datetime
