import os
import logging
from dotenv import load_dotenv
import resend

# Cargar variables de entorno explícitamente
load_dotenv()

# Configuración de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuración Resend desde variables de entorno
RESEND_API_KEY = os.getenv("RESEND_API_KEY")
FROM_EMAIL = os.getenv("FROM_EMAIL", "onboarding@resend.dev") # Default de Resend para pruebas

if RESEND_API_KEY:
    resend.api_key = RESEND_API_KEY

def send_email(to_email: str, subject: str, html_content: str):
    """
    Envía un correo electrónico usando la API de Resend (HTTP).
    """
    if not RESEND_API_KEY:
        logger.warning("RESEND_API_KEY not configured. Email not sent.")
        return

    try:
        params = {
            "from": FROM_EMAIL,
            "to": [to_email],
            "subject": subject,
            "html": html_content,
        }

        email = resend.Emails.send(params)
        logger.info(f"Email sent to {to_email}. ID: {email.get('id')}")
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")

def send_verification_email(to_email: str, token: str, base_url: str):
    verification_link = f"{base_url}?action=verify&token={token}"
    subject = "Verifica tu cuenta - Alice Vectorial Library"
    html_content = f"""
    <html>
        <body>
            <h2>Bienvenido a Alice Vectorial Library</h2>
            <p>Por favor verifica tu cuenta haciendo clic en el siguiente enlace:</p>
            <a href="{verification_link}">Verificar mi cuenta</a>
            <p>Si no creaste esta cuenta, puedes ignorar este correo.</p>
        </body>
    </html>
    """
    send_email(to_email, subject, html_content)

def send_password_reset_email(to_email: str, token: str, base_url: str):
    reset_link = f"{base_url}?action=reset&token={token}"
    subject = "Recuperación de contraseña - Alice Vectorial Library"
    html_content = f"""
    <html>
        <body>
            <h2>Recuperación de contraseña</h2>
            <p>Has solicitado restablecer tu contraseña. Haz clic en el siguiente enlace para continuar:</p>
            <a href="{reset_link}">Restablecer contraseña</a>
            <p>Este enlace expirará en 30 minutos.</p>
            <p>Si no solicitaste esto, por favor ignora este correo.</p>
        </body>
    </html>
    """
    send_email(to_email, subject, html_content)
