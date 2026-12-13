@echo off
rem Studio for the LIVE site (2026-11-03). Painted locally by ComfyUI/klein (free);
rem only the Claude review costs money. 2026-11-05 Joy: keep painting even outside power
rem save (--anytime) -- orders must still be filled. Cost: klein (10 GiB) evicts the
rem game model (gemma4:12b, 9.1 GiB) on this 12 GiB card while a job is painting.
rem ASCII only in this file: Chinese rem lines break batch parsing under cp950.
set TIANXIA_PROFILE=week7
set TIANXIA_DB=C:\Users\User\Documents\ai_story-tianxia\saves\tianxia.db
set TIANXIA_STUDIO_BACKEND=local
set TIANXIA_COMFY_STEPS=8
set PYTHONIOENCODING=utf-8
"C:\Users\User\Documents\ai_story-tianxia\.venv\Scripts\python.exe" -u run_studio.py --anytime > studio_out.log 2> studio_err.log
