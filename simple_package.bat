@echo off

rem Simple packaging script for Windows

rem Step 1: Install dependencies
echo 1. Installing dependencies...
rem Try Tsinghua mirror first
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple/
if %ERRORLEVEL% NEQ 0 (
    echo Trying Alibaba mirror...
    pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
    if %ERRORLEVEL% NEQ 0 (
        echo Error: Failed to install dependencies with both mirrors
        pause
        exit /b 1
    )
)

rem Step 2: Install PyInstaller
echo 2. Installing PyInstaller...
rem Try Tsinghua mirror first
pip install pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple/
if %ERRORLEVEL% NEQ 0 (
    echo Trying Alibaba mirror...
    pip install pyinstaller -i https://mirrors.aliyun.com/pypi/simple/
    if %ERRORLEVEL% NEQ 0 (
        echo Error: Failed to install PyInstaller with both mirrors
        pause
        exit /b 1
    )
)

rem Step 3: Clean up old files
echo 3. Cleaning up old files...
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build
if exist __pycache__ rmdir /s /q __pycache__
if exist "*.spec" del /f /q "*.spec"

rem Step 4: Package the application
echo 4. Packaging application...
python -m PyInstaller --onefile --name openlist_refresher --add-data templates;templates --add-data services;services main.py

rem Step 5: Check result
echo 5. Checking packaging result...
if exist dist\openlist_refresher.exe (
    echo Success! Executable created at: dist\openlist_refresher.exe
    echo Database file and log directory will be created automatically when running the executable
) else (
    echo Error: Packaging failed
    pause
    exit /b 1
)

echo Packaging completed!
pause