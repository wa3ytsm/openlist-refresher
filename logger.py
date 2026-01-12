import logging
import os
import sys
from datetime import datetime, timedelta

# 路径处理
app_data_dir = os.environ.get('APP_DATA_DIR')
if app_data_dir:
    LOG_DIR = os.path.join(app_data_dir, 'Log')
elif getattr(sys, 'frozen', False):
    # 打包后的环境
    LOG_DIR = os.path.join(os.path.dirname(sys.executable), 'Log')
else:
    # 开发环境
    LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Log')

os.makedirs(LOG_DIR, exist_ok=True)

# Logger初始化
logger = logging.getLogger("OpenListLogger")
logger.setLevel(logging.INFO)
logger.propagate = False

current_handler_date = None

def _get_log_filename():
    return f'refresh_{datetime.now().strftime("%Y-%m-%d")}.log'

def _setup_handler():
    """确保Logger使用当天的日志文件"""
    global current_handler_date
    now_date = datetime.now().strftime("%Y-%m-%d")
    
    # 如果日期没变且已有handler，直接返回
    if current_handler_date == now_date and logger.handlers:
        return

    # 清除旧handler
    logger.handlers.clear()
    
    # 重新添加handler
    current_handler_date = now_date
    log_file = os.path.join(LOG_DIR, _get_log_filename())
    
    # 格式化器
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', '%Y-%m-%d %H:%M:%S')
    
    # 文件Handler
    try:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception as e:
        print(f"无法创建日志文件Handler: {e}")
    
    # 控制台Handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

def log_operation(log_type, operation, storage_id=None, mount_path=None, details=None):
    """
    记录操作日志
    :param log_type: 日志类型，'auto' 或 'manual'
    :param operation: 操作内容
    :param storage_id: 存储ID
    :param mount_path: 挂载路径
    :param details: 详细信息
    """
    _setup_handler() # 确保Handler是今天的
    storage_info = f"[存储ID: {storage_id}, 路径: {mount_path}]" if storage_id and mount_path else ""
    full_message = f"[{log_type}] {operation} {storage_info} {details if details else ''}"
    logger.info(full_message)

def log_info(message):
    """记录普通INFO日志"""
    _setup_handler()
    logger.info(message)

def log_error(message):
    """记录ERROR日志"""
    _setup_handler()
    logger.error(message)

def log_warning(message):
    """记录WARNING日志"""
    _setup_handler()
    logger.warning(message)

def get_current_log_path():
    """获取当前正在写入的日志文件路径"""
    return os.path.join(LOG_DIR, _get_log_filename())

def get_log_dir():
    """获取日志目录"""
    return LOG_DIR

def clean_old_logs():
    """清理30天前的日志文件"""
    _setup_handler()
    thirty_days_ago = datetime.now() - timedelta(days=30)
    try:
        if not os.path.exists(LOG_DIR):
            return
        for filename in os.listdir(LOG_DIR):
            file_path = os.path.join(LOG_DIR, filename)
            if os.path.isfile(file_path) and filename.startswith('refresh_') and filename.endswith('.log'):
                file_mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                if file_mtime < thirty_days_ago:
                    os.remove(file_path)
                    logger.info(f"已清理旧日志文件: {filename}")
    except Exception as e:
        logger.error(f"清理旧日志文件失败: {e}")

# 初始化一次
_setup_handler()
