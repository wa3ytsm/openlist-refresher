@echo off

rem Install dependencies using Chinese mirror to fix network issues

echo Installing dependencies with Chinese mirror...
echo.

rem Install main dependencies with Tsinghua mirror
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple/

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Error: Failed to install dependencies with Tsinghua mirror
    echo Try another mirror...
    echo.
    
    rem Try Alibaba mirror
    pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
    
    if %ERRORLEVEL% NEQ 0 (
        echo.
        echo Error: Failed to install dependencies with Alibaba mirror
        echo Please check your network connection and try again
        pause
        exit /b 1
    )
)

echo.
echo Dependencies installed successfully!
echo Now you can run the packaging script.
pause