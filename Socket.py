from fastapi import FastAPI , WebSocket , WebSocketDisconnect , WebSocketException
from typing import Dict
from ConnectionManager import WebRTCPeer
from RoomManager import room_manager
from aiortc import RTCSessionDescription , RTCIceCandidate
import json
from main import app

active_peers: Dict[str , WebRTCPeer] = {}

@app.websocket("/ws/{room_code}/{peer_id}")
async def endpoint(websocket: WebSocket , room_code: str , peer_id: str):
    await websocket.accept()

    peer = WebRTCPeer(websocket , peer_id)
    peer.room_code = room_code
    active_peers[peer_id] = peer

    await peer.setup_track()

    room = room_manager.join_room(room_code, peer_id, peer.pc)

    await notify(room_code , peer_id)

    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            if message["type"] == "offer":
                await handle_offer(peer , message)
            elif message["type"] == "answer":
                await handle_answer(peer , message)
            elif message["type"] == "ice-candidate":
                await handle_ice(peer , message)
            elif message["type"] == "mute":
                await handle_mute(peer , message)
            elif message["type"] == "unmute":
                await handle_unmute(peer , message)
    except WebSocketDisconnect:
        await cleanup_peer(room_code, peer_id)

async def handle_offer(peer:WebRTCPeer , message):
    offer = RTCSessionDescription(sdp=message["sdp"] , type=message["type"])
    await peer.pc.setRemoteDescription(offer)

    answer = await peer.pc.createAnswer()
    await peer.pc.setLocalDescription(answer)

    await peer.websocket.send_text(json.dumps({"type":"answer", "sdp":peer.pc.localDescription.sdp}))

async def handle_answer(peer: WebRTCPeer, message):
    answer = RTCSessionDescription(sdp=message["sdp"], type=message["type"])
    await peer.pc.setRemoteDescription(answer)

async def handle_ice(peer: WebRTCPeer, message):
    candidate = RTCIceCandidate(
        candidate=message["candidate"]["candidate"],
        sdpMid=message["candidate"]["sdpMid"],
        sdpMLineIndex=message["candidate"]["sdpMLineIndex"]
    )
    await peer.pc.addIceCandidate(candidate)

async def handle_mute(peer: WebRTCPeer, message):
    track_kind = message.get("track_kind", "audio")
    room = room_manager.get_room(peer.room_code)
    if room:
        room.remove_track(peer.peer_id, track_kind)
        
    # Notify other peers
    await broadcast_to_room(peer.room_code, {
        "type": "peer-muted",
        "peer_id": peer.peer_id,
        "track_kind": track_kind
    }, exclude_peer=peer.peer_id)

async def handle_unmute(peer: WebRTCPeer, message):
    track_kind = message.get("track_kind", "audio")
    
    track = None
    if track_kind == "video":
        track = peer.video_track
    elif track_kind == "audio":
        track = peer.audio_track
        
    if track:
        room = room_manager.get_room(peer.room_code)
        if room:
            room.add_track(peer.peer_id, track)
            
        # Notify other peers
        await broadcast_to_room(peer.room_code, {
            "type": "peer-unmuted",
            "peer_id": peer.peer_id,
            "track_kind": track_kind
        }, exclude_peer=peer.peer_id)

async def notify(room_code: str, peer_id: str):
    await broadcast_to_room(room_code, {
        "type": "peer-joined",
        "peer_id": peer_id
    }, exclude_peer=peer_id)


async def broadcast_to_room(room_code: str, message: dict, exclude_peer: str = None):
    """Send message to all peers in a room"""
    room = room_manager.get_room(room_code)
    if not room:
        return
        
    for peer_id in room.peers.keys():
        if exclude_peer and peer_id == exclude_peer:
            continue
            
        peer = active_peers.get(peer_id)
        if peer:
            try:
                await peer.websocket.send_text(json.dumps(message))
            except Exception as e:
                print(f"Error broadcasting to {peer_id}: {e}")

async def cleanup_peer(room_code: str, peer_id: str):
    """Clean up when peer disconnects"""
    room_manager.leave_room(room_code, peer_id)
    
    if peer_id in active_peers:
        peer = active_peers[peer_id]
        await peer.pc.close()
        del active_peers[peer_id]
        
    # Notify other peers
    await broadcast_to_room(room_code, {
        "type": "peer-left",
        "peer_id": peer_id
    }, exclude_peer=peer_id)