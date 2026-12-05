import os
import torch
from diffusers import StableDiffusionXLPipeline, EulerAncestralDiscreteScheduler
from diffusers.models.attention_processor import AttnProcessor2_0

# ==========================================
# 1. RUTAS SEGURAS
# ==========================================
COMFYUI_ROOT = os.path.expanduser("~/ComfyUI-Easy-Install/ComfyUI-Easy-Install/ComfyUI")
CHECKPOINT_PATH = os.path.join(COMFYUI_ROOT, "models", "checkpoints", "hosekiLustrousmixAnima_illustriousV1.safetensors")
LORA_DIR = os.path.join(COMFYUI_ROOT, "models", "loras")

print("[Diffusers] Cargando modelo base...")
pipe = StableDiffusionXLPipeline.from_single_file(
    CHECKPOINT_PATH,
    torch_dtype=torch.float16,
    use_safetensors=True,
    local_files_only=True
)

pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)

# ==========================================
# 2. OPTIMIZACIÓN DE VRAM (Sin romper dependencias)
# ==========================================
print("[Diffusers] Activando Flash Attention 2 y CPU Offload...")
pipe.unet.set_attn_processor(AttnProcessor2_0())
pipe.vae.enable_slicing()
pipe.vae.to(torch.float16)

# Offload manual: Liberamos ~1.4 GB moviendo los Text Encoders a la CPU
pipe.text_encoder.to("cpu")
pipe.text_encoder_2.to("cpu")
pipe.unet.to("cuda")
pipe.vae.to("cuda")

# ==========================================
# 3. INYECCIÓN DE LORAS
# ==========================================
loras_to_load = [
    ("Latexserafuku.safetensors", 0.6),
    ("Huge_fake_lips.safetensors", 0.5),
    ("ClearPleaserPlatformHeelsILL.safetensors", 0.5),
    ("ATRex_style-12V2Rev.safetensors", 0.5),
    ("Natsuha_Natsu-nee_Shinomiya_Ajisai_no_Chiru_Koro_ni_V1.safetensors", 0.6),
    ("natsuha-anime-version.safetensors", 0.6)
]

adapter_names, adapter_weights = [], []
for idx, (lora_file, weight) in enumerate(loras_to_load):
    lora_path = os.path.join(LORA_DIR, lora_file)
    if os.path.exists(lora_path):
        name = f"lora_{idx}"
        pipe.load_lora_weights(LORA_DIR, weight_name=lora_file, adapter_name=name)
        adapter_names.append(name)
        adapter_weights.append(weight)

if adapter_names:
    pipe.set_adapters(adapter_names, adapter_weights=adapter_weights)

# ==========================================
# 4. BENCHMARK DE VELOCIDAD
# ==========================================
if __name__ == "__main__":
    # Prompt corto (< 77 tokens) para evitar dependencias externas
    prompt_corto = "masterpiece, 1girl, Natsuha Shinomiya, black hair, red eyes, latex serafuku, clear platform heels, full body shot, TRexStyle, neon lights, highly detailed"
    neg_prompt = "lowres, bad anatomy, bad hands, text, error, worst quality, jpeg artifacts"

    print("\n[Diffusers] Iniciando generación (¡Mide el tiempo aquí!)...")
    
    with torch.inference_mode():
        imagen_final = pipe(
            prompt=prompt_corto,
            negative_prompt=neg_prompt,
            num_inference_steps=25,
            guidance_scale=5.5,
            width=1024,
            height=1536,
            cross_attention_kwargs={"scale": 1.0}
        ).images[0]

    imagen_final.save("benchmark_speed.png")
    print("\n[Diffusers] ¡Prueba completada! Revisa 'benchmark_speed.png'")
