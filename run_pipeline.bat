@echo off
REM Daily run via Windows Task Scheduler (see README, section "Automation")
cd /d "%~dp0"
python etl\run_pipeline.py
