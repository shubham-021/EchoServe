from fastapi import FastAPI , WebSocket
from aiortc import RTCPeerConnection, MediaStreamTrack
import json
from RoomManager import room_manager
from Socket import active_peers

class WebRTCPeer:
    def __init__(self, websocket:WebSocket , peer_id:str):
        self.websocket = websocket
        self.peer_id = peer_id
        self.pc = RTCPeerConnection()
        self.room_code = None
        self.video_track = None
        self.audio_track = None
    
    async def setup_track(self):
        @self.pc.on("track")
        async def on_track(track:MediaStreamTrack):
            print(f"Received {track.kind} track from {self.peer_id}")

            if track.kind == "video":
                self.video_track = track
            elif track.kind == "audio":
                self.audio_track = track

            room = room_manager.get_room(self.room_code)
            if room:
                room.add_track(self.peer_id, track)
                await self.relay_track(track)

            @track.on("ended")
            async def on_ended():
                print(f"{track.kind} track ended from {self.peer_id}")
                if room:
                    room.remove_track(self.peer_id , track.kind)
                
                if track.kind == "video":
                    self.video_track = None
                if track.kind == "audio":
                    self.audio_track = None
    
    async def relay_track(self, track:MediaStreamTrack):
        if not self.room_code:
            return
        
        room = room_manager.get_room(self.room_code)
        if not room:
            return
        
        other_peers = room.get_other_peers(self.peer_id)

        for peer_id , peer_connection in other_peers.items():
            try:
                peer_connection.addTrack(track)
                peer_websocket = active_peers.get(peer_id)
                if peer_websocket:
                    await peer_websocket.websocket.send_text(json.dumps({"type": "track-added" , "peer_id": peer_id , "track_kind": track.kind}))
            except Exception as e:
                print(f"Error occured while relaying track to other peers {peer_id} : {e}")



            