import requests
import json
import sys
import os

# 将上级目录添加到sys.path，以便导入logger模块
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from logger import log_info, log_error

# Configure logging
# logging.basicConfig(level=logging.INFO) # Removed
# logger = logging.getLogger(__name__) # Removed

class OpenListClient:
    def __init__(self, base_url, username, password):
        self.base_url = base_url.rstrip('/')
        self.username = username
        self.password = password
        self.token = None

    def login(self):
        url = f"{self.base_url}/api/auth/login"
        payload = {
            "username": self.username,
            "password": self.password
        }
        try:
            response = requests.post(url, json=payload, verify=False)
            response.raise_for_status()
            result = response.json()
            if result.get("code") == 200:
                self.token = result["data"]["token"]
                log_info("OpenList login successful")
                return True
            else:
                log_error(f"OpenList login failed: {result}")
                return False
        except Exception as e:
            log_error(f"Error logging into OpenList: {e}")
            return False

    def get_storages(self):
        if not self.token:
            if not self.login():
                return []

        url = f"{self.base_url}/api/admin/storage/list"
        headers = {"Authorization": self.token}
        payload = {"page": 1, "size": 100}
        
        try:
            response = requests.get(url, params=payload, headers=headers, verify=False)
            if response.status_code == 401: # Token expired
                log_info("Token expired, re-logging in...")
                if self.login():
                    headers = {"Authorization": self.token}
                    response = requests.get(url, params=payload, headers=headers, verify=False)
                else:
                    return []
            
            response.raise_for_status()
            data = response.json()
            if data.get("code") == 200:
                return data["data"]["content"]
            else:
                log_error(f"Failed to list storages: {data}")
                return []
        except Exception as e:
            log_error(f"Error getting storages: {e}")
            return []

    def get_storage(self, storage_id):
        # Fetch single storage details if needed, or find in list
        storages = self.get_storages()
        for s in storages:
            if s['id'] == storage_id:
                return s
        return None

    def update_storage_cookie(self, storage_data, new_cookie):
        if not self.token:
            if not self.login():
                return False

        url = f"{self.base_url}/api/admin/storage/update"
        headers = {"Authorization": self.token}

        # Parse 'addition' JSON string
        try:
            addition = json.loads(storage_data.get("addition", "{}"))
            addition["validate_code"] = new_cookie # Updating validate_code with cookie as requested
            storage_data["addition"] = json.dumps(addition)
            
            # Ensure status is reset or kept? User didn't specify, but usually we don't send 'status' in update if it's read-only, 
            # but in the user example it was included. 
            # Often 'status' is read-only. I will keep it as is or remove it if API rejects.
            # Safe bet: Send what we received but updated.
            
            response = requests.post(url, json=storage_data, headers=headers, verify=False)
            response.raise_for_status()
            result = response.json()
            if result.get("code") == 200:
                log_info(f"Successfully updated storage {storage_data['mount_path']}")
                return True
            else:
                log_error(f"Failed to update storage: {result}")
                return False

        except Exception as e:
            log_error(f"Error updating storage: {e}")
            return False
