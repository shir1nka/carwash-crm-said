import os
import json
from dataclasses import dataclass
from typing import Optional


@dataclass
class CameraConfig:
    name: str
    rtsp_url: str
    role: str
    post_number: int = 1


@dataclass
class EdgeConfig:
    location_id: str
    api_url: str = "http://localhost:8000"
    api_key: str = ""
    cameras: list[CameraConfig] = None
    sync_interval: int = 30
    confidence_threshold: float = 0.75

    @classmethod
    def from_env(cls):
        location_id = os.getenv("LOCATION_ID", "demo")
        api_url = os.getenv("API_URL", "http://localhost:8000")
        api_key = os.getenv("API_KEY", "")
        sync_interval = int(os.getenv("SYNC_INTERVAL", "30"))
        conf_threshold = float(os.getenv("CONFIDENCE_THRESHOLD", "0.75"))

        cameras = []
        for i in range(1, 5):
            url = os.getenv(f"CAM{i}_URL")
            role = os.getenv(f"CAM{i}_ROLE", "")
            name = os.getenv(f"CAM{i}_NAME", f"cam{i}")
            post = int(os.getenv(f"CAM{i}_POST", "1"))
            if url:
                cameras.append(CameraConfig(name=name, rtsp_url=url, role=role, post_number=post))

        return cls(
            location_id=location_id,
            api_url=api_url,
            api_key=api_key,
            cameras=cameras,
            sync_interval=sync_interval,
            confidence_threshold=conf_threshold,
        )


config = EdgeConfig.from_env()
