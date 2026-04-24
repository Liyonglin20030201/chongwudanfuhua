import sqlite3
import json
from typing import List, Dict, Optional, Tuple
import os

from config import DATABASE_PATH


class DatabaseManager:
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
        self.db_path = DATABASE_PATH
        self._initialize_database()
    
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _initialize_database(self):
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS evolution_tree (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            base_pet_name TEXT NOT NULL UNIQUE,
            base_pet_type TEXT NOT NULL,
            base_pet_description TEXT,
            branch1_name TEXT,
            branch1_type TEXT,
            branch1_level INTEGER DEFAULT 20,
            branch1_affection INTEGER DEFAULT 0,
            branch1_item TEXT,
            branch2_name TEXT,
            branch2_type TEXT,
            branch2_level INTEGER DEFAULT 40,
            branch2_affection INTEGER DEFAULT 100,
            branch2_item TEXT,
            gene_data TEXT DEFAULT '{}',
            wild_factor_pool TEXT DEFAULT '{}'
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            type TEXT NOT NULL,
            power INTEGER DEFAULT 0,
            accuracy INTEGER DEFAULT 100,
            energy_cost INTEGER DEFAULT 1,
            max_uses INTEGER DEFAULT 10,
            effect TEXT,
            effect_chance INTEGER DEFAULT 0,
            description TEXT
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS pet_skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pet_base_name TEXT NOT NULL,
            skill_id INTEGER NOT NULL,
            learn_level INTEGER DEFAULT 1,
            learn_affection INTEGER DEFAULT 0,
            FOREIGN KEY (skill_id) REFERENCES skills(id),
            UNIQUE(pet_base_name, skill_id)
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS player_pets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            unique_id TEXT NOT NULL UNIQUE,
            nickname TEXT NOT NULL,
            base_name TEXT NOT NULL,
            current_stage TEXT NOT NULL DEFAULT 'base',
            level INTEGER DEFAULT 1,
            exp INTEGER DEFAULT 0,
            exp_to_next INTEGER DEFAULT 100,
            hp INTEGER DEFAULT 100,
            max_hp INTEGER DEFAULT 100,
            attack INTEGER DEFAULT 50,
            defense INTEGER DEFAULT 50,
            sp_attack INTEGER DEFAULT 50,
            sp_defense INTEGER DEFAULT 50,
            speed INTEGER DEFAULT 50,
            affection INTEGER DEFAULT 50,
            learned_skills TEXT DEFAULT '[]',
            gene_sequence TEXT DEFAULT '{}',
            parent_genes TEXT DEFAULT '{}',
            status_ailment TEXT DEFAULT NULL,
            caught_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS wild_factor_pool (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            factor_name TEXT NOT NULL,
            hp_mod INTEGER DEFAULT 0,
            attack_mod INTEGER DEFAULT 0,
            defense_mod INTEGER DEFAULT 0,
            sp_attack_mod INTEGER DEFAULT 0,
            sp_defense_mod INTEGER DEFAULT 0,
            speed_mod INTEGER DEFAULT 0
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS game_state (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT NOT NULL UNIQUE,
            value TEXT
        )
        ''')
        
        self._create_triggers(conn)
        
        self._initialize_seed_data(cursor)
        
        conn.commit()
        conn.close()
    
    def _create_triggers(self, conn):
        cursor = conn.cursor()
        
        cursor.execute('''
        CREATE TRIGGER IF NOT EXISTS skill_inheritance
        AFTER INSERT ON player_pets
        FOR EACH ROW
        BEGIN
            UPDATE player_pets
            SET learned_skills = (
                SELECT json_group_array(json_object('id', skill_id, 'pp', max_uses))
                FROM (
                    SELECT DISTINCT ps.skill_id, s.max_uses, ABS(RANDOM()) % 100 as inherit_chance
                    FROM pet_skills ps
                    JOIN skills s ON ps.skill_id = s.id
                    WHERE ps.pet_base_name = NEW.base_name
                    AND (
                        (ps.learn_level <= NEW.level AND ps.learn_affection <= NEW.affection)
                        OR ABS(RANDOM()) % 100 < 60
                    )
                    UNION
                    SELECT ps2.skill_id, s2.max_uses, 100 as inherit_chance
                    FROM pet_skills ps2
                    JOIN skills s2 ON ps2.skill_id = s2.id
                    WHERE ps2.pet_base_name = NEW.base_name
                    LIMIT 2
                )
            )
            WHERE id = NEW.id;
        END;
        ''')
        
        conn.commit()
    
    def _initialize_seed_data(self, cursor):
        skills_data = [
            ('火花', 'fire', 40, 100, 2, 25, 'burn', 10, '喷出小火花攻击，可能灼伤对手'),
            ('水枪', 'water', 40, 100, 2, 25, None, 0, '喷射高压水流攻击'),
            ('藤鞭', 'grass', 35, 100, 1, 25, None, 0, '用藤蔓抽打对手'),
            ('电击', 'electric', 40, 100, 2, 25, 'paralyze', 10, '释放电流攻击，可能麻痹对手'),
            ('格斗', 'fighting', 45, 100, 2, 20, None, 0, '进行近身格斗攻击'),
            ('撞击', 'normal', 35, 100, 1, 35, None, 0, '普通的物理撞击'),
            ('火焰喷射', 'fire', 90, 100, 4, 15, 'burn', 10, '喷出强烈火焰攻击'),
            ('水炮', 'water', 110, 80, 5, 10, None, 0, '发射强力水柱'),
            ('阳光烈焰', 'grass', 120, 100, 6, 8, None, 0, '蓄力后发射强烈太阳光'),
            ('十万伏特', 'electric', 90, 100, 4, 15, 'paralyze', 10, '释放强力电流'),
            ('劈瓦', 'fighting', 75, 100, 3, 20, None, 0, '用手刀劈砍对手'),
            ('百万吨重拳', 'normal', 80, 85, 4, 15, None, 0, '强力的拳击攻击'),
        ]
        
        cursor.executemany('''
        INSERT OR IGNORE INTO skills (name, type, power, accuracy, energy_cost, max_uses, effect, effect_chance, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', skills_data)
        
        evolution_data = [
            (
                '小火龙', 'fire', '传说中的火属性宠物，尾巴上燃烧着火焰',
                '火恐龙', 'fire', 16, 0, None,
                '喷火龙', 'fire', 36, 50, None,
                '{"dominant": {"color": "red", "pattern": "scales"}, "recessive": {"color": "orange", "pattern": "wings"}}',
                '{"hp": 10, "attack": 15, "defense": 5, "sp_attack": 20, "sp_defense": 5, "speed": 10}'
            ),
            (
                '杰尼龟', 'water', '水属性宠物，背着坚硬的龟壳',
                '卡咪龟', 'water', 16, 0, None,
                '水箭龟', 'water', 36, 50, None,
                '{"dominant": {"color": "blue", "pattern": "shell"}, "recessive": {"color": "cyan", "pattern": "cannon"}}',
                '{"hp": 20, "attack": 5, "defense": 20, "sp_attack": 10, "sp_defense": 15, "speed": 5}'
            ),
            (
                '妙蛙种子', 'grass', '草属性宠物，背上有一颗种子',
                '妙蛙草', 'grass', 16, 0, None,
                '妙蛙花', 'grass', 36, 50, None,
                '{"dominant": {"color": "green", "pattern": "bulb"}, "recessive": {"color": "lime", "pattern": "flower"}}',
                '{"hp": 15, "attack": 10, "defense": 10, "sp_attack": 15, "sp_defense": 15, "speed": 10}'
            ),
            (
                '皮卡丘', 'electric', '电属性宠物，脸颊上有红色的电囊',
                '雷丘', 'electric', 25, 0, '雷霆石',
                None, None, None, None, None,
                '{"dominant": {"color": "yellow", "pattern": "cheeks"}, "recessive": {"color": "gold", "pattern": "tail"}}',
                '{"hp": 10, "attack": 10, "defense": 5, "sp_attack": 20, "sp_defense": 10, "speed": 25}'
            ),
            (
                '小拳石', 'fighting', '格斗属性宠物，身体由岩石构成',
                '隆隆石', 'fighting', 25, 0, None,
                '隆隆岩', 'fighting', 40, 80, None,
                '{"dominant": {"color": "gray", "pattern": "rock"}, "recessive": {"color": "brown", "pattern": "boulder"}}',
                '{"hp": 15, "attack": 20, "defense": 25, "sp_attack": 5, "sp_defense": 10, "speed": 5}'
            ),
            (
                '波波', 'normal', '普通属性宠物，一只可爱的小鸟',
                '比比鸟', 'normal', 18, 0, None,
                '比雕', 'normal', 36, 50, None,
                '{"dominant": {"color": "brown", "pattern": "feathers"}, "recessive": {"color": "tan", "pattern": "wings"}}',
                '{"hp": 10, "attack": 10, "defense": 5, "sp_attack": 10, "sp_defense": 5, "speed": 20}'
            ),
        ]
        
        cursor.executemany('''
        INSERT OR IGNORE INTO evolution_tree (
            base_pet_name, base_pet_type, base_pet_description,
            branch1_name, branch1_type, branch1_level, branch1_affection, branch1_item,
            branch2_name, branch2_type, branch2_level, branch2_affection, branch2_item,
            gene_data, wild_factor_pool
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', evolution_data)
        
        cursor.execute('SELECT id, name FROM skills')
        skill_ids = {row['name']: row['id'] for row in cursor.fetchall()}
        
        pet_skills_data = [
            ('小火龙', skill_ids['火花'], 1, 0),
            ('小火龙', skill_ids['火焰喷射'], 30, 0),
            ('小火龙', skill_ids['撞击'], 1, 0),
            ('小火龙', skill_ids['格斗'], 10, 0),
            
            ('杰尼龟', skill_ids['水枪'], 1, 0),
            ('杰尼龟', skill_ids['水炮'], 35, 0),
            ('杰尼龟', skill_ids['撞击'], 1, 0),
            ('杰尼龟', skill_ids['藤鞭'], 5, 0),
            
            ('妙蛙种子', skill_ids['藤鞭'], 1, 0),
            ('妙蛙种子', skill_ids['阳光烈焰'], 40, 50),
            ('妙蛙种子', skill_ids['撞击'], 1, 0),
            ('妙蛙种子', skill_ids['电击'], 8, 0),
            
            ('皮卡丘', skill_ids['电击'], 1, 0),
            ('皮卡丘', skill_ids['十万伏特'], 25, 0),
            ('皮卡丘', skill_ids['撞击'], 1, 0),
            ('皮卡丘', skill_ids['火花'], 12, 0),
            
            ('小拳石', skill_ids['格斗'], 1, 0),
            ('小拳石', skill_ids['劈瓦'], 20, 0),
            ('小拳石', skill_ids['百万吨重拳'], 30, 0),
            ('小拳石', skill_ids['撞击'], 1, 0),
            
            ('波波', skill_ids['撞击'], 1, 0),
            ('波波', skill_ids['百万吨重拳'], 30, 0),
            ('波波', skill_ids['劈瓦'], 15, 0),
            ('波波', skill_ids['格斗'], 25, 0),
        ]
        
        cursor.executemany('''
        INSERT OR IGNORE INTO pet_skills (pet_base_name, skill_id, learn_level, learn_affection)
        VALUES (?, ?, ?, ?)
        ''', pet_skills_data)
        
        wild_factors = [
            ('强壮', 5, 10, 0, 0, 0, 0),
            ('坚韧', 10, 0, 5, 0, 0, 0),
            ('聪慧', 0, 0, 0, 10, 5, 0),
            ('敏捷', 0, 5, 0, 0, 0, 10),
            ('均衡', 3, 3, 3, 3, 3, 3),
        ]
        
        cursor.executemany('''
        INSERT OR IGNORE INTO wild_factor_pool (factor_name, hp_mod, attack_mod, defense_mod, sp_attack_mod, sp_defense_mod, speed_mod)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', wild_factors)
    
    def get_all_base_pets(self) -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM evolution_tree')
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def get_base_pet(self, base_name: str) -> Optional[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM evolution_tree WHERE base_pet_name = ?', (base_name,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None
    
    def get_skill(self, skill_id: int) -> Optional[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM skills WHERE id = ?', (skill_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None
    
    def get_skill_by_name(self, name: str) -> Optional[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM skills WHERE name = ?', (name,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None
    
    def get_pet_skills(self, base_name: str) -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT s.*, ps.learn_level, ps.learn_affection
            FROM skills s
            JOIN pet_skills ps ON s.id = ps.skill_id
            WHERE ps.pet_base_name = ?
            ORDER BY ps.learn_level
        ''', (base_name,))
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def create_player_pet(self, pet_data: Dict) -> str:
        import uuid
        unique_id = str(uuid.uuid4())
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO player_pets (
                unique_id, nickname, base_name, current_stage,
                level, exp, exp_to_next,
                hp, max_hp, attack, defense, sp_attack, sp_defense, speed,
                affection, learned_skills, gene_sequence, parent_genes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            unique_id,
            pet_data.get('nickname', pet_data.get('base_name', '未知')),
            pet_data.get('base_name', '未知'),
            pet_data.get('current_stage', 'base'),
            pet_data.get('level', 1),
            pet_data.get('exp', 0),
            pet_data.get('exp_to_next', 100),
            pet_data.get('hp', 100),
            pet_data.get('max_hp', 100),
            pet_data.get('attack', 50),
            pet_data.get('defense', 50),
            pet_data.get('sp_attack', 50),
            pet_data.get('sp_defense', 50),
            pet_data.get('speed', 50),
            pet_data.get('affection', 50),
            json.dumps(pet_data.get('learned_skills', [])),
            json.dumps(pet_data.get('gene_sequence', {})),
            json.dumps(pet_data.get('parent_genes', {}))
        ))
        
        conn.commit()
        conn.close()
        return unique_id
    
    def update_pet(self, unique_id: str, updates: Dict):
        conn = self._get_connection()
        cursor = conn.cursor()
        
        set_clauses = []
        values = []
        
        for key, value in updates.items():
            if key in ['learned_skills', 'gene_sequence', 'parent_genes']:
                value = json.dumps(value)
            set_clauses.append(f'{key} = ?')
            values.append(value)
        
        values.append(unique_id)
        
        query = f'UPDATE player_pets SET {", ".join(set_clauses)} WHERE unique_id = ?'
        cursor.execute(query, values)
        
        conn.commit()
        conn.close()
    
    def get_player_pet(self, unique_id: str) -> Optional[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM player_pets WHERE unique_id = ?', (unique_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            pet = dict(row)
            pet['learned_skills'] = json.loads(pet['learned_skills'])
            pet['gene_sequence'] = json.loads(pet['gene_sequence'])
            pet['parent_genes'] = json.loads(pet['parent_genes'])
            return pet
        return None
    
    def get_all_player_pets(self) -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM player_pets')
        rows = cursor.fetchall()
        conn.close()
        
        pets = []
        for row in rows:
            pet = dict(row)
            pet['learned_skills'] = json.loads(pet['learned_skills'])
            pet['gene_sequence'] = json.loads(pet['gene_sequence'])
            pet['parent_genes'] = json.loads(pet['parent_genes'])
            pets.append(pet)
        return pets
    
    def save_game_state(self, key: str, value: Dict):
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO game_state (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = ?
        ''', (key, json.dumps(value), json.dumps(value)))
        
        conn.commit()
        conn.close()
    
    def load_game_state(self, key: str) -> Optional[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT value FROM game_state WHERE key = ?', (key,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return json.loads(row['value'])
        return None
    
    def get_random_wild_factors(self) -> Dict:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM wild_factor_pool ORDER BY RANDOM() LIMIT 1')
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'hp': row['hp_mod'],
                'attack': row['attack_mod'],
                'defense': row['defense_mod'],
                'sp_attack': row['sp_attack_mod'],
                'sp_defense': row['sp_defense_mod'],
                'speed': row['speed_mod']
            }
        return {'hp': 0, 'attack': 0, 'defense': 0, 'sp_attack': 0, 'sp_defense': 0, 'speed': 0}
