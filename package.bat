@echo off
setlocal enabledelayedexpansion

:: Set project root directory
set "PROJECT_ROOT=%~dp0"

:: Change to project root directory
cd /d "%PROJECT_ROOT%"

:: Install required packages
echo Installing dependencies...
:: Try Tsinghua mirror first
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple/
if errorlevel 1 (
    echo Trying Alibaba mirror...
    pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
    if errorlevel 1 (
        echo Failed to install dependencies. Please check Python environment and requirements.txt file.
        pause
        exit /b 1
    )
)
echo Dependencies installed successfully.

:: Install PyInstaller
echo Installing PyInstaller...
:: Try Tsinghua mirror first
pip install pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple/
if errorlevel 1 (
    echo Trying Alibaba mirror...
    pip install pyinstaller -i https://mirrors.aliyun.com/pypi/simple/
    if errorlevel 1 (
        echo Failed to install PyInstaller.
        pause
        exit /b 1
    )
)
echo PyInstaller installed successfully.

:: Clean up previous build files
echo Cleaning up previous build files...
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
if exist "__pycache__" rmdir /s /q "__pycache__"
if exist "*.spec" del /f /q "*.spec"
echo Cleanup completed.

:: Package the application
echo Packaging application...
python -m PyInstaller --onefile --name "openlist_refresher" --add-data "templates;templates" --add-data "services;services" --log-level=INFO main.py

:: Check packaging result
if exist "dist\openlist_refresher.exe" (
    echo Packaging completed successfully!
    :: Copy database file to dist directory (for reference only)
    if exist "openlist_refresher.db" (
        copy "openlist_refresher.db" "dist\" 2>nul
        if errorlevel 1 (
            echo Failed to copy database file, but it won't affect program operation.
        ) else (
            echo Database file copied to dist directory.
        )
    )
    echo Executable file location: %PROJECT_ROOT%dist\openlist_refresher.exe
    echo Database file and log directory will be created automatically in the same directory as the executable file.
) else (
    echo Packaging failed. Please check the error messages above.
)

echo Press any key to exit...
pause >nul
endlocal