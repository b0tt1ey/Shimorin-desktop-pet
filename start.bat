@echo off
REM Shimorin桌宠启动器 — 自动加载 .env 中的 API 配置
echo.
echo  ^>^>  Shimorin桌宠 正在启动...
echo  ^>^>  配置来源：.env 文件
echo.
python main.py
if errorlevel 1 (
    echo.
    echo  [错误] 启动失败，请检查依赖：pip install PyQt5
    pause
)
