@echo off
rem Schedule this file in Windows Task Scheduler (for example every Monday 08:00).
cd /d "%~dp0"
python run_pipeline.py >> reports\run_log.txt 2>&1
