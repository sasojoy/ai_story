@echo off
rem Studio for the TEST site (2026-11-01): same DB and profile as start_test_server.cmd.
rem Keys are NOT written here: GEMINI_API_KEY and ANTHROPIC_API_KEY come from the User
rem environment (set once with [Environment]::SetEnvironmentVariable(..., "User")).
rem A terminal started after they were set inherits them automatically.
rem ASCII only: Chinese comments here break batch parsing under cp950.
set TIANXIA_PROFILE=season21
set TIANXIA_DB=C:\Users\User\Documents\ai_story-tianxia\.claude\worktrees\jianfa\saves\test-develop.db
set PYTHONIOENCODING=utf-8
cd /d C:\Users\User\Documents\ai_story-tianxia\.claude\worktrees\jianfa
"C:\Users\User\Documents\ai_story-tianxia\.venv\Scripts\python.exe" -u "C:\Users\User\Documents\ai_story-tianxia\.claude\worktrees\jianfa\run_studio.py" > studio_out.log 2> studio_err.log
