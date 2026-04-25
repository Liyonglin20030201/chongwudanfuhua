import json
from typing import Dict, Optional, List, Any
from dataclasses import dataclass, field

from config import ITEM_TYPES
from database import DatabaseManager
from signals import GameSignals


@dataclass
class ItemEffect:
    heal_amount: int = 0
    heal_type: str = 'hp'
    pp_restore: int = 0
    single_skill: bool = False
    revive: bool = False
    hp_percent: float = 0.0
    affection_gain: int = 0
    evolve_pets: List[str] = field(default_factory=list)
    new_form: str = ''
    effect: str = ''
    chance: float = 0.0
    boost: float = 0.0
    cost: float = 0.0
    skill_id: int = 0


class Item:
    _registry: Dict[str, type] = {}
    
    def __init_subclass__(cls, item_type: str = None, **kwargs):
        super().__init_subclass__(**kwargs)
        if item_type:
            cls._registry[item_type] = cls
    
    def __init__(self, item_data: Dict):
        self.item_id: str = item_data.get('item_id', '')
        self.name: str = item_data.get('name', '')
        self.item_type: str = item_data.get('item_type', '')
        self.description: str = item_data.get('description', '')
        self.value: int = item_data.get('value', 0)
        self.icon_path: Optional[str] = item_data.get('icon_path')
        
        effect_data = item_data.get('effect_data', {})
        if isinstance(effect_data, str):
            effect_data = json.loads(effect_data)
        self.effect = ItemEffect(
            heal_amount=effect_data.get('heal_amount', 0),
            heal_type=effect_data.get('heal_type', 'hp'),
            pp_restore=effect_data.get('pp_restore', 0),
            single_skill=effect_data.get('single_skill', False),
            revive=effect_data.get('revive', False),
            hp_percent=effect_data.get('hp_percent', 0.0),
            affection_gain=effect_data.get('affection_gain', 0),
            evolve_pets=effect_data.get('evolve_pets', []),
            new_form=effect_data.get('new_form', ''),
            effect=effect_data.get('effect', ''),
            chance=effect_data.get('chance', 0.0),
            boost=effect_data.get('boost', 0.0),
            cost=effect_data.get('cost', 0.0),
            skill_id=effect_data.get('skill_id', 0)
        )
        
        self._db = DatabaseManager()
        self._signals = GameSignals()
    
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        return True
    
    def use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if not self.can_use(pet, **kwargs):
            return False
        success = self._do_use(pet, **kwargs)
        if success:
            self._signals.item_used.emit(self.item_id, pet.unique_id if pet else None)
        return success
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        return True
    
    def get_display_name(self) -> str:
        return self.name
    
    def get_type_name(self) -> str:
        return ITEM_TYPES.get(self.item_type, self.item_type)
    
    @classmethod
    def create_from_data(cls, item_data: Dict) -> 'Item':
        item_type = item_data.get('item_type', '')
        item_class = cls._registry.get(item_type, Item)
        return item_class(item_data)
    
    @classmethod
    def load(cls, item_id: str) -> Optional['Item']:
        db = DatabaseManager()
        item_data = db.get_item(item_id)
        if item_data:
            return cls.create_from_data(item_data)
        return None


class EvolutionItem(Item, item_type='evolution'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        if in_battle:
            return False
        if pet is None:
            return False
        if pet.get_display_name() not in self.effect.evolve_pets:
            return False
        return True
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        base_pet = self._db.get_base_pet(pet.base_name)
        if not base_pet:
            return False
        
        target_name = self.effect.new_form
        if not target_name:
            return False
        
        if base_pet.get('branch1_name') == target_name:
            pet.current_stage = 'branch1'
            if base_pet.get('branch1_type'):
                pet.pet_type = base_pet['branch1_type']
        elif base_pet.get('branch2_name') == target_name:
            pet.current_stage = 'branch2'
            if base_pet.get('branch2_type'):
                pet.pet_type = base_pet['branch2_type']
        else:
            return False
        
        pet.save()
        self._signals.pet_evolved.emit(pet.unique_id, pet.current_stage)
        return True


class BattleItem(Item, item_type='battle'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        if self.effect.revive:
            return in_battle and pet is not None
        if self.effect.heal_amount > 0 or self.effect.pp_restore > 0:
            return pet is not None
        return True
    
    def _do_use(self, pet: 'Pet' = None, skill_index: int = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        if self.effect.revive:
            if pet.stats.hp > 0:
                return False
            if self.effect.hp_percent > 0:
                heal_amount = int(pet.stats.max_hp * self.effect.hp_percent)
                pet.stats.hp = heal_amount
                pet.status_ailment = None
                pet.save()
                return True
            return False
        
        if self.effect.heal_amount > 0:
            if self.effect.heal_type == 'hp_full':
                pet.stats.hp = pet.stats.max_hp
            else:
                pet.stats.hp = min(pet.stats.max_hp, pet.stats.hp + self.effect.heal_amount)
            pet.save()
            return True
        
        if self.effect.pp_restore > 0:
            if self.effect.single_skill:
                if skill_index is None or skill_index < 0 or skill_index >= len(pet.learned_skills):
                    return False
                skill = pet.learned_skills[skill_index]
                skill.current_pp = min(skill.max_pp, skill.current_pp + self.effect.pp_restore)
            else:
                for skill in pet.learned_skills:
                    skill.current_pp = skill.max_pp
            pet.save()
            return True
        
        return False


class HeldItem(Item, item_type='held'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        return pet is not None and not in_battle
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        self._db.set_pet_held_item(pet.unique_id, self.item_id)
        self._signals.held_item_changed.emit(pet.unique_id, self.item_id)
        return True


class FoodItem(Item, item_type='food'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        return pet is not None and not in_battle
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        if self.effect.affection_gain > 0:
            pet.add_affection(self.effect.affection_gain)
            self._signals.affection_changed.emit(pet.unique_id, pet.affection)
        
        return True


class SkillMachineItem(Item, item_type='skill_machine'):
    def can_use(self, pet: 'Pet' = None, in_battle: bool = False) -> bool:
        if in_battle:
            return False
        if pet is None:
            return False
        if len(pet.learned_skills) >= 4:
            return True
        for skill in pet.learned_skills:
            if skill.skill_id == self.effect.skill_id:
                return False
        return True
    
    def _do_use(self, pet: 'Pet' = None, **kwargs) -> bool:
        if pet is None:
            return False
        
        skill_data = self._db.get_skill(self.effect.skill_id)
        if not skill_data:
            return False
        
        already_learned = any(
            s.skill_id == self.effect.skill_id for s in pet.learned_skills
        )
        if already_learned:
            return False
        
        from pet import LearnedSkill
        new_skill = LearnedSkill(
            skill_id=self.effect.skill_id,
            current_pp=skill_data['max_uses'],
            max_pp=skill_data['max_uses']
        )
        pet.learned_skills.append(new_skill)
        pet.save()
        
        self._signals.skill_learned.emit(pet.unique_id, skill_data['name'])
        return True


class InventoryManager:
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
    
    def get_inventory(self) -> List[Dict]:
        return self._db.get_inventory()
    
    def get_quantity(self, item_id: str) -> int:
        return self._db.get_item_quantity(item_id)
    
    def add_item(self, item_id: str, quantity: int = 1) -> bool:
        success = self._db.add_item_to_inventory(item_id, quantity)
        if success:
            self._signals.item_added.emit(item_id, quantity)
        return success
    
    def remove_item(self, item_id: str, quantity: int = 1) -> bool:
        success = self._db.remove_item_from_inventory(item_id, quantity)
        if success:
            self._signals.item_removed.emit(item_id, quantity)
        return success
    
    def use_item(self, item_id: str, pet: 'Pet' = None, **kwargs) -> bool:
        quantity = self.get_quantity(item_id)
        if quantity <= 0:
            return False
        
        item = Item.load(item_id)
        if not item:
            return False
        
        in_battle = kwargs.get('in_battle', False)
        if not item.can_use(pet, in_battle):
            return False
        
        success = item.use(pet, **kwargs)
        if success:
            if item.item_type != 'held':
                self.remove_item(item_id, 1)
        return success
    
    def get_items_by_type(self, item_type: str) -> List[Dict]:
        inventory = self.get_inventory()
        return [item for item in inventory if item.get('item_type') == item_type]
    
    def get_held_item(self, pet_unique_id: str) -> Optional[Item]:
        item_data = self._db.get_pet_held_item(pet_unique_id)
        if item_data:
            return Item.create_from_data(item_data)
        return None
    
    def equip_held_item(self, pet_unique_id: str, item_id: str) -> bool:
        if self.get_quantity(item_id) <= 0:
            return False
        self._db.set_pet_held_item(pet_unique_id, item_id)
        self.remove_item(item_id, 1)
        self._signals.held_item_changed.emit(pet_unique_id, item_id)
        return True
    
    def unequip_held_item(self, pet_unique_id: str) -> bool:
        current_item = self._db.get_pet_held_item(pet_unique_id)
        if current_item:
            self._db.set_pet_held_item(pet_unique_id, None)
            self.add_item(current_item['item_id'], 1)
            self._signals.held_item_changed.emit(pet_unique_id, None)
            return True
        return False
