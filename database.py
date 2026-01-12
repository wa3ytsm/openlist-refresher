from peewee import *
from peewee import SQL
import datetime
import os
import sys

# 获取数据库文件路径，兼容开发环境和打包环境
def get_db_path():
    app_data_dir = os.environ.get('APP_DATA_DIR')
    if app_data_dir:
        return os.path.join(app_data_dir, 'openlist_refresher.db')
        
    if getattr(sys, 'frozen', False):
        # 打包后的环境：数据库文件与可执行文件在同一目录
        return os.path.join(os.path.dirname(sys.executable), 'openlist_refresher.db')
    else:
        # 开发环境：数据库文件与代码文件在同一目录
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'openlist_refresher.db')

db_path = get_db_path()
db = SqliteDatabase(db_path)

class BaseModel(Model):
    class Meta:
        database = db

class OpenListConfig(BaseModel):
    id = IntegerField(primary_key=True, default=1)
    url = CharField()
    username = CharField()
    password = CharField()
    refresh_cron = CharField(default='1 0 * * *')  # 全局刷新时间，默认每天凌晨0:01
    last_updated = DateTimeField(default=datetime.datetime.now)
    
    class Meta:
        constraints = [SQL('UNIQUE (id)')]

class StorageConfig(BaseModel):
    openlist_storage_id = IntegerField(unique=True)
    openlist_mount_path = CharField()
    cloud_username = CharField()
    cloud_password = CharField()
    last_updated = DateTimeField(default=datetime.datetime.now)

def init_db():
    db.connect()
    db.create_tables([OpenListConfig, StorageConfig])

if __name__ == "__main__":
    init_db()
