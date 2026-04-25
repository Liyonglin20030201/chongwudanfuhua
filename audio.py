import os
import pygame
from typing import Optional, Dict
from enum import Enum

from config import (
    DEFAULT_VOLUME, MIN_VOLUME, MAX_VOLUME,
    BGM_SCENES, SFX_EVENTS
)
from database import DatabaseManager
from signals import GameSignals


class AudioScene(Enum):
    MAIN = 'main'
    INCUBATION = 'incubation'
    BATTLE = 'battle'
    AFFECTION = 'affection'
    VICTORY = 'victory'
    DEFEAT = 'defeat'


class AudioManager:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        
        self._db = DatabaseManager()
        self._signals = GameSignals()
        
        self._pygame_initialized = False
        self._mixer_initialized = False
        
        try:
            if not pygame.get_init():
                pygame.init()
                self._pygame_initialized = True
            
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            self._mixer_initialized = True
        except Exception as e:
            print(f"音频初始化警告: {e}")
            self._mixer_initialized = False
        
        self._bgm_volume = self._load_volume_setting('bgm_volume', DEFAULT_VOLUME)
        self._sfx_volume = self._load_volume_setting('sfx_volume', DEFAULT_VOLUME)
        self._master_volume = self._load_volume_setting('master_volume', DEFAULT_VOLUME)
        
        self._current_bgm: Optional[str] = None
        self._current_scene: Optional[AudioScene] = None
        self._sfx_cache: Dict[str, pygame.mixer.Sound] = {}
        
        self._muted = False
    
    def _load_volume_setting(self, key: str, default: int) -> float:
        value = self._db.get_setting(key, str(default))
        try:
            return max(MIN_VOLUME, min(MAX_VOLUME, int(value)))
        except (ValueError, TypeError):
            return default
    
    def _save_volume_setting(self, key: str, value: int):
        self._db.set_setting(key, str(value))
    
    def _get_scaled_volume(self, volume: int) -> float:
        if self._muted:
            return 0.0
        master_scale = self._master_volume / MAX_VOLUME
        return (volume / MAX_VOLUME) * master_scale
    
    def is_available(self) -> bool:
        return self._mixer_initialized
    
    @property
    def bgm_volume(self) -> int:
        return self._bgm_volume
    
    @bgm_volume.setter
    def bgm_volume(self, value: int):
        self._bgm_volume = max(MIN_VOLUME, min(MAX_VOLUME, value))
        self._save_volume_setting('bgm_volume', self._bgm_volume)
        self._update_bgm_volume()
        self._signals.volume_changed.emit('bgm', self._bgm_volume)
    
    @property
    def sfx_volume(self) -> int:
        return self._sfx_volume
    
    @sfx_volume.setter
    def sfx_volume(self, value: int):
        self._sfx_volume = max(MIN_VOLUME, min(MAX_VOLUME, value))
        self._save_volume_setting('sfx_volume', self._sfx_volume)
        self._signals.volume_changed.emit('sfx', self._sfx_volume)
    
    @property
    def master_volume(self) -> int:
        return self._master_volume
    
    @master_volume.setter
    def master_volume(self, value: int):
        self._master_volume = max(MIN_VOLUME, min(MAX_VOLUME, value))
        self._save_volume_setting('master_volume', self._master_volume)
        self._update_bgm_volume()
        self._signals.volume_changed.emit('master', self._master_volume)
    
    @property
    def muted(self) -> bool:
        return self._muted
    
    @muted.setter
    def muted(self, value: bool):
        self._muted = value
        self._update_bgm_volume()
    
    def _update_bgm_volume(self):
        if not self.is_available():
            return
        try:
            volume = self._get_scaled_volume(self._bgm_volume)
            pygame.mixer.music.set_volume(volume)
        except Exception:
            pass
    
    def play_bgm(self, scene: AudioScene, loop: int = -1):
        if not self.is_available():
            return
        
        scene_key = scene.value
        bgm_path = BGM_SCENES.get(scene_key)
        
        if not bgm_path or not os.path.exists(bgm_path):
            return
        
        if self._current_bgm == bgm_path:
            return
        
        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
            
            pygame.mixer.music.load(bgm_path)
            
            volume = self._get_scaled_volume(self._bgm_volume)
            pygame.mixer.music.set_volume(volume)
            
            pygame.mixer.music.play(loop)
            
            self._current_bgm = bgm_path
            self._current_scene = scene
            self._signals.bgm_changed.emit(scene_key, bgm_path)
            
        except Exception as e:
            print(f"播放BGM失败: {e}")
    
    def stop_bgm(self, fadeout_ms: int = 0):
        if not self.is_available():
            return
        try:
            if fadeout_ms > 0:
                pygame.mixer.music.fadeout(fadeout_ms)
            else:
                pygame.mixer.music.stop()
            self._current_bgm = None
            self._current_scene = None
        except Exception:
            pass
    
    def pause_bgm(self):
        if not self.is_available():
            return
        try:
            pygame.mixer.music.pause()
        except Exception:
            pass
    
    def resume_bgm(self):
        if not self.is_available():
            return
        try:
            pygame.mixer.music.unpause()
        except Exception:
            pass
    
    def _load_sfx(self, event_name: str) -> Optional[pygame.mixer.Sound]:
        if event_name in self._sfx_cache:
            return self._sfx_cache[event_name]
        
        sfx_path = SFX_EVENTS.get(event_name)
        if not sfx_path or not os.path.exists(sfx_path):
            return None
        
        try:
            sound = pygame.mixer.Sound(sfx_path)
            self._sfx_cache[event_name] = sound
            return sound
        except Exception:
            return None
    
    def play_sfx(self, event_name: str, loops: int = 0) -> bool:
        if not self.is_available():
            return False
        
        sound = self._load_sfx(event_name)
        if not sound:
            return False
        
        try:
            volume = self._get_scaled_volume(self._sfx_volume)
            sound.set_volume(volume)
            sound.play(loops)
            self._signals.sfx_played.emit(event_name)
            return True
        except Exception:
            return False
    
    def play_click(self):
        self.play_sfx('click')
    
    def play_level_up(self):
        self.play_sfx('level_up')
    
    def play_evolution(self):
        self.play_sfx('evolution')
    
    def play_attack(self):
        self.play_sfx('attack')
    
    def play_heal(self):
        self.play_sfx('heal')
    
    def play_damage(self):
        self.play_sfx('damage')
    
    def play_skill_learn(self):
        self.play_sfx('skill_learn')
    
    def play_hatch(self):
        self.play_sfx('hatch')
    
    def play_incubation_crack(self):
        self.play_sfx('incubation_crack')
    
    def play_item_use(self):
        self.play_sfx('item_use')
    
    def play_affection_up(self):
        self.play_sfx('affection_up')
    
    def play_breeding(self):
        self.play_sfx('breeding')
    
    def play_victory(self):
        if self._current_scene != AudioScene.VICTORY:
            self.play_bgm(AudioScene.VICTORY, loop=0)
    
    def play_defeat(self):
        if self._current_scene != AudioScene.DEFEAT:
            self.play_bgm(AudioScene.DEFEAT, loop=0)
    
    def switch_to_main(self):
        self.play_bgm(AudioScene.MAIN)
    
    def switch_to_incubation(self):
        self.play_bgm(AudioScene.INCUBATION)
    
    def switch_to_battle(self):
        self.play_bgm(AudioScene.BATTLE)
    
    def switch_to_affection(self):
        self.play_bgm(AudioScene.AFFECTION)
    
    def stop_all(self):
        self.stop_bgm()
        if self.is_available():
            try:
                pygame.mixer.stop()
            except Exception:
                pass
    
    def cleanup(self):
        self.stop_all()
        self._sfx_cache.clear()
