@echo off
set TASK_NAME=HotEventsSpider
set TASK_TIME=09:00
set "SCRIPT_DIR=%~dp0"
set "TASK_SCRIPT=%SCRIPT_DIR%hot_events_exec.bat"

:: 写入 hot_events_exec.bat
echo @echo off > "%TASK_SCRIPT%"
echo cd /d "%SCRIPT_DIR%" >> "%TASK_SCRIPT%"
echo "E:\anaconda3\envs\bishe\python.exe" -m scrapy crawl hot_events_spider >> hot_events_task.log 2^>^&1 >> "%TASK_SCRIPT%"

:: 创建任务
schtasks /Create ^
 /TN "%TASK_NAME%" ^
 /TR "\"%TASK_SCRIPT%\"" ^
 /SC DAILY ^
 /ST %TASK_TIME% ^
 /RL HIGHEST ^
 /F

echo.
echo [√] 已添加定时任务，每天 %TASK_TIME% 运行 HotEventsSpider
pause