@echo off
chcp 65001 >nul
cd /d "C:\Users\MA\Desktop\人工智能实验\期末作业\RAG检索增强生成"
call .venv\Scripts\activate.bat
python app.py
pause
