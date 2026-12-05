import os
import gc
import torch
from diffusers import StableDiffusionXLPipeline, EulerAncestralDiscreteScheduler
from diffusers.models.attention_processor import AttnProcessor2_0

# ==========================================
# 1. RUTAS
# ==========================================
COMFYUI_ROOT = os.path.expanduser("~/ComfyUI-Easy-Install/ComfyUI-Easy-Install/ComfyUI")
CHECKPOINT_PATH = os.path.join(COMFYUI_ROOT, "models", "checkpoints", "hosekiLustrousmixAnima_illustriousV1.safetensors")
LORA_DIR = os.path.join(COMFYUI_ROOT, "models", "loras")

# ==========================================
# 2. CARGA EN CPU — todo el pipeline en CPU primero
# ==========================================
print("[Diffusers] Cargando modelo base en CPU...")
pipe = StableDiffusionXLPipeline.from_single_file(
    CHECKPOINT_PATH,
    torch_dtype=torch.float16,
    use_safetensors=True,
    local_files_only=True,
)
# NO llamar a .to("cuda") todavía

pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)

# ==========================================
# 3. INYECTAR Y FUSIONAR LORAS MIENTRAS TODO ESTÁ EN CPU
#    PEFT moverá los adaptadores al dispositivo de la capa base.
#    Si la capa base está en CPU, los adaptadores van a CPU → sin OOM.
# ==========================================
loras_to_load = [
    ("Latexserafuku.safetensors", 0.6),
    ("Huge_fake_lips.safetensors", 0.5),
    ("ClearPleaserPlatformHeelsILL.safetensors", 0.5),
    ("ATRex_style-12V2Rev.safetensors", 0.5),
    ("Natsuha_Natsu-nee_Shinomiya_Ajisai_no_Chiru_Koro_ni_V1.safetensors", 0.6),
    ("natsuha-anime-version.safetensors", 0.6),
]

print("[Diffusers] Cargando y fusionando LoRAs en CPU...")
adapter_names, adapter_weights = [], []

for idx, (lora_file, weight) in enumerate(loras_to_load):
    lora_path = os.path.join(LORA_DIR, lora_file)
    if os.path.exists(lora_path):
        name = f"lora_{idx}"
        pipe.load_lora_weights(LORA_DIR, weight_name=lora_file, adapter_name=name)
        adapter_names.append(name)
        adapter_weights.append(weight)
        print(f"  ✓ {lora_file}")
    else:
        print(f"  ✗ No encontrada: {lora_file}")

if adapter_names:
    pipe.set_adapters(adapter_names, adapter_weights=adapter_weights)
    # FUSIÓN CRÍTICA: integra los deltas de las LoRAs directamente en los pesos
    # del UNet. Después de esto, no hay overhead de adaptadores en runtime,
    # y los tensores PEFT temporales se liberan.
    print("[Diffusers] Fusionando LoRAs en el UNet (fuse_lora)...")
    pipe.fuse_lora(lora_scale=1.0)
    pipe.unload_lora_weights()  # Libera todos los tensores PEFT de RAM

# Liberar RAM antes de mover a GPU
gc.collect()

# ==========================================
# 4. AHORA mover a CUDA — con LoRAs ya fusionadas, el UNet
#    es un modelo denso normal, sin overhead de adaptadores
# ==========================================
print("[Diffusers] Moviendo pipeline a CUDA...")
pipe.unet.to("cuda")
pipe.vae.to("cuda", dtype=torch.float16)
# Text encoders se quedan en CPU — solo corren una vez por generación
pipe.text_encoder.to("cpu")
pipe.text_encoder_2.to("cpu")

# ==========================================
# 5. OPTIMIZACIONES DE ATENCIÓN Y VAE
# ==========================================
pipe.unet.set_attn_processor(AttnProcessor2_0())
pipe.disable_attention_slicing()
pipe.vae.enable_slicing()  # Solo para el decode final, impacto mínimo en velocidad

# Variable de entorno recomendada por el error de OOM para reducir fragmentación
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

# ==========================================
# 6. BENCHMARK
# ==========================================
if __name__ == "__main__":
    prompt_corto = (
        "masterpiece, 1girl, Natsuha Shinomiya, black hair, red eyes, "
        "latex serafuku, clear platform heels, full body shot, TRexStyle, "
        "neon lights, highly detailed"
    )
    neg_prompt = "lowres, bad anatomy, bad hands, text, error, worst quality, jpeg artifacts"

    # Warm-up: el primer forward pass inicializa kernels CUDA
    print("\n[Diffusers] Warm-up pass...")
    with torch.inference_mode():
        _ = pipe(
            prompt=prompt_corto,
            negative_prompt=neg_prompt,
            num_inference_steps=2,
            width=1024,
            height=1536,
        ).images[0]

    print("[Diffusers] Generando imagen de benchmark...")
    with torch.inference_mode():
        imagen_final = pipe(
            prompt=prompt_corto,
            negative_prompt=neg_prompt,
            num_inference_steps=25,
            guidance_scale=5.5,
            width=1024,
            height=1536,
        ).images[0]

    imagen_final.save("benchmark_speed.png")
    print("\n[Diffusers] ¡Completado! Revisa 'benchmark_speed.png'")
