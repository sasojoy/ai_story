"""Small client for the local ComfyUI: runs FLUX.2 klein 4B and Qwen-Image-Edit-2511 and reports time and VRAM."""
import json, os, random, shutil, subprocess, threading, time, urllib.request, uuid

HOST = "http://127.0.0.1:8188"
INPUT = "C:/ComfyUI/input"


def post(path, data):
    r = urllib.request.Request(HOST + path, json.dumps(data).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))


def get(path):
    return json.load(urllib.request.urlopen(HOST + path, timeout=30))


def vram():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout
    return int(out.strip())


def upload(path):
    name = uuid.uuid4().hex[:8] + os.path.splitext(path)[1]
    shutil.copy(path, f"{INPUT}/{name}")
    return name


def run(graph, out):
    """Queue a graph with a SaveImage node "save"; copy the result to out. Returns seconds and peak VRAM in MiB."""
    t0 = time.time(); peak = [0]; stop = threading.Event()

    def watch():
        while not stop.wait(1):
            peak[0] = max(peak[0], vram())
    threading.Thread(target=watch, daemon=True).start()
    pid = post("/prompt", {"prompt": graph})["prompt_id"]
    try:
        while True:
            h = get(f"/history/{pid}").get(pid)
            if h and h.get("status", {}).get("completed"):
                im = h["outputs"]["save"]["images"][0]
                os.makedirs(os.path.dirname(out), exist_ok=True)
                shutil.copy(f"C:/ComfyUI/output/{im.get('subfolder', '')}/{im['filename']}", out)
                return round(time.time() - t0, 1), peak[0]
            if h and h.get("status", {}).get("status_str") == "error":
                msgs = [m[1].get("exception_message", "") for m in h["status"]["messages"] if m[0] == "execution_error"]
                raise RuntimeError(str(msgs)[:600])
            time.sleep(1)
    finally:
        stop.set()


def klein(prompt, refs, out, w=1248, h=832, seed=None, steps=4):
    seed = random.randrange(2**31) if seed is None else seed
    g = {
        "unet": {"class_type": "UNETLoader", "inputs": {"unet_name": "flux-2-klein-4b.safetensors", "weight_dtype": "default"}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp4_flux2.safetensors", "type": "flux2", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": prompt}},
        "guider": {"class_type": "BasicGuider", "inputs": {"model": ["unet", 0], "conditioning": ["pos", 0]}},
        "sampler": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "sched": {"class_type": "Flux2Scheduler", "inputs": {"steps": steps, "width": w, "height": h}},
        "noise": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "empty": {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "run": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["noise", 0], "guider": ["guider", 0], "sampler": ["sampler", 0], "sigmas": ["sched", 0], "latent_image": ["empty", 0]}},
        "dec": {"class_type": "VAEDecode", "inputs": {"samples": ["run", 0], "vae": ["vae", 0]}},
        "save": {"class_type": "SaveImage", "inputs": {"images": ["dec", 0], "filename_prefix": "klein"}},
    }
    cond = ["pos", 0]
    for i, r in enumerate(refs):
        g[f"li{i}"] = {"class_type": "LoadImage", "inputs": {"image": upload(r)}}
        g[f"sc{i}"] = {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": [f"li{i}", 0], "upscale_method": "lanczos", "megapixels": 1.0, "resolution_steps": 1}}
        g[f"en{i}"] = {"class_type": "VAEEncode", "inputs": {"pixels": [f"sc{i}", 0], "vae": ["vae", 0]}}
        g[f"rf{i}"] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": cond, "latent": [f"en{i}", 0]}}
        cond = [f"rf{i}", 0]
    g["guider"]["inputs"]["conditioning"] = cond
    return run(g, out)


def qwen(prompt, refs, out, seed=None, steps=4):
    """Lightning 4-step setup. The first reference sets the output size."""
    seed = random.randrange(2**31) if seed is None else seed
    g = {
        "unet": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "qwen-image-edit-2511-Q4_0.gguf"}},
        "lora": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["unet", 0], "lora_name": "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", "strength_model": 1.0}},
        "aura": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["lora", 0], "shift": 3.1}},
        "norm": {"class_type": "CFGNorm", "inputs": {"model": ["aura", 0], "strength": 1.0}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_2.5_vl_7b_fp8_scaled.safetensors", "type": "qwen_image", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
    }
    pics = {}
    for i, r in enumerate(refs[:3]):
        g[f"li{i}"] = {"class_type": "LoadImage", "inputs": {"image": upload(r)}}
        g[f"sc{i}"] = {"class_type": "FluxKontextImageScale", "inputs": {"image": [f"li{i}", 0]}}
        pics[f"image{i + 1}"] = [f"sc{i}", 0]
    base = {"clip": ["clip", 0], "vae": ["vae", 0], **pics}
    g["pos"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {**base, "prompt": prompt}}
    g["neg"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {**base, "prompt": ""}}
    g["en"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["sc0", 0], "vae": ["vae", 0]}}
    g["k"] = {"class_type": "KSampler", "inputs": {"model": ["norm", 0], "seed": seed, "steps": steps, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "positive": ["pos", 0], "negative": ["neg", 0], "latent_image": ["en", 0], "denoise": 1.0}}
    g["dec"] = {"class_type": "VAEDecode", "inputs": {"samples": ["k", 0], "vae": ["vae", 0]}}
    g["save"] = {"class_type": "SaveImage", "inputs": {"images": ["dec", 0], "filename_prefix": "qwen"}}
    return run(g, out)
