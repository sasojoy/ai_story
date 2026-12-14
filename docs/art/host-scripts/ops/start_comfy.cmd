@echo off
rem ComfyUI (2026-11-03): the studio's image generator, FLUX.2 klein on 127.0.0.1:8188.
rem Models are loaded on demand, so an idle ComfyUI costs almost no VRAM.
rem ASCII only in this file: Chinese rem lines break batch parsing under cp950.
"C:\ComfyUI\.venv\Scripts\python.exe" -u main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch > comfy_out.log 2> comfy_err.log
