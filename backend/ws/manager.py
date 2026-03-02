from fastapi import WebSocket
from typing import Dict, List

class ConnectionManager:
    def __init__(self):
        # Format: {"project_id:stage": [websocket1, websocket2]}
        self.active_connections: Dict[str, List[WebSocket]] = {}

    def get_room_id(self, project_id: str, stage: str) -> str:
        return f"{project_id}:{stage}"

    async def connect(self, websocket: WebSocket, project_id: str, stage: str):
        await websocket.accept()
        room_id = self.get_room_id(project_id, stage)
        if room_id not in self.active_connections:
            self.active_connections[room_id] = []
        self.active_connections[room_id].append(websocket)

    def disconnect(self, websocket: WebSocket, project_id: str, stage: str):
        room_id = self.get_room_id(project_id, stage)
        if room_id in self.active_connections:
            self.active_connections[room_id].remove(websocket)
            if not self.active_connections[room_id]:
                del self.active_connections[room_id]

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast(self, message: str, project_id: str, stage: str):
        room_id = self.get_room_id(project_id, stage)
        if room_id in self.active_connections:
            for connection in self.active_connections[room_id]:
                try:
                    await connection.send_text(message)
                except Exception:
                    pass

manager = ConnectionManager()
