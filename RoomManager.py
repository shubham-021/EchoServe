from typing import Dict, List, Optional
from aiortc import RTCPeerConnection, MediaStreamTrack
import uuid 
import time

class Room:
    def __init__(self , room_code : str):
        self.room_code = room_code
        self.peers: Dict[str , RTCPeerConnection] = {}
        self.peer_tracks: Dict[str , Dict[str , Optional[MediaStreamTrack]]] = {}

    def add_peer(self , peer_id:str , peer_connection: RTCPeerConnection):
        self.peers[peer_id] = peer_connection
        self.peer_tracks[peer_id] = {"video":None , "audio":None}

    def add_track(self , peer_id:str , track: MediaStreamTrack):
        if peer_id in self.peer_tracks:
            self.peer_tracks[peer_id] = {"video":None , "audio":None}
        
        self.peer_tracks[peer_id][track.kind] = track

    def remove_track(self , peer_id:str , track: MediaStreamTrack):
        if peer_id in self.peer_tracks:
            self.peer_tracks[peer_id][track.kind] = None
        
    def remove_peer(self , peer_id:str):
        if peer_id in self.peers:
            del self.peers[peer_id]
        if peer_id in self.peer_tracks:
            del self.peer_tracks[peer_id]

    def get_track_from_peer(self , peer_id:str , track_kind:str) -> Optional[MediaStreamTrack]:
        if peer_id not in self.peer_tracks:
            return None
        return self.peer_tracks[peer_id].get(track_kind) #why .get and not [track_kind]
    
    def get_all_tracks_except(self , sender_id:str , track_kind:str=None) -> Dict[str , MediaStreamTrack]:
        result = {}
        for peer_id , tracks in self.peer_tracks.items():
            if peer_id != sender_id:
                if track_kind:
                    track = tracks.get(track_kind)
                    if track:
                        result[peer_id] = track
                else:
                    active_tracks = {k:v for k,v in tracks.items() if v is not None}
                    if active_tracks:
                        result[peer_id] = active_tracks
        return result
    
    def has_video_track(self, peer_id:str) -> bool:
        return self.peer_tracks.get(peer_id , {}).get("video") is not None # why .get(peer_id , {})
    
    def has_audio_track(self, peer_id:str) -> bool:
        return self.peer_tracks.get(peer_id , {}).get("audio") is not None
    
    def get_other_peers(self, sender_id:str) -> Dict[str , RTCPeerConnection]:
        return {
            peer_id : peer_connection
            for peer_id , peer_connection in self.peers.items()
            if peer_id != sender_id
        }
    
    def get_active_video_count(self) -> int:
        return sum(1 for tracks in self.peer_tracks.values() if tracks.get("video"))
    
    def get_active_audio_count(self) -> int:
        return sum(1 for tracks in self.peer_tracks.values() if tracks.get("audio"))
    
    def get_peer_count(self) -> int:
        return len(self.peers)

class RoomManager:
    def __init__(self):
        self.rooms: Dict[str , Room] = {}
    
    def create_room(self , room_code:str = None) -> str:
        if not room_code:
            room_code = self.generate_room_code()
        
        if room_code not in self.rooms:
            self.rooms[room_code] = Room(room_code)
        
        return room_code
    
    def join_room(self , room_code:str , peer_id:str , peer_connection:RTCPeerConnection):
        if room_code not in self.rooms:
            self.create_room(room_code)

        room = self.rooms[room_code]
        room.add_peer(peer_id , peer_connection)
        return room
    
    def leave_room(self , room_code:str , peer_id:str):
        if room_code in self.rooms:
            room = self.rooms[room_code]
            room.remove_peer(peer_id)

            if(room.get_peer_count() == 0):
                del self.rooms[room_code]

    def get_room(self , room_code:str) -> Room:
        return self.rooms[room_code]
    
    def generate_room_code(self) -> str:
        return str(uuid.uuid4())[:8].upper()
    
    def get_room_count(self) -> int:
        return len(self.rooms)
    
room_manager = RoomManager()