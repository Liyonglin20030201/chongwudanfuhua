import random
import json
from typing import Dict, List, Optional, Tuple, Set
from dataclasses import dataclass

from config import MUTATION_CHANCE
from database import DatabaseManager
from signals import GameSignals
from pet import Pet, LearnedSkill


@dataclass
class InheritanceResult:
    gene_sequence: Dict
    parent_genes: Dict
    skills: List[int]
    stats_modifiers: Dict[str, int]


class BreedingSystem:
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
    
    def can_breed(self, father: Pet, mother: Pet) -> Tuple[bool, str]:
        if not father or not mother:
            return False, "需要两只宠物"
        
        if father.unique_id == mother.unique_id:
            return False, "不能和自己繁殖"
        
        if father.gender == 'genderless' or mother.gender == 'genderless':
            return False, "无性别宠物无法繁殖"
        
        if father.gender == mother.gender:
            return False, "需要一公一母"
        
        if father.base_name != mother.base_name:
            return False, "需要相同品种的宠物"
        
        return True, "可以繁殖"
    
    def breed(self, father: Pet, mother: Pet, nickname: str = None) -> Optional[Pet]:
        can_breed, reason = self.can_breed(father, mother)
        if not can_breed:
            return None
        
        self._signals.breeding_started.emit(father.unique_id, mother.unique_id)
        
        inheritance = self._combine_genes(father, mother)
        
        base_pet = self._db.get_base_pet(father.base_name)
        if not base_pet:
            return None
        
        gene_data = inheritance.gene_sequence
        
        base_stats_mod = inheritance.stats_modifiers
        
        offspring = Pet()
        offspring.nickname = nickname or father.base_name
        offspring.base_name = father.base_name
        offspring.current_stage = 'base'
        offspring.pet_type = base_pet['base_pet_type']
        offspring.gender = random.choice(['male', 'female'])
        offspring.level = 1
        offspring.exp = 0
        offspring.exp_to_next = 100
        offspring.affection = 50
        offspring.gene_sequence = gene_data
        
        offspring.parent_genes = {
            'father': {
                'unique_id': father.unique_id,
                'nickname': father.nickname,
                'base_name': father.base_name,
                'level': father.level
            },
            'mother': {
                'unique_id': mother.unique_id,
                'nickname': mother.nickname,
                'base_name': mother.base_name,
                'level': mother.level
            }
        }
        
        from pet import PetStats
        offspring.stats = PetStats(
            hp=45 + base_stats_mod.get('hp', 0),
            max_hp=45 + base_stats_mod.get('hp', 0),
            attack=50 + base_stats_mod.get('attack', 0),
            defense=50 + base_stats_mod.get('defense', 0),
            sp_attack=50 + base_stats_mod.get('sp_attack', 0),
            sp_defense=50 + base_stats_mod.get('sp_defense', 0),
            speed=45 + base_stats_mod.get('speed', 0)
        )
        
        offspring.learned_skills = self._inherit_skills(father, mother)
        offspring.held_item_id = None
        offspring.status_ailment = None
        offspring.is_hatching = False
        
        pet_data = {
            'nickname': offspring.nickname,
            'base_name': offspring.base_name,
            'current_stage': offspring.current_stage,
            'gender': offspring.gender,
            'level': offspring.level,
            'exp': offspring.exp,
            'exp_to_next': offspring.exp_to_next,
            'hp': offspring.stats.hp,
            'max_hp': offspring.stats.max_hp,
            'attack': offspring.stats.attack,
            'defense': offspring.stats.defense,
            'sp_attack': offspring.stats.sp_attack,
            'sp_defense': offspring.stats.sp_defense,
            'speed': offspring.stats.speed,
            'affection': offspring.affection,
            'learned_skills': [s.to_dict() for s in offspring.learned_skills],
            'gene_sequence': offspring.gene_sequence,
            'parent_genes': offspring.parent_genes,
            'held_item': None
        }
        
        offspring.unique_id = self._db.create_player_pet(pet_data)
        
        self._db.record_breeding(offspring.unique_id, father.unique_id, mother.unique_id)
        
        self._signals.breeding_complete.emit(father.unique_id, mother.unique_id, offspring.unique_id)
        self._signals.offspring_born.emit(offspring.unique_id, offspring.nickname)
        self._signals.pet_added.emit(offspring.unique_id)
        
        return offspring
    
    def _combine_genes(self, father: Pet, mother: Pet) -> InheritanceResult:
        father_dominant = father.gene_sequence.get('dominant', {})
        father_recessive = father.gene_sequence.get('recessive', {})
        mother_dominant = mother.gene_sequence.get('dominant', {})
        mother_recessive = mother.gene_sequence.get('recessive', {})
        
        child_dominant = {}
        child_recessive = {}
        
        all_keys = set(father_dominant.keys()) | set(father_recessive.keys()) | \
                    set(mother_dominant.keys()) | set(mother_recessive.keys())
        
        for key in all_keys:
            father_alleles = []
            if key in father_dominant:
                father_alleles.append(father_dominant[key])
            if key in father_recessive:
                father_alleles.append(father_recessive[key])
            
            mother_alleles = []
            if key in mother_dominant:
                mother_alleles.append(mother_dominant[key])
            if key in mother_recessive:
                mother_alleles.append(mother_recessive[key])
            
            if not father_alleles:
                father_alleles = [None]
            if not mother_alleles:
                mother_alleles = [None]
            
            father_passed = random.choice(father_alleles)
            mother_passed = random.choice(mother_alleles)
            
            if father_passed and mother_passed:
                if random.random() < 0.5:
                    child_dominant[key] = father_passed
                    child_recessive[key] = mother_passed
                else:
                    child_dominant[key] = mother_passed
                    child_recessive[key] = father_passed
            elif father_passed:
                child_dominant[key] = father_passed
            elif mother_passed:
                child_dominant[key] = mother_passed
        
        if random.random() < MUTATION_CHANCE:
            child_dominant, child_recessive = self._apply_mutation(child_dominant, child_recessive)
        
        stats_mod = self._calculate_stats_mod(father, mother, child_dominant, child_recessive)
        
        return InheritanceResult(
            gene_sequence={
                'dominant': child_dominant,
                'recessive': child_recessive
            },
            parent_genes={
                'father': father.gene_sequence,
                'mother': mother.gene_sequence
            },
            skills=[],
            stats_modifiers=stats_mod
        )
    
    def _apply_mutation(self, dominant: Dict, recessive: Dict) -> Tuple[Dict, Dict]:
        all_keys = set(dominant.keys()) | set(recessive.keys())
        if not all_keys:
            return dominant, recessive
        
        mutate_key = random.choice(list(all_keys))
        
        mutation_options = [
            'golden', 'shiny', 'crystal', 'rainbow',
            'mega', 'primal', 'alpha', 'omega'
        ]
        
        new_value = random.choice(mutation_options)
        
        if random.random() < 0.5 and mutate_key in dominant:
            recessive[mutate_key] = dominant[mutate_key]
            dominant[mutate_key] = new_value
        else:
            recessive[mutate_key] = new_value
        
        return dominant, recessive
    
    def _calculate_stats_mod(self, father: Pet, mother: Pet, 
                             child_dominant: Dict, child_recessive: Dict) -> Dict[str, int]:
        mod = {
            'hp': 0,
            'attack': 0,
            'defense': 0,
            'sp_attack': 0,
            'sp_defense': 0,
            'speed': 0
        }
        
        mod['hp'] = (father.stats.max_hp // 20 + mother.stats.max_hp // 20) // 2
        mod['attack'] = (father.stats.attack // 20 + mother.stats.attack // 20) // 2
        mod['defense'] = (father.stats.defense // 20 + mother.stats.defense // 20) // 2
        mod['sp_attack'] = (father.stats.sp_attack // 20 + mother.stats.sp_attack // 20) // 2
        mod['sp_defense'] = (father.stats.sp_defense // 20 + mother.stats.sp_defense // 20) // 2
        mod['speed'] = (father.stats.speed // 20 + mother.stats.speed // 20) // 2
        
        special_patterns = ['golden', 'shiny', 'crystal', 'rainbow', 'mega', 'primal', 'alpha', 'omega']
        has_special = any(
            v in special_patterns 
            for v in list(child_dominant.values()) + list(child_recessive.values())
        )
        if has_special:
            for key in mod:
                mod[key] += 5
        
        return mod
    
    def _inherit_skills(self, father: Pet, mother: Pet) -> List[LearnedSkill]:
        inherited_skill_ids: Set[int] = set()
        
        for skill in father.learned_skills:
            if random.random() < 0.6:
                inherited_skill_ids.add(skill.skill_id)
        
        for skill in mother.learned_skills:
            if random.random() < 0.6:
                inherited_skill_ids.add(skill.skill_id)
        
        all_available = self._db.get_pet_skills(father.base_name)
        available_for_extra = [
            s for s in all_available 
            if s['id'] not in inherited_skill_ids
        ]
        random.shuffle(available_for_extra)
        
        extra_count = min(2, len(available_for_extra))
        for i in range(extra_count):
            inherited_skill_ids.add(available_for_extra[i]['id'])
        
        result_skills = []
        for skill_id in list(inherited_skill_ids)[:4]:
            skill_data = self._db.get_skill(skill_id)
            if skill_data:
                result_skills.append(LearnedSkill(
                    skill_id=skill_id,
                    current_pp=skill_data['max_uses'],
                    max_pp=skill_data['max_uses']
                ))
        
        if not result_skills and all_available:
            for skill in all_available[:4]:
                skill_data = self._db.get_skill(skill['id'])
                if skill_data:
                    result_skills.append(LearnedSkill(
                        skill_id=skill['id'],
                        current_pp=skill_data['max_uses'],
                        max_pp=skill_data['max_uses']
                    ))
        
        return result_skills
