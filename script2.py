import os
import torch
from diffusers import StableDiffusionXLPipeline, EulerAncestralDiscreteScheduler
from diffusers.models.attention_processor import AttnProcessor2_0
from compel import Compel, ReturnedEmbeddingsType

# ==========================================
# 1. RUTAS (Ajusta si es necesario)
# ==========================================
COMFYUI_ROOT = os.path.expanduser("~/ComfyUI-Easy-Install/ComfyUI-Easy-Install/ComfyUI")
CHECKPOINT_PATH = os.path.join(COMFYUI_ROOT, "models", "checkpoints", "hosekiLustrousmixAnima_illustriousV1.safetensors")
LORA_DIR = os.path.join(COMFYUI_ROOT, "models", "loras")

print("[Diffusers] Cargando modelo base...")
# Cargar sin mover a CUDA todavía
pipe = StableDiffusionXLPipeline.from_single_file(
    CHECKPOINT_PATH,
    torch_dtype=torch.float16,
    use_safetensors=True,
    local_files_only=True
)

pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)

# ==========================================
# 2. OPTIMIZACIÓN QUIRÚRGICA DE VRAM (Estilo Claude)
# ==========================================
print("[Diffusers] Aplicando optimizaciones extremas de VRAM y Velocidad...")

# A. Activar Flash Attention 2 (Reemplaza al lento attention_slicing)
pipe.unet.set_attn_processor(AttnProcessor2_0())

# B. VAE Slicing y FP16 (Ahorra VRAM en la decodificación final de la imagen)
pipe.vae.enable_slicing()
pipe.vae.to(torch.float16)

# C. EL SECRETO DE LOS 6GB: Repartir el modelo manualmente
print("[Diffusers] Moviendo Text Encoders a CPU y UNet/VAE a GPU...")
pipe.text_encoder.to("cpu")
pipe.text_encoder_2.to("cpu")
pipe.unet.to("cuda")
pipe.vae.to("cuda")

# ==========================================
# 3. COMPEL: PARA PROMPTS > 77 TOKENS Y PESOS (word:1.5)
# ==========================================
# Configuramos Compel para que trabaje en la CPU junto con los Text Encoders
compel = Compel(
    tokenizer=[pipe.tokenizer, pipe.tokenizer_2],
    text_encoder=[pipe.text_encoder, pipe.text_encoder_2],
    returned_embeddings_type=ReturnedEmbeddingsType.PENULTIMATE_HIDDEN_STATES_NON_NORMALIZED,
    requires_pooled=[False, True],
    device="cpu"
)

# ==========================================
# 4. INYECCIÓN DE LORAS
# ==========================================
loras_to_load = [
    ("Latexserafuku.safetensors", 0.6),
    ("Huge_fake_lips.safetensors", 0.5),
    ("ClearPleaserPlatformHeelsILL.safetensors", 0.5),
    ("ATRex_style-12V2Rev.safetensors", 0.5),
    ("Natsuha_Natsu-nee_Shinomiya_Ajisai_no_Chiru_Koro_ni_V1.safetensors", 0.6),
    ("natsuha-anime-version.safetensors", 0.6)
]

adapter_names = []
adapter_weights = []

for idx, (lora_file, weight) in enumerate(loras_to_load):
    lora_path = os.path.join(LORA_DIR, lora_file)
    if os.path.exists(lora_path):
        adapter_name = f"lora_{idx}"
        pipe.load_lora_weights(LORA_DIR, weight_name=lora_file, adapter_name=adapter_name)
        adapter_names.append(adapter_name)
        adapter_weights.append(weight)

if adapter_names:
    pipe.set_adapters(adapter_names, adapter_weights=adapter_weights)

# ==========================================
# 5. FUNCIÓN DE GENERACIÓN
# ==========================================
def generar_imagen_natsuha(prompt, negative_prompt, width=1024, height=1536, seed=None):
    print("\n[Diffusers] Codificando prompt (soporte para >77 tokens)...")
    
    # 1. Compel procesa los textos largos en la CPU
    conditioning, pooled = compel(prompt)
    neg_conditioning, neg_pooled = compel(negative_prompt)
    
    # 2. Pasamos los embeddings a la GPU solo cuando están listos
    conditioning = conditioning.to("cuda")
    pooled = pooled.to("cuda")
    neg_conditioning = neg_conditioning.to("cuda")
    neg_pooled = neg_pooled.to("cuda")

    # 3. Generar la imagen (La UNet corre libre en la GPU a máxima velocidad)
    print(f"[Diffusers] Generando imagen de {width}x{height}...")
    generator = torch.Generator("cuda")
    if seed is not None:
        generator.manual_seed(seed)
    else:
        generator.seed()

    # Usamos inference_mode para desactivar gradientes y ganar un extra de velocidad
    with torch.inference_mode():
        image = pipe(
            prompt_embeds=conditioning,
            pooled_prompt_embeds=pooled,
            negative_prompt_embeds=neg_conditioning,
            negative_pooled_prompt_embeds=neg_pooled,
            num_inference_steps=25,
            guidance_scale=5.5,
            width=width,
            height=height,
            generator=generator,
            cross_attention_kwargs={"scale": 1.0}
        ).images[0]

    return image

# ==========================================
# 6. PRUEBA DE EJECUCIÓN (LOTE LARGO)
# ==========================================
if __name__ == "__main__":
    # Prompt de más de 77 tokens con pesos estilo ComfyUI (ej. (wide hips:1.2))
    prompt_base = "masterpiece, 1girl, curvy, (wide hips:1.2), thick thighs, large breasts solo, Natsuha Shonomiya black hair red eyes purple twintails ruby eyes latex serafuku pleated latex skirt black latex thighhighs pink heels high heels standing in hallway looking at camera horny ahegao drool blush tongue out huge lips fake lips hands on her hips TRexStyle, neon lights, highly detailed, absurdres, 8k"
    
    neg_prompt = "lowres, (bad), bad anatomy, bad hands, extra digits, text, error, worst quality, jpeg artifacts, watermark"

    imagen_final = generar_imagen_natsuha(prompt_base, neg_prompt)
    imagen_final.save("natsuha_speed_test.png")
    print("\n[Diffusers] ¡Prueba completada! Revisa 'natsuha_speed_test.png'")
