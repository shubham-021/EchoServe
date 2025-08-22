from fastapi import HTTPException
from main import app
from RoomManager import room_manager
from Socket import broadcast_to_room, active_peers, cleanup_peer

@app.post("/rooms")
async def create_room():
    room_code = room_manager.create_room()
    return {"room_code": room_code, "message": "Room created successfully"}

@app.get("/rooms/{room_code}")
async def get_room_info(room_code: str):
    room = room_manager.get_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
        
    peers_info = []
    for peer_id in room.peers.keys():
        peers_info.append({
            "peer_id": peer_id,
            "has_video": room.has_video_track(peer_id),
            "has_audio": room.has_audio_track(peer_id),
            "joined_at": room.peer_sessions[peer_id]["joined_at"]
        })
        
    return {
        "room_code": room_code,
        "peer_count": room.get_peer_count(),
        "active_video_streams": room.get_active_video_count(),
        "active_audio_streams": room.get_active_audio_count(),
        "peers": peers_info
    }

@app.delete("/rooms/{room_code}")
async def close_room(room_code: str):
    room = room_manager.get_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    # Notify all peers that room is closing
    await broadcast_to_room(room_code, {
        "type": "room-closed",
        "message": "Room has been closed by admin"
    })
    
    # Clean up all peers
    peer_ids = list(room.peers.keys())
    for peer_id in peer_ids:
        await cleanup_peer(room_code, peer_id)
        
    return {"message": "Room closed successfully"}

@app.get("/rooms")
async def list_rooms():
    rooms_info = []
    for room_code, room in room_manager.rooms.items():
        rooms_info.append({
            "room_code": room_code,
            "peer_count": room.get_peer_count(),
            "active_video_streams": room.get_active_video_count(),
            "active_audio_streams": room.get_active_audio_count()
        })
    
    return {
        "total_rooms": room_manager.get_room_count(),
        "rooms": rooms_info
    }

# Health check endpoint
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "total_rooms": room_manager.get_room_count(),
        "total_active_peers": len(active_peers)
    }
