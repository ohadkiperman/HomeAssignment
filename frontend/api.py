import requests


class MedBotAPI:
    def __init__(self, base_url_qa="http://localhost:8000", base_url_info="http://localhost:8002"):
        self.base_url_qa = base_url_qa
        self.base_url_info = base_url_info

    def collect_info(self, messages):
        """Call the user information collection service"""
        payload = {"conversation": messages}
        try:
            resp = requests.post(f"{self.base_url_info}/collect_info", json=payload, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def chat(self, messages, user_info):
        """Call Q&A service"""
        payload = {
            "phase": "qa",
            "messages": messages,
            "user_info": user_info,
        }
        try:
            resp = requests.post(f"{self.base_url_qa}/Q&A", json=payload, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"error": str(e)}
