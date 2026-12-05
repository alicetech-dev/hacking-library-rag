import os
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

# Configuración de auth. En producción leo SECRET_KEY desde .env; para dev genero una aleatoria.

SECRET_KEY = os.urandom(32).hex()
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 3600

# Hasheo de contraseñas: uso Argon2 por defecto y mantengo compatibilidad con bcrypt.

pwd_context = CryptContext(
    schemes=["argon2", "bcrypt"], 
    deprecated="auto",

    # Argon2 preferido para nuevos hashes

    argon2__memory_cost=65536,  # 64 MB
    argon2__time_cost=3,        # 3 iteraciones
    argon2__parallelism=1,      # 1 hilo
)

# Esquema OAuth2 (Bearer)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

# --- Funciones de Utilidad ---

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifico la contraseña contra su hash (argon2/bcrypt)."""
    try:
        # Si el hash es bcrypt y la contraseña es muy larga, la trunco a 72 bytes
        if hashed_password.startswith('$2') and len(plain_password.encode('utf-8')) > 72:
            password_bytes = plain_password.encode('utf-8')[:72]
            plain_password = password_bytes.decode('utf-8', errors='ignore')
        
        return pwd_context.verify(plain_password, hashed_password)
    except Exception as e:
        # Si falla, vuelvo a intentar truncando (solo relevante para bcrypt)
        if not hashed_password.startswith('$2'):
            return False
        try:
            password_bytes = plain_password.encode('utf-8')[:72]
            password_truncated = password_bytes.decode('utf-8', errors='ignore')
            return pwd_context.verify(password_truncated, hashed_password)
        except:
            return False


def get_password_hash(password: str) -> str:
    """Genero el hash con Argon2 (compatibilidad con bcrypt en verify)."""
    return pwd_context.hash(password)


def needs_rehash(hashed_password: str) -> bool:
    """Indico si conviene migrar el hash a Argon2."""
    return pwd_context.needs_update(hashed_password)


def verify_and_upgrade_password(plain_password: str, hashed_password: str) -> tuple[bool, str | None]:
    """Verifico la contraseña y, si aplica, migro el hash a Argon2.
    Devuelvo (is_valid, new_hash_si_migró)."""
    # Verificar la contraseña
    is_valid = verify_password(plain_password, hashed_password)
    
    if not is_valid:
        return False, None
    
    # Si es válida y necesita actualizar, generar nuevo hash

    if needs_rehash(hashed_password):
        new_hash = get_password_hash(plain_password)
        return True, new_hash
    
    return True, None


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Creo un JWT con expiración."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# --- Dependencia de FastAPI para Proteger Rutas ---

async def get_current_user(token: str = Depends(oauth2_scheme)):
    """Decodifico el token y devuelvo el email si es válido."""
    print(f"🔐 get_current_user - Token recibido: {token[:20] if token else 'None'}...")
    
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        print(f"🔐 get_current_user - Email decodificado: {email}")
        if email is None:
            print("🔐 get_current_user - Email es None, lanzando excepción")
            raise credentials_exception

    # Aquí podría consultar el usuario en DB si necesito el objeto completo

        print(f"🔐 get_current_user - Autenticación exitosa para: {email}")
        return {"email": email}
    except JWTError as e:
        print(f"🔐 get_current_user - JWTError: {e}")
        raise credentials_exception
