import requests
from typing import List, Dict, Optional

AUR_RPC_URL = "https://aur.archlinux.org/rpc/v5/"

class AurClient:
    def __init__(self):
        self.session = requests.Session()

    def search(self, query: str) -> List[Dict]:
        """
        Search for packages in the AUR.
        """
        if not query or len(query) < 2:
            return []
            
        params = {
            "v": 5,
            "type": "search",
            "arg": query,
            "by": "name-desc"
        }
        
        try:
            response = self.session.get(AUR_RPC_URL + "search/" + query, params=params, timeout=5)
            response.raise_for_status()
            data = response.json()
            
            if data.get("resultcount", 0) > 0:
                return data.get("results", [])
            return []
        except Exception as e:
            print(f"Error searching AUR: {e}")
            return []

    def info(self, names: List[str]) -> List[Dict]:
        """
        Get details for specific packages.
        """
        if not names:
            return []

        params = {
            "v": 5,
            "type": "info",
            "arg[]": names
        }

        try:
            # Note: The v5 API uses 'arg[]' for multiple arguments in info queries, 
            # but requests handles list in params correctly if we just pass the list.
            # However, for 'info' type, the documentation says: 
            # GET /rpc/v5/info/package_name
            # Or for multiple: ?v=5&type=info&arg[]=pkg1&arg[]=pkg2
            
            # Let's construct the URL properly for multi-info if needed, 
            # but requests params with list usually works as arg=val&arg=val2.
            # AUR expects arg[]=val1&arg[]=val2
            
            # We need to manually handle the list param key for requests to format it as arg[]
            # or use the 'info' endpoint directly if it's a single package.
            
            # Actually, let's just use the query params strictly.
            
            payload = [('v', '5'), ('type', 'info')]
            for name in names:
                payload.append(('arg[]', name))
                
            response = self.session.get(AUR_RPC_URL + "info", params=payload, timeout=5)
            response.raise_for_status()
            data = response.json()
            
            return data.get("results", [])
        except Exception as e:
            print(f"Error fetching AUR info: {e}")
            return []
