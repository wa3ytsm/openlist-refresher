from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List, Optional
import json
import requests
import webbrowser
import os
import sys
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta

from database import init_db, StorageConfig, OpenListConfig
from services.openlist import OpenListClient
from services.cloud189 import Cloud189Client
from logger import log_operation, log_info, log_error, log_warning, clean_old_logs, get_log_dir, get_current_log_path

# 获取当前文件所在目录
current_dir = os.path.dirname(os.path.abspath(__file__))

# 兼容开发环境和打包环境
if getattr(sys, 'frozen', False):
    # 打包后的环境
    base_path = sys._MEIPASS
    templates_dir = os.path.join(base_path, 'templates')
else:
    # 开发环境
    base_path = current_dir
    templates_dir = os.path.join(current_dir, 'templates')

# 创建Jinja2模板实例
templates = Jinja2Templates(directory=templates_dir)

app = FastAPI(title="OpenList Refresher")

# 应用配置
PORT = 8349

# 全局调度器实例
global_scheduler = None
# 全局OpenList客户端实例
global_ol_client = None
# 应用启动时间
app_start_time = datetime.now()

class ConfigUpdate(BaseModel):
    storage_id: int
    mount_path: str
    username: str
    password: str

class OpenListConfigUpdate(BaseModel):
    url: str
    username: str
    password: str
    refresh_cron: Optional[str] = '1 0 * * *'

@app.on_event("startup")
def startup_event():
    init_db()
    # 清理30天前的日志文件
    clean_old_logs()
    start_scheduler()
    # 自动打开浏览器
    url = f"http://127.0.0.1:{PORT}"
    if not os.environ.get('APP_DATA_DIR'):
        log_info(f"正在打开浏览器访问: {url}")
        webbrowser.open(url)
    else:
        log_info(f"Docker/Headless模式启动，请手动访问: {url}")

# 获取OpenList客户端实例
def get_ol_client():
    global global_ol_client
    if global_ol_client is None:
        try:
            # 从数据库获取OpenList配置
            config = OpenListConfig.get_by_id(1)
            global_ol_client = OpenListClient(config.url, config.username, config.password)
            # 尝试登录，确保配置正确
            log_operation('auto', '尝试登录OpenList', None, None, f"URL: {config.url}, 用户名: {config.username}")
            if global_ol_client.login():
                log_operation('auto', 'OpenList登录成功', None, None, f"URL: {config.url}")
                log_info("OpenList客户端初始化成功")
            else:
                log_operation('auto', 'OpenList登录失败', None, None, f"URL: {config.url}")
                log_error("OpenList客户端初始化失败，登录失败")
        except OpenListConfig.DoesNotExist:
            log_warning("OpenList配置不存在，请先配置OpenList")
        except Exception as e:
            log_operation('auto', 'OpenList客户端初始化失败', None, None, str(e))
            log_error(f"OpenList客户端初始化失败: {e}")
    return global_ol_client

# 更新OpenList客户端配置
def update_ol_client():
    global global_ol_client
    global_ol_client = None
    return get_ol_client()

def start_scheduler():
    global global_scheduler
    global_scheduler = BackgroundScheduler()
    # 启动调度器
    global_scheduler.start()
    log_info("全局调度器已启动")
    
    # 从数据库获取全局刷新时间配置
    refresh_cron = '1 0 * * *'  # 默认每天凌晨0:01
    try:
        config = OpenListConfig.get_by_id(1)
        refresh_cron = config.refresh_cron
    except OpenListConfig.DoesNotExist:
        log_warning("未找到OpenList配置，使用默认刷新时间")
    
    # 添加统一的定时任务：按配置的时间执行所有已配置的存储刷新
    # 单线程顺序执行，从上到下处理每个存储
    global_scheduler.add_job(
        execute_all_refreshes,
        'cron',
        minute=refresh_cron.split()[0],
        hour=refresh_cron.split()[1],
        day=refresh_cron.split()[2],
        month=refresh_cron.split()[3],
        day_of_week=refresh_cron.split()[4],
        id='refresh_all',
        replace_existing=True
    )
    log_info(f"定时任务已启动: 按配置的时间 {refresh_cron} 执行所有已配置存储的刷新")

def check_login_status(ol_client):
    """
    检查OpenList登录状态是否有效
    :param ol_client: OpenList客户端实例
    :return: True表示登录状态有效，False表示无效
    """
    log_info("开始检测OpenList登录状态...")
    try:
        # 发送简单的API请求测试登录状态
        url = f"{ol_client.base_url}/api/admin/storage/list"
        headers = {"Authorization": ol_client.token}
        payload = {"page": 1, "size": 1}
        
        log_info(f"发送测试请求到: {url}")
        response = requests.get(
            url,
            params=payload,
            headers=headers,
            verify=False
        )
        
        log_info(f"测试请求返回状态码: {response.status_code}")
        
        # 如果返回401，说明token无效
        if response.status_code == 401:
            log_info("OpenList登录状态无效: 返回401 Unauthorized")
            return False
        
        # 解析响应，检查业务状态码
        result = response.json()
        log_info(f"测试请求返回结果: {result}")
        
        if result.get("code") == 200:
            log_info("OpenList登录状态有效")
            return True
        else:
            log_info(f"OpenList登录状态无效: 业务返回码 {result.get('code')}")
            return False
    except Exception as e:
        log_error(f"检查登录状态失败: {e}")
        return False

def check_storage_status(ol_client, mount_path):
    """
    检测单个挂载盘的状态
    :param ol_client: OpenList客户端实例
    :param mount_path: 挂载路径
    :return: True表示状态正常，False表示需要刷新
    """
    try:
        # 确保客户端已登录
        if not ol_client.token:
            if not ol_client.login():
                return False
        
        # 发送检测请求到OpenList API
        check_url = f"{ol_client.base_url}/api/fs/list"
        payload = {
            "path": mount_path,
            "password": "",
            "page": 1,
            "per_page": 0,
            "refresh": False
        }
        headers = {
            "Authorization": ol_client.token,
            "Content-Type": "application/json;charset=UTF-8"
        }
        
        # 使用requests库直接发送请求
        response = requests.post(
            check_url,
            json=payload,
            headers=headers,
            verify=False
        )
        
        # 解析响应
        response.raise_for_status()
        result = response.json()
        
        # 检查返回的code字段是否为200
        if result.get("code") == 200:
            return True
        else:
            log_info(f"存储 {mount_path} 状态异常，返回码: {result.get('code')}, 消息: {result.get('message')}")
            return False
    except Exception as e:
        # 任何异常都返回False，表示需要刷新
        log_error(f"检测存储 {mount_path} 状态失败: {e}")
        return False

def execute_all_refreshes():
    """统一执行所有已配置存储的刷新任务，单线程顺序执行"""
    log_info("开始统一执行所有已配置存储的刷新任务...")
    ol_client = get_ol_client()
    if ol_client is None:
        log_error("无法获取OpenList客户端实例，跳过刷新任务")
        return
    
    # 检查并确保登录状态有效
    if not ol_client.token or not check_login_status(ol_client):
        log_info("OpenList登录状态无效，重新登录...")
        if not ol_client.login():
            log_error("OpenList重新登录失败，跳过刷新任务")
            return
        log_info("OpenList重新登录成功")
    
    # 获取所有已配置的存储
    storages = StorageConfig.select()
    
    if not storages:
        log_info("没有已配置的存储，跳过刷新任务")
        return
    
    # 单线程顺序执行每个存储的检测和刷新
    for config in storages:
        # 获取存储详情
        storage_detail = ol_client.get_storage(config.openlist_storage_id)
        if storage_detail and "189" in storage_detail.get("driver", ""):
            mount_path = storage_detail.get("mount_path", "")
            log_info(f"开始检测存储 {mount_path} 的状态...")
            
            # 先检测存储状态
            is_healthy = check_storage_status(ol_client, mount_path)
            
            if is_healthy:
                log_info(f"存储 {mount_path} 状态正常，不需要刷新")
            else:
                log_info(f"存储 {mount_path} 状态异常，执行刷新操作")
                # 执行刷新，等待完成后再执行下一个
                refresh_storage_by_id(config.openlist_storage_id)
    
    log_info("所有已配置存储的刷新任务执行完成")

def refresh_storage_by_id(storage_id):
    """根据存储ID刷新存储"""
    ol_client = get_ol_client()
    if ol_client is None:
        log_error("无法获取OpenList客户端实例，跳过刷新")
        return
        
    # 获取存储详情
    storage = ol_client.get_storage(storage_id)
    if not storage:
        log_error(f"存储ID {storage_id} 不存在")
        return
    # 获取存储配置
    config = StorageConfig.get_or_none(StorageConfig.openlist_storage_id == storage_id)
    if not config:
        log_error(f"存储ID {storage_id} 未配置")
        return
    # 执行刷新
    refresh_single_storage(storage, config.cloud_username, config.cloud_password, ol_client)

def auto_check_and_refresh():
    """兼容旧的自动检查函数"""
    log_info("开始执行定时检查...")
    schedule_storage_refreshes()

def refresh_single_storage(storage_data, username, password, ol_client, log_type='auto'):
    """
    刷新单个存储
    :param storage_data: 存储数据
    :param username: 用户名
    :param password: 密码
    :param ol_client: OpenList客户端
    :param log_type: 日志类型，'auto' 或 'manual'
    """
    storage_id = storage_data['id']
    mount_path = storage_data['mount_path']
    
    log_operation(log_type, "开始刷新存储", storage_id, mount_path)
    
    cloud_client = Cloud189Client(headless=True)
    cookie = cloud_client.login_and_get_cookie(username, password)
    if cookie:
        success = ol_client.update_storage_cookie(storage_data, cookie)
        if success:
            log_operation(log_type, "刷新存储成功", storage_id, mount_path)
            config = StorageConfig.get_or_none(StorageConfig.openlist_storage_id == storage_id)
            if config:
                config.last_updated = datetime.now()
                config.save()
            return True
        else:
            log_operation(log_type, "刷新存储失败", storage_id, mount_path, "更新cookie失败")
    else:
        log_operation(log_type, "刷新存储失败", storage_id, mount_path, "获取cookie失败")
    return False

# 路由: 主界面
@app.get("/", response_class=HTMLResponse)
def index():
    # 使用Jinja2模板引擎渲染模板
    return templates.TemplateResponse("index.html", {"request": {}})

# 路由: 获取OpenList配置
@app.get("/api/openlist/config")
def get_openlist_config():
    try:
        config = OpenListConfig.get_by_id(1)
        return {
            "url": config.url,
            "username": config.username,
            "password": config.password,
            "refresh_cron": config.refresh_cron
        }
    except OpenListConfig.DoesNotExist:
        return {
            "url": "",
            "username": "",
            "password": "",
            "refresh_cron": "1 0 * * *"
        }

# 路由: 更新OpenList配置
@app.post("/api/openlist/config")
def update_openlist_config(data: OpenListConfigUpdate):
    try:
        config, created = OpenListConfig.get_or_create(
            id=1,
            defaults={
                "url": data.url,
                "username": data.username,
                "password": data.password,
                "refresh_cron": data.refresh_cron
            }
        )
        
        old_refresh_cron = config.refresh_cron if not created else None
        
        if created:
            # 新建OpenList配置
            log_operation('manual', '新建OpenList配置', None, None,
                        f"URL: {data.url}, 用户名: {data.username}, 刷新时间: {data.refresh_cron}")
        else:
            # 更新OpenList配置
            log_operation('manual', '更新OpenList配置', None, None,
                        f"URL: {data.url}, 用户名: {data.username}, 刷新时间: {data.refresh_cron}")
            config.url = data.url
            config.username = data.username
            config.password = data.password
            config.refresh_cron = data.refresh_cron
            config.last_updated = datetime.now()
            config.save()
        
        # 重新初始化OpenList客户端
        update_ol_client()
        
        # 如果刷新时间发生变化，重新配置定时任务
        if not created and old_refresh_cron != data.refresh_cron:
            # 移除旧的刷新任务
            global_scheduler.remove_job('refresh_all')
            # 添加新的刷新任务
            global_scheduler.add_job(
                execute_all_refreshes,
                'cron',
                minute=data.refresh_cron.split()[0],
                hour=data.refresh_cron.split()[1],
                day=data.refresh_cron.split()[2],
                month=data.refresh_cron.split()[3],
                day_of_week=data.refresh_cron.split()[4],
                id='refresh_all',
                replace_existing=True
            )
            log_info(f"已更新全局刷新任务时间: {data.refresh_cron}")
        
        return {"message": "OpenList配置已保存"}
    except Exception as e:
        log_error(f"更新OpenList配置失败: {e}")
        log_operation('manual', '更新OpenList配置失败', None, None, str(e))
        raise HTTPException(status_code=500, detail="更新OpenList配置失败")

# 路由: 获取存储列表
@app.get("/api/storages")
def get_storages():
    ol_client = get_ol_client()
    if ol_client is None:
        return []
    
    # 检查并确保登录状态有效
    if not ol_client.token or not check_login_status(ol_client):
        log_info("OpenList登录状态无效，重新登录...")
        if not ol_client.login():
            log_error("OpenList重新登录失败，返回空存储列表")
            return []
        log_info("OpenList重新登录成功")
        
    storages = ol_client.get_storages()
    result = []
    for s in storages:
        config = StorageConfig.get_or_none(StorageConfig.openlist_storage_id == s['id'])
        # 优化已配置判断：只有当配置存在且账号和密码都非空时才认为是已配置
        has_valid_config = config is not None and config.cloud_username and config.cloud_password
        s_info = {
            "id": s['id'],
            "mount_path": s['mount_path'],
            "driver": s['driver'],
            "status": s.get('status', ''),
            "has_config": has_valid_config,
            "username": config.cloud_username if config else "",
            "password": config.cloud_password if config else "",
            "last_updated": config.last_updated if config else None
        }
        result.append(s_info)
    return result

# 路由: 更新配置
@app.post("/api/config")
def update_config(data: ConfigUpdate):
    config, created = StorageConfig.get_or_create(
        openlist_storage_id=data.storage_id,
        defaults={
            "openlist_mount_path": data.mount_path,
            "cloud_username": data.username,
            "cloud_password": data.password
        }
    )
    
    if created:
        # 新建配置
        log_operation('manual', '新建存储配置', data.storage_id, data.mount_path,
                    f"账号: {data.username}")
    else:
        # 更新配置
        log_operation('manual', '更新存储配置', data.storage_id, data.mount_path,
                    f"账号: {data.username}")
        config.cloud_username = data.username
        config.cloud_password = data.password
        config.openlist_mount_path = data.mount_path
        config.save()
    return {"message": "配置已保存"}

# 路由: 手动刷新
@app.post("/api/refresh/{storage_id}")
def manual_refresh(storage_id: int, background_tasks: BackgroundTasks):
    ol_client = get_ol_client()
    if ol_client is None:
        raise HTTPException(status_code=500, detail="OpenList客户端未初始化")
        
    storage = ol_client.get_storage(storage_id)
    if not storage:
        raise HTTPException(status_code=404, detail="OpenList 中未找到该存储")
    
    config = StorageConfig.get_or_none(StorageConfig.openlist_storage_id == storage_id)
    if not config or not config.cloud_username or not config.cloud_password:
        raise HTTPException(status_code=400, detail="该存储尚未配置有效账号信息")
    
    log_operation('manual', '手动刷新存储请求', storage_id, storage['mount_path'])
    background_tasks.add_task(refresh_single_storage, storage, config.cloud_username, config.cloud_password, ol_client, 'manual')
    return {"message": "后台刷新任务已启动"}

# 路由: 获取日志内容
@app.get("/api/logs")
def get_logs(line_count: int = 100):
    """
    获取日志内容，只显示当天当次启动后的日志
    :param line_count: 返回的日志行数，默认100行
    """
    # 动态获取当天日期
    today_date = datetime.now().strftime('%Y-%m-%d')
    log_dir = get_log_dir()
    log_file_path = os.path.join(log_dir, f'refresh_{today_date}.log')
    logs = []
    
    try:
        if not os.path.exists(log_file_path):
            return []

        # 读取日志文件
        with open(log_file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # 过滤出当天且在应用启动时间之后的日志
        startup_logs = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # 提取日志时间
            if len(line) >= 19:
                try:
                    log_time_str = line[:19]  # 提取完整时间字符串
                    log_date = log_time_str[:10]  # 提取日期部分
                    
                    if log_date == today_date:
                        # 将日志时间转换为datetime对象
                        log_time = datetime.strptime(log_time_str, '%Y-%m-%d %H:%M:%S')
                        # 只保留应用启动时间之后的日志
                        if log_time >= app_start_time:
                            startup_logs.append(line)
                except ValueError:
                    continue
        
        # 获取最后line_count行
        recent_lines = startup_logs[-line_count:] if len(startup_logs) > line_count else startup_logs
        
        for line in recent_lines:
            try:
                # 提取时间（前19个字符：2026-01-10 12:00:00）
                time_part = line[:19]
                
                # 查找日志级别结束位置
                info_pos = line.find(' - INFO - ')
                error_pos = line.find(' - ERROR - ')
                warn_pos = line.find(' - WARNING - ')
                debug_pos = line.find(' - DEBUG - ')
                
                level_pos = max(info_pos, error_pos, warn_pos, debug_pos)
                if level_pos == -1:
                    # 如果没有找到日志级别，使用原始行
                    logs.append({
                        "time": time_part,
                        "type": "",
                        "content": line[19:].strip()
                    })
                    continue
                
                # 提取日志内容部分
                content_part = line[level_pos + 10:].strip()  # 跳过 " - INFO - " 等前缀
                
                # 解析内容部分，提取日志类型和操作
                if content_part.startswith('['):
                    # 提取日志类型 [auto] 或 [manual]
                    log_type_end = content_part.find(']')
                    if log_type_end > 0:
                        log_type = content_part[1:log_type_end]
                        
                        # 提取操作内容
                        operation_start = log_type_end + 1  # 跳过 "]"
                        # 处理可能的空格
                        while operation_start < len(content_part) and content_part[operation_start] == ' ':
                            operation_start += 1
                        operation_part = content_part[operation_start:]
                        
                        logs.append({
                            "time": time_part,
                            "type": log_type,
                            "content": operation_part
                        })
                        continue
                
                # 如果没有找到日志类型，添加为普通日志
                logs.append({
                    "time": time_part,
                    "type": "",
                    "content": content_part
                })
            except Exception as e:
                # 如果解析失败，直接添加原始日志行
                logs.append({
                    "time": line[:19] if len(line) >= 19 else "",
                    "type": "",
                    "content": line
                })
    except FileNotFoundError:
        logs.append({
            "time": "",
            "type": "",
            "content": "日志文件不存在"
        })
    except Exception as e:
        logs.append({
            "time": "",
            "type": "",
            "content": f"读取日志失败: {e}"
        })
    
    return logs

# 路由: 退出程序
@app.post("/api/exit")
def exit_program():
    log_info("收到退出请求，正在关闭所有进程...")
    log_operation('manual', '用户退出程序')
    # 使用os._exit()直接终止进程
    os._exit(0)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)