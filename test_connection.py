import asyncio
import os
from dotenv import load_dotenv

# Cargar .env antes de importar el resto para que tome el puerto 8081
load_dotenv()

from orchestrator import init_qdrant, get_ai_completion_with_raw, get_embedding, QDRANT_CLIENT

async def main():
    print("--- 1. Probando conexión a Qdrant e inicialización de la colección ---")
    try:
        init_qdrant()
        collections = QDRANT_CLIENT.get_collections()
        print(f"✅ Colecciones activas en Qdrant: {[c.name for c in collections.collections]}")
    except Exception as e:
        print(f"❌ Error con Qdrant: {e}\n(Asegúrate de que el contenedor qdrant_htb esté corriendo con 'docker start qdrant_htb')")

    print("\n--- 2. Probando generación de Vector (Embeddings en GPU) ---")
    try:
        vec = get_embedding("Prueba de vectorización local para Hacking Library")
        print(f"✅ Vector generado correctamente. Dimensiones del vector: {len(vec)}")
    except Exception as e:
        print(f"❌ Error generando vector: {e}")

    print("\n--- 3. Probando conexión al servidor LLM (llama.cpp:8081) ---")
    try:
        prompt = "Hola, eres un sistema de prueba. Responde únicamente con la palabra 'Conectado'."
        print(f"Enviando prompt de prueba: '{prompt}'...")
        answer, raw = await get_ai_completion_with_raw(prompt)
        print(f"✅ Respuesta exitosa del LLM: {answer.strip()}")
    except Exception as e:
        print(f"❌ Error conectando al LLM: {e}\n(Revisa si llama.cpp está ejecutándose correctamente en el puerto 8081)")

if __name__ == "__main__":
    asyncio.run(main())
