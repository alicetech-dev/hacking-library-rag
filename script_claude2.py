import os
import gc
import torch
from diffusers import StableDiffusionXLPipeline, EulerAncestralDiscreteScheduler
from diffusers.models.attention_processor import AttnProcessor2_0

# Reducir fragmentación de VRAM (recomendado por el error original)
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

# ==========================================
# 1. RUTAS
# ==========================================
COMFYUI_ROOT = os.path.expanduser("~/ComfyUI-Easy-Install/ComfyUI-Easy-Install/ComfyUI")
CHECKPOINT_PATH = os.path.join(COMFYUI_ROOT, "models", "checkpoints", "hosekiLustrousmixAnima_illustriousV1.safetensors")
LORA_DIR = os.path.join(COMFYUI_ROOT, "models", "loras")

# ==========================================
# 2. CARGAR EN CPU — todo el pipeline en CPU primero
# ==========================================
print("[Diffusers] Cargando modelo base en CPU...")
pipe = StableDiffusionXLPipeline.from_single_file(
    CHECKPOINT_PATH,
    torch_dtype=torch.float16,
    use_safetensors=True,
    local_files_only=True,
    # Evitar que diffusers mueva nada a CUDA durante la carga
    device_map=None,
)
# Asegurar que TODO está en CPU antes de tocar LoRAs
pipe = pipe.to("cpu")

pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)

# ==========================================
# 3. CARGAR Y FUSIONAR LORAS MIENTRAS TODO ESTÁ EN CPU
# ==========================================
loras_to_load = [
    ("Latexserafuku.safetensors", 0.6),
    ("Huge_fake_lips.safetensors", 0.5),
    ("ClearPleaserPlatformHeelsILL.safetensors", 0.5),
    ("ATRex_style-12V2Rev.safetensors", 0.5),
    ("Natsuha_Natsu-nee_Shinomiya_Ajisai_no_Chiru_Koro_ni_V1.safetensors", 0.6),
    ("natsuha-anime-version.safetensors", 0.6),
]

print("[Diffusers] Cargando LoRAs en CPU...")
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
    print("[Diffusers] Fusionando LoRAs en el UNet (fuse_lora)...")
    pipe.fuse_lora(lora_scale=1.0)
    pipe.unload_lora_weights()
    print("[Diffusers] LoRAs fusionadas y descargadas de memoria.")

gc.collect()

# ==========================================
# 4. OPTIMIZACIONES DE ATENCIÓN Y VAE (antes del offload)
# ==========================================
pipe.unet.set_attn_processor(AttnProcessor2_0())
pipe.disable_attention_slicing()
pipe.vae.enable_slicing()
pipe.vae.to(torch.float16)

# ==========================================
# 5. OFFLOAD INTELIGENTE — dejar que diffusers gestione los devices
#
#    enable_model_cpu_offload() mueve submodelos al CPU entre usos,
#    pero a diferencia del offload manual (.to("cpu")), diffusers
#    registra hooks que aseguran que los tensores internos (time_ids,
#    add_embeds, etc.) siempre estén en el device correcto al ejecutar.
#
#    Como las LoRAs ya están fusionadas, no hay overhead de adaptadores.
#    El UNet sube a CUDA solo durante su forward pass y baja después.
# ==========================================
print("[Diffusers] Activando CPU offload inteligente...")
pipe.enable_model_cpu_offload()

# ==========================================
# 6. BENCHMARK
# ==========================================
if __name__ == "__main__":
    prompt = (
        "masterpiece, 1girl, Natsuha Shinomiya, black hair, red eyes, "
        "latex serafuku, clear platform heels, full body shot, TRexStyle, "
        "neon lights, highly detailed"
    )
    neg_prompt = "lowres, bad anatomy, bad hands, text, error, worst quality, jpeg artifacts"

    # Warm-up: inicializa kernels CUDA y hooks de offload
    print("\n[Diffusers] Warm-up pass (2 steps)...")
    with torch.inference_mode():
        _ = pipe(
            prompt=prompt,
            negative_prompt=neg_prompt,
            num_inference_steps=2,
            width=1024,
            height=1536,
        ).images[0]

    print("[Diffusers] Generando imagen de benchmark (25 steps)...")
    with torch.inference_mode():
        imagen_final = pipe(
            prompt=prompt,
            negative_prompt=neg_prompt,
            num_inference_steps=25,
            guidance_scale=5.5,
            width=1024,
            height=1536,
        ).images[0]

    imagen_final.save("benchmark_speed.png")
    print("\n[Diffusers] ¡Completado! Revisa 'benchmark_speed.png'")
