class Signal:
    def __init__(self):
        self._listeners = []
    
    def connect(self, listener):
        if listener not in self._listeners:
            self._listeners.append(listener)
    
    def disconnect(self, listener):
        if listener in self._listeners:
            self._listeners.remove(listener)
    
    def emit(self, *args, **kwargs):
        for listener in self._listeners:
            listener(*args, **kwargs)


class GameSignals:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        self.incubation_complete = Signal()
        self.incubation_stage_complete = Signal()
        self.affection_changed = Signal()
        self.level_up = Signal()
        self.battle_complete = Signal()
        self.pet_evolved = Signal()
        self.skill_learned = Signal()
        self.pet_caught = Signal()
        self.pet_added = Signal()
        
        self.breeding_started = Signal()
        self.breeding_complete = Signal()
        self.offspring_born = Signal()
        
        self.item_used = Signal()
        self.item_added = Signal()
        self.item_removed = Signal()
        self.held_item_changed = Signal()
        
        self.skill_forgotten = Signal()
        self.skill_relearned = Signal()
        self.skill_replaced = Signal()
        
        self.bgm_changed = Signal()
        self.volume_changed = Signal()
        self.sfx_played = Signal()
