# Windows 单文件打包操作文档

## 1. 环境准备

### 1.1 安装 Python
在 Windows 上安装 Python 3.9+（与开发环境版本一致），确保勾选 "Add Python to PATH" 选项。

### 1.2 安装项目依赖
```bash
pip install -r requirements.txt
```

### 1.3 安装 PyInstaller
```bash
pip install pyinstaller
```

## 2. 代码兼容性修改

### 2.1 数据库路径修改
确保数据库文件路径在打包前后都能正确访问：

修改 `database.py` 文件：
```python
# 原代码
# db = SqliteDatabase('openlist_refresher.db')

# 修改后
import os
db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'openlist_refresher.db')
db = SqliteDatabase(db_path)
```

### 2.2 模板文件路径修改
确保 FastAPI 能正确找到模板文件：

修改 `main.py` 文件，添加模板目录的正确路径：

```python
from fastapi.templating import Jinja2Templates
import os

# 获取当前文件所在目录
current_dir = os.path.dirname(os.path.abspath(__file__))

# 创建 Jinja2 模板实例
# 原代码
# templates = Jinja2Templates(directory="templates")

# 修改后
# 兼容开发环境和打包环境
if getattr(sys, 'frozen', False):
    # 打包后的环境
    templates_dir = os.path.join(os.path.dirname(sys.executable), 'templates')
else:
    # 开发环境
    templates_dir = os.path.join(current_dir, 'templates')

templates = Jinja2Templates(directory=templates_dir)
```

### 2.3 日志目录路径修改
确保日志目录在打包前后都能正确创建：

修改 `main.py` 文件：

```python
import os
import sys

# 创建Log文件夹
# 原代码
# LOG_DIR = os.path.join(os.path.dirname(__file__), 'Log')

# 修改后
if getattr(sys, 'frozen', False):
    # 打包后的环境
    LOG_DIR = os.path.join(os.path.dirname(sys.executable), 'Log')
else:
    # 开发环境
    LOG_DIR = os.path.join(os.path.dirname(__file__), 'Log')
```

### 2.4 确保服务模块能正确导入
检查 `main.py` 中对服务模块的导入，确保使用相对导入或正确的绝对导入：

```python
# 确保服务模块能正确导入
from services.openlist import OpenListClient
from services.cloud189 import Cloud189Client
```

## 3. 打包操作

### 3.1 创建打包脚本
在项目根目录创建 `package.bat` 脚本：

```batch
@echo off
setlocal

:: 设置项目根目录
set PROJECT_ROOT=%~dp0

:: 确保在项目根目录执行
cd /d %PROJECT_ROOT%

:: 清理之前的打包文件
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build
if exist __pycache__ rmdir /s /q __pycache__
if exist "*.spec" del /f /q "*.spec"

:: 使用 PyInstaller 打包
pyinstaller ^
    --onefile ^
    --name "openlist_refresher" ^
    --add-data "templates;templates" ^
    --add-data "services;services" ^
    main.py

:: 复制数据库文件到打包目录（仅用于参考，实际运行时会自动创建）
if exist "openlist_refresher.db" copy "openlist_refresher.db" "dist\"

:: 复制说明文件
copy "README.md" "dist\" 2>nul || echo README.md not found

:: 完成提示
echo 打包完成！
echo 可执行文件位于：%PROJECT_ROOT%dist\openlist_refresher.exe
echo 数据库文件和日志目录会自动创建在可执行文件同一目录下

endlocal
pause
```

### 3.2 执行打包
双击运行 `package.bat` 脚本，等待打包完成。

## 4. 打包后文件结构

打包完成后，`dist` 目录下会生成以下文件：

```
dist/
├── openlist_refresher.exe      # 主可执行文件
├── openlist_refresher.db       # 数据库文件（如果已存在）
└── README.md                   # 说明文件（如果存在）
```

运行 `openlist_refresher.exe` 后，会自动创建：
- `openlist_refresher.db`（如果不存在）
- `Log/` 目录（用于存放日志文件）

## 5. 运行说明

### 5.1 首次运行
1. 将 `openlist_refresher.exe` 复制到任意目录
2. 双击运行 `openlist_refresher.exe`
3. 程序会自动创建数据库文件和日志目录
4. 浏览器会自动打开管理界面（默认 http://localhost:8349）

### 5.2 后续运行
1. 确保 `openlist_refresher.exe` 和 `openlist_refresher.db` 在同一目录
2. 双击运行 `openlist_refresher.exe` 即可

## 6. 代码修改与重新打包

### 6.1 修改主代码
在开发环境中修改代码后，确保：
1. 代码兼容开发环境和打包环境
2. 所有路径使用动态获取方式（如 `os.path.abspath(__file__)`）
3. 使用 `getattr(sys, 'frozen', False)` 判断是否为打包环境

### 6.2 重新打包
1. 确保所有修改已保存
2. 重新运行 `package.bat` 脚本
3. 新的 `openlist_refresher.exe` 会覆盖旧文件

## 7. 常见问题解决

### 7.1 打包后无法找到模板文件
确保在 `pyinstaller` 命令中正确添加了 `--add-data "templates;templates"` 参数。

### 7.2 打包后数据库文件未创建
确保数据库路径设置正确，使用 `os.path.dirname(os.path.abspath(__file__))` 获取当前目录。

### 7.3 运行时出现模块导入错误
确保所有依赖都已正确安装，并在 `requirements.txt` 中列出。

### 7.4 端口被占用
修改 `main.py` 中的端口配置，或在运行前确保指定端口未被占用。

## 8. 注意事项

1. **数据库独立性**：数据库文件 `openlist_refresher.db` 不打包到可执行文件中，需与 `.exe` 文件放在同一目录。
2. **环境兼容性**：代码中需使用条件判断兼容开发环境和打包环境。
3. **依赖完整性**：确保所有依赖都已添加到 `requirements.txt` 中。
4. **路径动态获取**：所有文件路径都应使用动态方式获取，避免硬编码。
5. **日志目录**：日志目录会自动创建在可执行文件同一目录下。
6. **备份数据库**：定期备份 `openlist_refresher.db` 文件，避免数据丢失。

## 9. 版本控制

| 版本 | 日期       | 描述               |
|------|------------|--------------------|
| 1.0  | 2026-01-10 | 初始版本           |
| 1.1  | YYYY-MM-DD | 更新代码兼容逻辑   |
| 1.2  | YYYY-MM-DD | 优化打包脚本       |
