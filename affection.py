import random
import time
from typing import Optional, List, Dict, Callable
from dataclasses import dataclass

import pygame

from config import (
    MAX_AFFECTION,
    WHITE, BLACK, GRAY, LIGHT_GRAY, DARK_GRAY,
    RED, GREEN, BLUE, YELLOW, ORANGE, PINK, BROWN, PURPLE
)
from pet import Pet
from database import DatabaseManager
from signals import GameSignals


@dataclass
class Interaction:
    name: str
    display_name: str
    affection_gain: int
    cooldown: float
    color: tuple
    icon: str
    description: str


INTERACTIONS = [
    Interaction(
        name='feed',
        display_name='喂食',
        affection_gain=10,
        cooldown=30.0,
        color=ORANGE,
        icon='🍖',
        description='给宠物喂食，提升亲密度'
    ),
    Interaction(
        name='pet',
        display_name='抚摸',
        affection_gain=5,
        cooldown=10.0,
        color=PINK,
        icon='🤚',
        description='轻轻抚摸宠物'
    ),
    Interaction(
        name='train',
        display_name='训练',
        affection_gain=15,
        cooldown=60.0,
        color=BROWN,
        icon='⚔️',
        description='进行训练，提升较多亲密度'
    ),
    Interaction(
        name='bath',
        display_name='洗澡',
        affection_gain=8,
        cooldown=45.0,
        color=BLUE,
        icon='💧',
        description='给宠物洗澡'
    )
]


@dataclass
class InteractionParticle:
    x: int
    y: int
    vx: float
    vy: float
    life: int
    color: tuple
    size: int
    text: Optional[str] = None


class AffectionScene:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        
        self.db = DatabaseManager()
        self.signals = GameSignals()
        
        self.current_pet: Optional[Pet] = None
        self.particles: List[InteractionParticle] = []
        
        self.interaction_cooldowns: Dict[str, float] = {}
        self.last_interaction_time: Dict[str, float] = {}
        
        self.on_pet_changed: Optional[Callable] = None
        
        self.animation_frame = 0
        self.animation_timer = 0
        self.pet_offset = 0
        self.is_happy = False
        self.happy_timer = 0
        
        self._init_ui()
        self._load_cooldowns()
    
    def _init_ui(self):
        self.font_large = pygame.font.Font(None, 48)
        self.font_medium = pygame.font.Font(None, 32)
        self.font_small = pygame.font.Font(None, 24)
        
        self.pet_display_rect = pygame.Rect(
            self.width // 2 - 150,
            150,
            300,
            300
        )
        
        button_width = 140
        button_height = 80
        button_gap = 20
        total_width = button_width * 4 + button_gap * 3
        start_x = (self.width - total_width) // 2
        
        self.interaction_buttons = []
        for i, interaction in enumerate(INTERACTIONS):
            btn_rect = pygame.Rect(
                start_x + i * (button_width + button_gap),
                self.height - 180,
                button_width,
                button_height
            )
            self.interaction_buttons.append((btn_rect, interaction))
        
        self.pet_select_prev = pygame.Rect(50, self.height // 2 - 30, 60, 60)
        self.pet_select_next = pygame.Rect(self.width - 110, self.height // 2 - 30, 60, 60)
        
        self.affection_hearts_rect = pygame.Rect(
            self.width // 2 - 200,
            80,
            400,
            40
        )
    
    def set_pet(self, pet: Pet):
        self.current_pet = pet
        if self.on_pet_changed:
            self.on_pet_changed(pet)
    
    def update(self, dt: float):
        self.animation_timer += dt
        if self.animation_timer >= 0.15:
            self.animation_timer = 0
            self.animation_frame = (self.animation_frame + 1) % 4
            
            if self.current_pet:
                self.pet_offset = random.randint(-5, 5) if self.is_happy else random.randint(-2, 2)
        
        if self.is_happy:
            self.happy_timer -= dt
            if self.happy_timer <= 0:
                self.is_happy = False
        
        self._update_particles(dt)
    
    def _update_particles(self, dt: float):
        for particle in self.particles[:]:
            particle.x += particle.vx
            particle.y += particle.vy
            particle.vy += 0.15
            particle.life -= 1
            
            if particle.life <= 0:
                self.particles.remove(particle)
    
    def perform_interaction(self, interaction_name: str) -> bool:
        if not self.current_pet:
            return False
        
        current_time = time.time()
        interaction = None
        
        for inter in INTERACTIONS:
            if inter.name == interaction_name:
                interaction = inter
                break
        
        if not interaction:
            return False
        
        last_time = self.last_interaction_time.get(interaction_name, 0)
        if current_time - last_time < interaction.cooldown:
            return False
        
        self.last_interaction_time[interaction_name] = current_time
        self.current_pet.add_affection(interaction.affection_gain)
        
        self._create_interaction_particles(interaction)
        self.is_happy = True
        self.happy_timer = 1.0
        
        self._save_cooldowns()
        
        return True
    
    def _create_interaction_particles(self, interaction: Interaction):
        center_x = self.pet_display_rect.centerx
        center_y = self.pet_display_rect.centery
        
        for _ in range(15):
            self.particles.append(InteractionParticle(
                x=center_x + random.randint(-80, 80),
                y=center_y + random.randint(-80, 80),
                vx=random.uniform(-2, 2),
                vy=random.uniform(-4, -1),
                life=60,
                color=interaction.color,
                size=random.randint(4, 10)
            ))
        
        self.particles.append(InteractionParticle(
            x=center_x,
            y=center_y - 100,
            vx=0,
            vy=-1,
            life=90,
            color=BLACK,
            size=0,
            text=f'+{interaction.affection_gain}'
        ))
        
        for _ in range(5):
            self.particles.append(InteractionParticle(
                x=center_x + random.randint(-60, 60),
                y=center_y + random.randint(-60, 20),
                vx=random.uniform(-1, 1),
                vy=random.uniform(-2, -0.5),
                life=45,
                color=RED,
                size=8,
                text='❤'
            ))
    
    def render(self):
        self.screen.fill((250, 240, 230))
        
        pygame.draw.rect(self.screen, (230, 230, 255), (0, 0, self.width, self.height // 2))
        pygame.draw.rect(self.screen, (200, 240, 200), (0, self.height // 2, self.width, self.height // 2))
        
        self._render_affection_bar()
        self._render_pet()
        self._render_interaction_buttons()
        self._render_pet_selector()
        self._render_particles()
        self._render_pet_info()
    
    def _render_affection_bar(self):
        if not self.current_pet:
            return
        
        bar_bg = pygame.Rect(
            self.width // 2 - 220,
            70,
            440,
            50
        )
        pygame.draw.rect(self.screen, LIGHT_GRAY, bar_bg, border_radius=10)
        
        fill_width = int(400 * (self.current_pet.affection / MAX_AFFECTION))
        if fill_width > 0:
            bar_fill = pygame.Rect(
                self.width // 2 - 200,
                80,
                fill_width,
                30
            )
            
            if self.current_pet.affection >= 200:
                color = RED
            elif self.current_pet.affection >= 100:
                color = PINK
            else:
                color = ORANGE
            
            pygame.draw.rect(self.screen, color, bar_fill, border_radius=5)
        
        label = self.font_medium.render('亲密度', True, BLACK)
        label_rect = label.get_rect(center=(self.width // 2, 45))
        self.screen.blit(label, label_rect)
        
        hearts = min(10, self.current_pet.affection // 25)
        for i in range(10):
            heart_color = RED if i < hearts else GRAY
            heart_text = self.font_small.render('❤', True, heart_color)
            self.screen.blit(heart_text, (self.width // 2 - 180 + i * 40, 115))
        
        value_text = self.font_small.render(
            f'{self.current_pet.affection}/{MAX_AFFECTION}',
            True, BLACK
        )
        value_rect = value_text.get_rect(center=(self.width // 2, 85))
        self.screen.blit(value_text, value_rect)
    
    def _render_pet(self):
        if not self.current_pet:
            placeholder = self.font_large.render('请选择宠物', True, GRAY)
            rect = placeholder.get_rect(center=self.pet_display_rect.center)
            self.screen.blit(placeholder, rect)
            return
        
        rect = self.pet_display_rect.copy()
        rect.y += self.pet_offset
        
        if self.is_happy:
            shake = random.randint(-3, 3)
            rect.x += shake
        
        from config import SKILL_TYPES
        pet_color = SKILL_TYPES.get(self.current_pet.pet_type, (GRAY, ''))[0]
        
        pygame.draw.ellipse(self.screen, pet_color, rect)
        pygame.draw.ellipse(self.screen, BLACK, rect, 4)
        
        highlight = rect.copy()
        highlight.width = 40
        highlight.x += 50
        highlight.y += 40
        highlight.height = 80
        pygame.draw.ellipse(self.screen, (255, 220, 220), highlight)
        
        eye_y = rect.centery - 30
        left_eye = pygame.Rect(rect.centerx - 40, eye_y, 15, 15)
        right_eye = pygame.Rect(rect.centerx + 25, eye_y, 15, 15)
        
        if self.is_happy:
            pygame.draw.arc(self.screen, BLACK, left_eye, 3.14, 0, 3)
            pygame.draw.arc(self.screen, BLACK, right_eye, 3.14, 0, 3)
        else:
            pygame.draw.ellipse(self.screen, BLACK, left_eye)
            pygame.draw.ellipse(self.screen, BLACK, right_eye)
        
        mouth_rect = pygame.Rect(rect.centerx - 20, rect.centery + 20, 40, 20)
        if self.is_happy:
            pygame.draw.arc(self.screen, BLACK, mouth_rect, 0, 3.14, 3)
        else:
            pygame.draw.line(self.screen, BLACK,
                           (rect.centerx - 15, rect.centery + 30),
                           (rect.centerx + 15, rect.centery + 30), 2)
        
        name = self.font_large.render(self.current_pet.get_display_name(), True, BLACK)
        name_rect = name.get_rect(midtop=(rect.centerx, rect.bottom + 20))
        self.screen.blit(name, name_rect)
        
        level_text = self.font_medium.render(f'Lv.{self.current_pet.level}', True, BLACK)
        level_rect = level_text.get_rect(midtop=(rect.centerx, name_rect.bottom + 5))
        self.screen.blit(level_text, level_rect)
    
    def _render_interaction_buttons(self):
        current_time = time.time()
        
        for btn_rect, interaction in self.interaction_buttons:
            last_time = self.last_interaction_time.get(interaction.name, 0)
            elapsed = current_time - last_time
            is_on_cooldown = elapsed < interaction.cooldown
            
            if is_on_cooldown:
                color = DARK_GRAY
            else:
                color = LIGHT_GRAY
            
            pygame.draw.rect(self.screen, color, btn_rect, border_radius=10)
            pygame.draw.rect(self.screen, interaction.color, btn_rect, 3, border_radius=10)
            
            if is_on_cooldown:
                remaining = int(interaction.cooldown - elapsed)
                cooldown_text = self.font_medium.render(f'{remaining}s', True, GRAY)
                cooldown_rect = cooldown_text.get_rect(center=btn_rect.center)
                self.screen.blit(cooldown_text, cooldown_rect)
                
                overlay = btn_rect.copy()
                overlay_height = int(btn_rect.height * (remaining / interaction.cooldown))
                overlay.y = btn_rect.y + btn_rect.height - overlay_height
                overlay.height = overlay_height
                overlay_surface = pygame.Surface((overlay.width, overlay.height))
                overlay_surface.set_alpha(100)
                overlay_surface.fill(DARK_GRAY)
                self.screen.blit(overlay_surface, (overlay.x, overlay.y))
            else:
                name = self.font_medium.render(interaction.display_name, True, BLACK)
                name_rect = name.get_rect(center=(btn_rect.centerx, btn_rect.y + 25))
                self.screen.blit(name, name_rect)
                
                gain_text = self.font_small.render(f'+{interaction.affection_gain} ❤', True, RED)
                gain_rect = gain_text.get_rect(center=(btn_rect.centerx, btn_rect.y + 55))
                self.screen.blit(gain_text, gain_rect)
    
    def _render_pet_selector(self):
        all_pets = self.db.get_all_player_pets()
        if not all_pets:
            return
        
        pygame.draw.rect(self.screen, LIGHT_GRAY, self.pet_select_prev, border_radius=10)
        pygame.draw.rect(self.screen, BLACK, self.pet_select_prev, 2, border_radius=10)
        
        prev_text = self.font_large.render('<', True, BLACK)
        self.screen.blit(prev_text, prev_text.get_rect(center=self.pet_select_prev.center))
        
        pygame.draw.rect(self.screen, LIGHT_GRAY, self.pet_select_next, border_radius=10)
        pygame.draw.rect(self.screen, BLACK, self.pet_select_next, 2, border_radius=10)
        
        next_text = self.font_large.render('>', True, BLACK)
        self.screen.blit(next_text, next_text.get_rect(center=self.pet_select_next.center))
    
    def _render_pet_info(self):
        if not self.current_pet:
            return
        
        info_x = 20
        info_y = self.height - 300
        
        stats = [
            ('HP', self.current_pet.stats.max_hp),
            ('攻击', self.current_pet.stats.attack),
            ('防御', self.current_pet.stats.defense),
            ('特攻', self.current_pet.stats.sp_attack),
            ('特防', self.current_pet.stats.sp_defense),
            ('速度', self.current_pet.stats.speed)
        ]
        
        title = self.font_medium.render('属性面板', True, BLACK)
        self.screen.blit(title, (info_x, info_y - 30))
        
        for i, (name, value) in enumerate(stats):
            stat_text = self.font_small.render(f'{name}: {value}', True, BLACK)
            self.screen.blit(stat_text, (info_x, info_y + i * 25))
        
        if self.current_pet.learned_skills:
            skill_title = self.font_medium.render('已学技能', True, BLACK)
            self.screen.blit(skill_title, (self.width - 200, info_y - 30))
            
            for i, learned_skill in enumerate(self.current_pet.learned_skills):
                skill = self.db.get_skill(learned_skill.skill_id)
                if skill:
                    from config import SKILL_TYPES
                    color = SKILL_TYPES.get(skill['type'], (BLACK, ''))[0]
                    skill_text = self.font_small.render(f'• {skill["name"]}', True, color)
                    self.screen.blit(skill_text, (self.width - 200, info_y + i * 25))
    
    def _render_particles(self):
        for particle in self.particles:
            if particle.text:
                alpha = int(255 * (particle.life / 90))
                text_surface = self.font_medium.render(particle.text, True, RED if particle.text == '❤' else GREEN)
                text_surface.set_alpha(alpha)
                self.screen.blit(text_surface, (particle.x - 20, particle.y))
            else:
                alpha = int(255 * (particle.life / 60))
                surface = pygame.Surface((particle.size * 2, particle.size * 2), pygame.SRCALPHA)
                pygame.draw.circle(surface, (*particle.color, alpha),
                                 (particle.size, particle.size), particle.size)
                self.screen.blit(surface, (particle.x - particle.size, particle.y - particle.size))
    
    def handle_click(self, pos: tuple) -> bool:
        current_time = time.time()
        
        for btn_rect, interaction in self.interaction_buttons:
            if btn_rect.collidepoint(pos):
                last_time = self.last_interaction_time.get(interaction.name, 0)
                if current_time - last_time >= interaction.cooldown:
                    return self.perform_interaction(interaction.name)
                return False
        
        all_pets = self.db.get_all_player_pets()
        if all_pets and self.current_pet:
            current_idx = 0
            for i, p in enumerate(all_pets):
                if p['unique_id'] == self.current_pet.unique_id:
                    current_idx = i
                    break
            
            if self.pet_select_prev.collidepoint(pos):
                prev_idx = (current_idx - 1) % len(all_pets)
                prev_pet = Pet.load_from_db(all_pets[prev_idx]['unique_id'])
                if prev_pet:
                    self.set_pet(prev_pet)
                return True
            
            if self.pet_select_next.collidepoint(pos):
                next_idx = (current_idx + 1) % len(all_pets)
                next_pet = Pet.load_from_db(all_pets[next_idx]['unique_id'])
                if next_pet:
                    self.set_pet(next_pet)
                return True
        
        if self.pet_display_rect.collidepoint(pos):
            return self.perform_interaction('pet')
        
        return False
    
    def _save_cooldowns(self):
        state = {
            'last_interaction_time': self.last_interaction_time
        }
        self.db.save_game_state('affection_cooldowns', state)
    
    def _load_cooldowns(self):
        state = self.db.load_game_state('affection_cooldowns')
        if state:
            self.last_interaction_time = state.get('last_interaction_time', {})
