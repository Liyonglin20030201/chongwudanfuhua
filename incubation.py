import random
from typing import Optional, Callable
from dataclasses import dataclass
from enum import Enum, auto

import pygame

from config import (
    INCUBATION_STAGES, STAGE_DURATION, PET_INTERACTION,
    WHITE, BLACK, ORANGE, YELLOW, PINK, GRAY, LIGHT_GRAY
)
from pet import Pet
from database import DatabaseManager
from signals import GameSignals

INCUBATION_TIMER_EVENT = pygame.USEREVENT + 1
CRACK_ANIMATION_EVENT = pygame.USEREVENT + 2


class CrackAnimationState(Enum):
    IDLE = auto()
    STARTING = auto()
    PLAYING = auto()
    FINISHED = auto()


@dataclass
class EggState:
    stage: int = 0
    total_stages: int = INCUBATION_STAGES
    stage_time_remaining: float = STAGE_DURATION
    stage_total_time: float = STAGE_DURATION
    is_incubating: bool = False
    pet_base_name: str = ''
    pet_nickname: str = ''
    has_been_petted_this_stage: bool = False
    
    def get_progress_percent(self) -> float:
        if self.stage_total_time <= 0:
            return 1.0
        return 1.0 - (self.stage_time_remaining / self.stage_total_time)
    
    def get_overall_progress(self) -> float:
        stage_progress = self.get_progress_percent()
        return (self.stage + stage_progress) / self.total_stages


class IncubationScene:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        
        self.db = DatabaseManager()
        self.signals = GameSignals()
        
        self.egg_state: Optional[EggState] = None
        self.hatching_pet: Optional[Pet] = None
        
        self.animation_frame = 0
        self.animation_timer = 0
        self.particles = []
        self.on_complete_callback: Optional[Callable] = None
        
        self.crack_animation_state = CrackAnimationState.IDLE
        self.crack_animation_frame = 0
        self.crack_animation_total_frames = 60
        
        self._init_ui_elements()
        
        self.signals.incubation_stage_complete.connect(self._on_stage_complete)
        self.signals.incubation_complete.connect(self._on_incubation_complete)
    
    def _init_ui_elements(self):
        self.font_large = pygame.font.Font(None, 48)
        self.font_medium = pygame.font.Font(None, 36)
        self.font_small = pygame.font.Font(None, 24)
        
        self.egg_rect = pygame.Rect(
            self.width // 2 - 100,
            self.height // 2 - 120,
            200,
            240
        )
        
        self.progress_bar_rect = pygame.Rect(
            self.width // 2 - 200,
            self.height // 2 + 160,
            400,
            30
        )
        
        self.start_button_rect = pygame.Rect(
            self.width // 2 - 150,
            self.height // 2 + 210,
            300,
            50
        )
        
        self.selected_pet_index = 0
        self.available_pets = self.db.get_all_base_pets()
    
    def start_incubation(self, base_pet_name: str, nickname: str = None):
        if self.egg_state and self.egg_state.is_incubating:
            return
        
        self.egg_state = EggState(
            pet_base_name=base_pet_name,
            pet_nickname=nickname or base_pet_name
        )
        self.egg_state.is_incubating = True
        self.egg_state.has_been_petted_this_stage = False
        
        pygame.time.set_timer(INCUBATION_TIMER_EVENT, 1000)
        
        self.save_state()
    
    def stop_timer(self):
        pygame.time.set_timer(INCUBATION_TIMER_EVENT, 0)
        pygame.time.set_timer(CRACK_ANIMATION_EVENT, 0)
    
    def handle_event(self, event: pygame.event.Event):
        if event.type == INCUBATION_TIMER_EVENT:
            if self.egg_state and self.egg_state.is_incubating:
                if self.crack_animation_state == CrackAnimationState.IDLE:
                    self.egg_state.stage_time_remaining -= 1
                    
                    if self.egg_state.stage_time_remaining <= 0:
                        self._start_crack_animation()
                    
                    self.save_state()
        
        elif event.type == CRACK_ANIMATION_EVENT:
            self._update_crack_animation()
    
    def _start_crack_animation(self):
        self.crack_animation_state = CrackAnimationState.STARTING
        self.crack_animation_frame = 0
        
        pygame.time.set_timer(CRACK_ANIMATION_EVENT, 16)
    
    def _update_crack_animation(self):
        if self.crack_animation_state == CrackAnimationState.IDLE:
            return
        
        self.crack_animation_frame += 1
        
        if self.crack_animation_state == CrackAnimationState.STARTING:
            if self.crack_animation_frame % 10 == 0:
                self._create_crack_particles()
            
            if self.crack_animation_frame >= 30:
                self.crack_animation_state = CrackAnimationState.PLAYING
                self._complete_stage_after_animation()
        
        elif self.crack_animation_state == CrackAnimationState.PLAYING:
            if self.crack_animation_frame % 5 == 0:
                self._create_crack_particles()
            
            if self.crack_animation_frame >= self.crack_animation_total_frames:
                self.crack_animation_state = CrackAnimationState.FINISHED
                pygame.time.set_timer(CRACK_ANIMATION_EVENT, 0)
                
                if self.egg_state and self.egg_state.stage >= self.egg_state.total_stages:
                    self._complete_incubation()
                else:
                    self.crack_animation_state = CrackAnimationState.IDLE
    
    def _create_crack_particles(self):
        for _ in range(8):
            self.particles.append({
                'x': self.width // 2 + random.randint(-80, 80),
                'y': self.height // 2 + random.randint(-100, 100),
                'vx': random.uniform(-3, 3),
                'vy': random.uniform(-6, -2),
                'life': 90,
                'color': random.choice([ORANGE, YELLOW, PINK, WHITE]),
                'size': random.randint(4, 10)
            })
    
    def _complete_stage_after_animation(self):
        if not self.egg_state:
            return
        
        self.egg_state.stage += 1
        self.egg_state.has_been_petted_this_stage = False
        
        self.signals.incubation_stage_complete.emit(
            self.egg_state.stage,
            self.egg_state.total_stages
        )
        
        if self.egg_state.stage >= self.egg_state.total_stages:
            pass
        else:
            self.egg_state.stage_time_remaining = STAGE_DURATION
            self.egg_state.stage_total_time = STAGE_DURATION
            self.save_state()
    
    def _complete_incubation(self):
        if not self.egg_state:
            return
        
        self.egg_state.is_incubating = False
        self.stop_timer()
        
        self.hatching_pet = Pet.create_from_base(
            base_name=self.egg_state.pet_base_name,
            nickname=self.egg_state.pet_nickname
        )
        
        self.signals.incubation_complete.emit(self.hatching_pet.unique_id)
        
        self.clear_state()
    
    def update(self, dt: float):
        self.animation_timer += dt
        if self.animation_timer >= 0.1:
            self.animation_timer = 0
            self.animation_frame = (self.animation_frame + 1) % 8
        
        self._update_particles(dt)
    
    def _update_particles(self, dt: float):
        for particle in self.particles[:]:
            particle['x'] += particle['vx']
            particle['y'] += particle['vy']
            particle['vy'] += 0.15
            particle['life'] -= 1
            
            if particle['life'] <= 0:
                self.particles.remove(particle)
    
    def pet_egg(self) -> bool:
        if not self.egg_state or not self.egg_state.is_incubating:
            return False
        
        if self.egg_state.has_been_petted_this_stage:
            return False
        
        if self.crack_animation_state != CrackAnimationState.IDLE:
            return False
        
        reduction = min(PET_INTERACTION, self.egg_state.stage_time_remaining)
        self.egg_state.stage_time_remaining -= reduction
        self.egg_state.has_been_petted_this_stage = True
        
        for _ in range(15):
            self.particles.append({
                'x': self.width // 2 + random.randint(-60, 60),
                'y': self.height // 2 + random.randint(-80, 80),
                'vx': random.uniform(-1.5, 1.5),
                'vy': random.uniform(-4, -1),
                'life': 50,
                'color': PINK,
                'size': random.randint(3, 6)
            })
        
        self.save_state()
        return True
    
    def render(self):
        self.screen.fill(WHITE)
        
        if self.egg_state is None or not self.egg_state.is_incubating:
            self._render_egg_selection()
        else:
            self._render_incubation()
        
        self._render_particles()
    
    def _render_egg_selection(self):
        title = self.font_large.render('选择要孵化的宠物蛋', True, BLACK)
        title_rect = title.get_rect(center=(self.width // 2, 100))
        self.screen.blit(title, title_rect)
        
        if self.available_pets:
            selected_pet = self.available_pets[self.selected_pet_index % len(self.available_pets)]
            
            pet_name = self.font_medium.render(
                selected_pet['base_pet_name'],
                True, BLACK
            )
            name_rect = pet_name.get_rect(center=(self.width // 2, 200))
            self.screen.blit(pet_name, name_rect)
            
            pet_desc = self.font_small.render(
                selected_pet.get('base_pet_description', ''),
                True, GRAY
            )
            desc_rect = pet_desc.get_rect(center=(self.width // 2, 250))
            self.screen.blit(pet_desc, desc_rect)
        
        left_btn = pygame.Rect(self.width // 2 - 250, 300, 80, 50)
        right_btn = pygame.Rect(self.width // 2 + 170, 300, 80, 50)
        
        pygame.draw.rect(self.screen, LIGHT_GRAY, left_btn, border_radius=10)
        pygame.draw.rect(self.screen, LIGHT_GRAY, right_btn, border_radius=10)
        
        left_text = self.font_large.render('<', True, BLACK)
        right_text = self.font_large.render('>', True, BLACK)
        
        self.screen.blit(left_text, left_text.get_rect(center=left_btn.center))
        self.screen.blit(right_text, right_text.get_rect(center=right_btn.center))
        
        egg_preview_rect = pygame.Rect(
            self.width // 2 - 75,
            380,
            150,
            180
        )
        
        egg_color = ORANGE
        if self.available_pets:
            from config import SKILL_TYPES
            pet_type = selected_pet['base_pet_type']
            if pet_type in SKILL_TYPES:
                egg_color = SKILL_TYPES[pet_type][0]
        
        pygame.draw.ellipse(self.screen, egg_color, egg_preview_rect)
        pygame.draw.ellipse(self.screen, BLACK, egg_preview_rect, 3)
        
        highlight_rect = egg_preview_rect.copy()
        highlight_rect.width = 20
        highlight_rect.x += 30
        highlight_rect.y += 20
        highlight_rect.height = 60
        pygame.draw.ellipse(self.screen, (255, 200, 200), highlight_rect)
        
        pygame.draw.rect(self.screen, ORANGE, self.start_button_rect, border_radius=10)
        start_text = self.font_medium.render('开始孵化', True, WHITE)
        start_rect = start_text.get_rect(center=self.start_button_rect.center)
        self.screen.blit(start_text, start_rect)
        
        info_text = self.font_small.render('点击宠物蛋可以缩短孵化时间', True, GRAY)
        info_rect = info_text.get_rect(center=(self.width // 2, self.height - 50))
        self.screen.blit(info_text, info_rect)
    
    def _render_incubation(self):
        pygame.draw.rect(self.screen, LIGHT_GRAY, (
            self.width // 2 - 150,
            self.height // 2 + 130,
            300,
            120
        ), border_radius=10)
        
        egg_rect = self.egg_rect.copy()
        
        egg_color = ORANGE
        base_pet = self.db.get_base_pet(self.egg_state.pet_base_name)
        if base_pet:
            from config import SKILL_TYPES
            pet_type = base_pet['base_pet_type']
            if pet_type in SKILL_TYPES:
                egg_color = SKILL_TYPES[pet_type][0]
        
        wobble = 0
        if self.animation_frame % 2 == 0:
            wobble = 2
        
        if self.crack_animation_state == CrackAnimationState.PLAYING:
            shake = random.randint(-5, 5)
            egg_rect.x += shake
        
        egg_rect.x += wobble
        pygame.draw.ellipse(self.screen, egg_color, egg_rect)
        pygame.draw.ellipse(self.screen, BLACK, egg_rect, 3)
        
        highlight_rect = egg_rect.copy()
        highlight_rect.width = 30
        highlight_rect.x += 40
        highlight_rect.y += 30
        highlight_rect.height = 80
        pygame.draw.ellipse(self.screen, (255, 220, 220), highlight_rect)
        
        if self.egg_state.stage > 0:
            self._draw_cracks(egg_rect)
        
        stage_text = self.font_medium.render(
            f'阶段 {self.egg_state.stage + 1} / {self.egg_state.total_stages}',
            True, BLACK
        )
        stage_rect = stage_text.get_rect(center=(self.width // 2, 80))
        self.screen.blit(stage_text, stage_rect)
        
        pet_name_text = self.font_medium.render(
            f'正在孵化: {self.egg_state.pet_nickname}',
            True, BLACK
        )
        name_rect = pet_name_text.get_rect(center=(self.width // 2, 130))
        self.screen.blit(pet_name_text, name_rect)
        
        minutes = int(self.egg_state.stage_time_remaining // 60)
        seconds = int(self.egg_state.stage_time_remaining % 60)
        time_text = self.font_large.render(
            f'{minutes:02d}:{seconds:02d}',
            True, BLACK
        )
        time_rect = time_text.get_rect(center=(self.width // 2, self.height // 2 + 140))
        self.screen.blit(time_text, time_rect)
        
        pygame.draw.rect(self.screen, GRAY, self.progress_bar_rect, border_radius=5)
        
        progress = self.egg_state.get_progress_percent()
        fill_width = int(self.progress_bar_rect.width * progress)
        if fill_width > 0:
            fill_rect = pygame.Rect(
                self.progress_bar_rect.x,
                self.progress_bar_rect.y,
                fill_width,
                self.progress_bar_rect.height
            )
            pygame.draw.rect(self.screen, GREEN, fill_rect, border_radius=5)
        
        overall_progress = self.egg_state.get_overall_progress()
        overall_text = self.font_small.render(
            f'总进度: {overall_progress * 100:.1f}%',
            True, GRAY
        )
        overall_rect = overall_text.get_rect(
            center=(self.width // 2, self.progress_bar_rect.y - 20)
        )
        self.screen.blit(overall_text, overall_rect)
        
        if self.crack_animation_state != CrackAnimationState.IDLE:
            status_text = self.font_small.render('破壳中...', True, ORANGE)
        elif self.egg_state.has_been_petted_this_stage:
            status_text = self.font_small.render('已抚摸 (本阶段)', True, PINK)
        else:
            status_text = self.font_small.render('点击蛋进行抚摸 (-2分钟)', True, BLACK)
        
        status_rect = status_text.get_rect(center=(self.width // 2, self.height - 50))
        self.screen.blit(status_text, status_rect)
    
    def _draw_cracks(self, egg_rect):
        crack_color = BLACK
        center_x = egg_rect.centerx
        center_y = egg_rect.centery
        
        if self.egg_state.stage >= 1:
            pygame.draw.line(self.screen, crack_color,
                           (center_x - 40, center_y - 30),
                           (center_x + 20, center_y + 10), 3)
            pygame.draw.line(self.screen, crack_color,
                           (center_x + 30, center_y - 20),
                           (center_x - 10, center_y + 40), 3)
        
        if self.egg_state.stage >= 2:
            pygame.draw.line(self.screen, crack_color,
                           (center_x - 60, center_y),
                           (center_x + 60, center_y), 4)
            pygame.draw.line(self.screen, crack_color,
                           (center_x, center_y - 60),
                           (center_x, center_y + 60), 4)
    
    def _render_particles(self):
        for particle in self.particles:
            alpha = int(255 * max(0, particle['life'] / 90))
            surface = pygame.Surface((particle['size'] * 2, particle['size'] * 2), pygame.SRCALPHA)
            pygame.draw.circle(surface, (*particle['color'], alpha),
                             (particle['size'], particle['size']), particle['size'])
            self.screen.blit(surface, (particle['x'] - particle['size'], particle['y'] - particle['size']))
    
    def _on_stage_complete(self, stage, total_stages):
        pass
    
    def _on_incubation_complete(self, pet_id):
        if self.on_complete_callback:
            self.on_complete_callback(pet_id)
    
    def handle_click(self, pos: tuple) -> bool:
        if self.egg_state is None or not self.egg_state.is_incubating:
            return self._handle_selection_click(pos)
        else:
            return self._handle_incubation_click(pos)
    
    def _handle_selection_click(self, pos: tuple) -> bool:
        left_btn = pygame.Rect(self.width // 2 - 250, 300, 80, 50)
        right_btn = pygame.Rect(self.width // 2 + 170, 300, 80, 50)
        
        if left_btn.collidepoint(pos):
            self.selected_pet_index = (self.selected_pet_index - 1) % len(self.available_pets)
            return True
        
        if right_btn.collidepoint(pos):
            self.selected_pet_index = (self.selected_pet_index + 1) % len(self.available_pets)
            return True
        
        if self.start_button_rect.collidepoint(pos) and self.available_pets:
            selected_pet = self.available_pets[self.selected_pet_index % len(self.available_pets)]
            self.start_incubation(selected_pet['base_pet_name'])
            return True
        
        return False
    
    def _handle_incubation_click(self, pos: tuple) -> bool:
        if self.egg_rect.collidepoint(pos):
            return self.pet_egg()
        return False
    
    def save_state(self):
        if self.egg_state:
            state = {
                'stage': self.egg_state.stage,
                'stage_time_remaining': self.egg_state.stage_time_remaining,
                'stage_total_time': self.egg_state.stage_total_time,
                'is_incubating': self.egg_state.is_incubating,
                'pet_base_name': self.egg_state.pet_base_name,
                'pet_nickname': self.egg_state.pet_nickname,
                'has_been_petted_this_stage': self.egg_state.has_been_petted_this_stage
            }
            self.db.save_game_state('incubation_egg', state)
    
    def load_state(self):
        state = self.db.load_game_state('incubation_egg')
        if state:
            self.egg_state = EggState(
                stage=state.get('stage', 0),
                stage_time_remaining=state.get('stage_time_remaining', STAGE_DURATION),
                stage_total_time=state.get('stage_total_time', STAGE_DURATION),
                is_incubating=state.get('is_incubating', False),
                pet_base_name=state.get('pet_base_name', ''),
                pet_nickname=state.get('pet_nickname', ''),
                has_been_petted_this_stage=state.get('has_been_petted_this_stage', False)
            )
            if self.egg_state.is_incubating:
                pygame.time.set_timer(INCUBATION_TIMER_EVENT, 1000)
    
    def clear_state(self):
        self.egg_state = None
        self.crack_animation_state = CrackAnimationState.IDLE
        self.stop_timer()
        self.db.save_game_state('incubation_egg', {})
