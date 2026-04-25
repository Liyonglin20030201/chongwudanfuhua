import sys
from enum import Enum
from typing import Optional, List

import pygame

from config import (
    SCREEN_WIDTH, SCREEN_HEIGHT, FPS,
    WHITE, BLACK, GRAY, LIGHT_GRAY, DARK_GRAY,
    RED, GREEN, BLUE, ORANGE, PINK, YELLOW
)
from database import DatabaseManager
from signals import GameSignals
from pet import Pet
from incubation import IncubationScene
from battle import BattleScene
from affection import AffectionScene


class GameScene(Enum):
    MAIN = 0
    INCUBATION = 1
    BATTLE = 2
    AFFECTION = 3
    POKEDEX = 4


class MainMenu:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        
        self.db = DatabaseManager()
        self.signals = GameSignals()
        
        self.font_large = pygame.font.Font(None, 64)
        self.font_medium = pygame.font.Font(None, 40)
        self.font_small = pygame.font.Font(None, 28)
        
        self.current_pet: Optional[Pet] = None
        self.all_pets: List[Pet] = []
        
        button_width = 200
        button_height = 60
        button_gap = 20
        start_x = (self.width - (button_width * 2 + button_gap)) // 2
        
        self.menu_buttons = [
            (pygame.Rect(start_x, 300, button_width, button_height), '孵化中心', GameScene.INCUBATION),
            (pygame.Rect(start_x + button_width + button_gap, 300, button_width, button_height), '开始战斗', GameScene.BATTLE),
            (pygame.Rect(start_x, 400, button_width, button_height), '宠物互动', GameScene.AFFECTION),
            (pygame.Rect(start_x + button_width + button_gap, 400, button_width, button_height), '宠物图鉴', GameScene.POKEDEX),
        ]
        
        self._load_pets()
    
    def _load_pets(self):
        pet_data = self.db.get_all_player_pets()
        self.all_pets = []
        
        for data in pet_data:
            pet = Pet.load_from_db(data['unique_id'])
            if pet:
                self.all_pets.append(pet)
        
        if self.all_pets and not self.current_pet:
            self.current_pet = self.all_pets[0]
    
    def render(self):
        self.screen.fill((240, 248, 255))
        
        title = self.font_large.render('宠物蛋孵化与对战游戏', True, ORANGE)
        title_rect = title.get_rect(center=(self.width // 2, 100))
        pygame.draw.rect(self.screen, WHITE, (title_rect.x - 20, title_rect.y - 10, 
                                               title_rect.width + 40, title_rect.height + 20),
                        border_radius=10)
        self.screen.blit(title, title_rect)
        
        for btn_rect, text, _ in self.menu_buttons:
            pygame.draw.rect(self.screen, LIGHT_GRAY, btn_rect, border_radius=10)
            pygame.draw.rect(self.screen, ORANGE, btn_rect, 3, border_radius=10)
            
            btn_text = self.font_medium.render(text, True, BLACK)
            btn_rect_text = btn_text.get_rect(center=btn_rect.center)
            self.screen.blit(btn_text, btn_rect_text)
        
        self._render_status_panel()
        self._render_pokedex_preview()
    
    def _render_status_panel(self):
        panel_rect = pygame.Rect(20, 150, 280, 500)
        pygame.draw.rect(self.screen, (230, 230, 240), panel_rect, border_radius=15)
        pygame.draw.rect(self.screen, GRAY, panel_rect, 3, border_radius=15)
        
        title = self.font_medium.render('携带宠物', True, BLACK)
        title_rect = title.get_rect(midtop=(panel_rect.centerx, panel_rect.y + 15))
        self.screen.blit(title, title_rect)
        
        if not self.current_pet:
            no_pet = self.font_small.render('暂无宠物', True, GRAY)
            no_pet_rect = no_pet.get_rect(center=panel_rect.center)
            self.screen.blit(no_pet, no_pet_rect)
            return
        
        pet_rect = pygame.Rect(panel_rect.x + 65, panel_rect.y + 60, 150, 120)
        
        from config import SKILL_TYPES
        pet_color = SKILL_TYPES.get(self.current_pet.pet_type, (GRAY, ''))[0]
        pygame.draw.ellipse(self.screen, pet_color, pet_rect)
        pygame.draw.ellipse(self.screen, BLACK, pet_rect, 2)
        
        name = self.font_medium.render(self.current_pet.get_display_name(), True, BLACK)
        name_rect = name.get_rect(midtop=(panel_rect.centerx, pet_rect.bottom + 10))
        self.screen.blit(name, name_rect)
        
        level_text = self.font_small.render(f'Lv.{self.current_pet.level}', True, BLACK)
        level_rect = level_text.get_rect(midtop=(panel_rect.centerx, name_rect.bottom + 5))
        self.screen.blit(level_text, level_rect)
        
        hp_text = self.font_small.render(
            f'HP: {self.current_pet.stats.hp}/{self.current_pet.stats.max_hp}',
            True, BLACK
        )
        hp_rect = hp_text.get_rect(topleft=(panel_rect.x + 20, level_rect.bottom + 20))
        self.screen.blit(hp_text, hp_rect)
        
        hp_bar_rect = pygame.Rect(panel_rect.x + 20, hp_rect.bottom + 5, 240, 15)
        pygame.draw.rect(self.screen, GRAY, hp_bar_rect, border_radius=5)
        hp_fill = int(240 * (self.current_pet.stats.hp / self.current_pet.stats.max_hp))
        if hp_fill > 0:
            fill_rect = pygame.Rect(hp_bar_rect.x, hp_bar_rect.y, hp_fill, hp_bar_rect.height)
            pygame.draw.rect(self.screen, GREEN, fill_rect, border_radius=5)
        
        affection_text = self.font_small.render(f'亲密度: {self.current_pet.affection}/255', True, BLACK)
        affection_rect = affection_text.get_rect(topleft=(panel_rect.x + 20, hp_bar_rect.bottom + 15))
        self.screen.blit(affection_text, affection_rect)
        
        hearts = min(10, self.current_pet.affection // 25)
        for i in range(10):
            heart_color = RED if i < hearts else GRAY
            heart = self.font_small.render('❤', True, heart_color)
            self.screen.blit(heart, (panel_rect.x + 20 + i * 24, affection_rect.bottom + 5))
        
        skills_title = self.font_small.render('已学技能:', True, BLACK)
        skills_rect = skills_title.get_rect(topleft=(panel_rect.x + 20, affection_rect.bottom + 35))
        self.screen.blit(skills_title, skills_rect)
        
        for i, learned_skill in enumerate(self.current_pet.learned_skills[:4]):
            skill = self.db.get_skill(learned_skill.skill_id)
            if skill:
                color = SKILL_TYPES.get(skill['type'], (BLACK, ''))[0]
                skill_text = self.font_small.render(f'  • {skill["name"]}', True, color)
                skill_rect = skill_text.get_rect(topleft=(panel_rect.x + 20, skills_rect.bottom + 5 + i * 22))
                self.screen.blit(skill_text, skill_rect)
    
    def _render_pokedex_preview(self):
        panel_rect = pygame.Rect(self.width - 300, 150, 280, 500)
        pygame.draw.rect(self.screen, (240, 230, 220), panel_rect, border_radius=15)
        pygame.draw.rect(self.screen, GRAY, panel_rect, 3, border_radius=15)
        
        title = self.font_medium.render('宠物图鉴', True, BLACK)
        title_rect = title.get_rect(midtop=(panel_rect.centerx, panel_rect.y + 15))
        self.screen.blit(title, title_rect)
        
        self._load_pets()
        
        if not self.all_pets:
            no_pet = self.font_small.render('暂无宠物', True, GRAY)
            no_pet_rect = no_pet.get_rect(center=panel_rect.center)
            self.screen.blit(no_pet, no_pet_rect)
            return
        
        card_size = 60
        cols = 3
        start_x = panel_rect.x + 30
        start_y = panel_rect.y + 60
        
        for i, pet in enumerate(self.all_pets[:9]):
            row = i // cols
            col = i % cols
            
            card_rect = pygame.Rect(
                start_x + col * (card_size + 15),
                start_y + row * (card_size + 15),
                card_size,
                card_size
            )
            
            from config import SKILL_TYPES
            pet_color = SKILL_TYPES.get(pet.pet_type, (GRAY, ''))[0]
            
            pygame.draw.ellipse(self.screen, pet_color, card_rect)
            pygame.draw.ellipse(self.screen, BLACK, card_rect, 2)
            
            name = self.font_small.render(pet.get_display_name()[:4], True, BLACK)
            name_rect = name.get_rect(midtop=(card_rect.centerx, card_rect.bottom + 2))
            name_surface = pygame.Surface((name_rect.width + 4, name_rect.height + 4), pygame.SRCALPHA)
            pygame.draw.rect(name_surface, (*WHITE, 200), (0, 0, name_rect.width + 4, name_rect.height + 4))
            name_surface.blit(name, (2, 2))
            self.screen.blit(name_surface, (name_rect.x - 2, name_rect.y))
        
        count_text = self.font_small.render(f'已收集: {len(self.all_pets)} 只', True, BLACK)
        count_rect = count_text.get_rect(midbottom=(panel_rect.centerx, panel_rect.bottom - 15))
        self.screen.blit(count_text, count_rect)
    
    def handle_click(self, pos: tuple) -> Optional[GameScene]:
        for btn_rect, _, scene in self.menu_buttons:
            if btn_rect.collidepoint(pos):
                if scene == GameScene.BATTLE and not self.current_pet:
                    return None
                return scene
        return None
    
    def get_current_pet(self) -> Optional[Pet]:
        return self.current_pet
    
    def set_current_pet(self, pet: Pet):
        self.current_pet = pet
        self._load_pets()


class PokedexScene:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        
        self.db = DatabaseManager()
        self.font_large = pygame.font.Font(None, 48)
        self.font_medium = pygame.font.Font(None, 32)
        self.font_small = pygame.font.Font(None, 24)
        
        self.all_pets: List[Pet] = []
        self.selected_index = 0
        self.scroll_offset = 0
        
        self.back_button = pygame.Rect(20, 20, 120, 50)
        self._load_pets()
    
    def _load_pets(self):
        pet_data = self.db.get_all_player_pets()
        self.all_pets = []
        
        for data in pet_data:
            pet = Pet.load_from_db(data['unique_id'])
            if pet:
                self.all_pets.append(pet)
    
    def render(self):
        self.screen.fill((240, 248, 255))
        
        pygame.draw.rect(self.screen, ORANGE, self.back_button, border_radius=10)
        back_text = self.font_medium.render('返回', True, WHITE)
        back_rect = back_text.get_rect(center=self.back_button.center)
        self.screen.blit(back_text, back_rect)
        
        title = self.font_large.render('宠物图鉴', True, ORANGE)
        title_rect = title.get_rect(center=(self.width // 2, 30))
        self.screen.blit(title, title_rect)
        
        if not self.all_pets:
            no_pet = self.font_medium.render('暂无宠物，快去孵化吧！', True, GRAY)
            no_pet_rect = no_pet.get_rect(center=(self.width // 2, self.height // 2))
            self.screen.blit(no_pet, no_pet_rect)
            return
        
        card_width = 180
        card_height = 200
        card_gap = 20
        cols = 4
        
        start_x = (self.width - (card_width * cols + card_gap * (cols - 1))) // 2
        start_y = 100
        
        for i, pet in enumerate(self.all_pets):
            row = i // cols
            col = i % cols
            
            card_rect = pygame.Rect(
                start_x + col * (card_width + card_gap),
                start_y + row * (card_height + card_gap),
                card_width,
                card_height
            )
            
            if i == self.selected_index:
                pygame.draw.rect(self.screen, YELLOW, card_rect, border_radius=10)
                pygame.draw.rect(self.screen, ORANGE, card_rect, 4, border_radius=10)
            else:
                pygame.draw.rect(self.screen, LIGHT_GRAY, card_rect, border_radius=10)
                pygame.draw.rect(self.screen, GRAY, card_rect, 2, border_radius=10)
            
            pet_display_rect = pygame.Rect(
                card_rect.x + 40,
                card_rect.y + 15,
                100,
                80
            )
            
            from config import SKILL_TYPES
            pet_color = SKILL_TYPES.get(pet.pet_type, (GRAY, ''))[0]
            pygame.draw.ellipse(self.screen, pet_color, pet_display_rect)
            pygame.draw.ellipse(self.screen, BLACK, pet_display_rect, 2)
            
            name = self.font_medium.render(pet.get_display_name(), True, BLACK)
            name_rect = name.get_rect(midtop=(card_rect.centerx, pet_display_rect.bottom + 10))
            self.screen.blit(name, name_rect)
            
            level_text = self.font_small.render(f'Lv.{pet.level}', True, BLACK)
            level_rect = level_text.get_rect(midtop=(card_rect.centerx, name_rect.bottom + 5))
            self.screen.blit(level_text, level_rect)
            
            type_color = SKILL_TYPES.get(pet.pet_type, (GRAY, '未知'))
            type_text = self.font_small.render(type_color[1], True, type_color[0])
            type_rect = type_text.get_rect(midtop=(card_rect.centerx, level_rect.bottom + 5))
            self.screen.blit(type_text, type_rect)
        
        if self.selected_index < len(self.all_pets):
            self._render_detail_panel()
    
    def _render_detail_panel(self):
        pet = self.all_pets[self.selected_index]
        
        panel_rect = pygame.Rect(self.width // 2 - 300, self.height - 200, 600, 180)
        pygame.draw.rect(self.screen, WHITE, panel_rect, border_radius=10)
        pygame.draw.rect(self.screen, ORANGE, panel_rect, 3, border_radius=10)
        
        stats = [
            ('HP', pet.stats.max_hp),
            ('攻击', pet.stats.attack),
            ('防御', pet.stats.defense),
            ('特攻', pet.stats.sp_attack),
            ('特防', pet.stats.sp_defense),
            ('速度', pet.stats.speed)
        ]
        
        for i, (name, value) in enumerate(stats):
            col = i % 3
            row = i // 3
            
            x = panel_rect.x + 30 + col * 200
            y = panel_rect.y + 30 + row * 50
            
            stat_text = self.font_small.render(f'{name}: {value}', True, BLACK)
            self.screen.blit(stat_text, (x, y))
        
        affection_text = self.font_small.render(f'亲密度: {pet.affection}/255', True, RED)
        self.screen.blit(affection_text, (panel_rect.x + 30, panel_rect.y + 130))
        
        if pet.learned_skills:
            skills_text = ', '.join([
                self.db.get_skill(ls.skill_id)['name'] 
                if self.db.get_skill(ls.skill_id) else '未知'
                for ls in pet.learned_skills
            ])
            skill_label = self.font_small.render(f'技能: {skills_text}', True, BLUE)
            self.screen.blit(skill_label, (panel_rect.x + 200, panel_rect.y + 130))
    
    def handle_click(self, pos: tuple) -> bool:
        if self.back_button.collidepoint(pos):
            return True
        
        card_width = 180
        card_height = 200
        card_gap = 20
        cols = 4
        
        start_x = (self.width - (card_width * cols + card_gap * (cols - 1))) // 2
        start_y = 100
        
        for i, _ in enumerate(self.all_pets):
            row = i // cols
            col = i % cols
            
            card_rect = pygame.Rect(
                start_x + col * (card_width + card_gap),
                start_y + row * (card_height + card_gap),
                card_width,
                card_height
            )
            
            if card_rect.collidepoint(pos):
                self.selected_index = i
                return False
        
        return False


class Game:
    def __init__(self):
        pygame.init()
        
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption('宠物蛋孵化与对战游戏')
        
        self.clock = pygame.time.Clock()
        self.running = True
        
        self.current_scene = GameScene.MAIN
        
        self.main_menu = MainMenu(self.screen)
        self.incubation_scene = IncubationScene(self.screen)
        self.battle_scene = BattleScene(self.screen)
        self.affection_scene = AffectionScene(self.screen)
        self.pokedex_scene = PokedexScene(self.screen)
        
        self.incubation_scene.load_state()
        self._setup_signals()
    
    def _setup_signals(self):
        signals = GameSignals()
        
        def on_incubation_complete(pet_id):
            pet = Pet.load_from_db(pet_id)
            if pet:
                self.main_menu.set_current_pet(pet)
                self.current_scene = GameScene.MAIN
        
        signals.incubation_complete.connect(on_incubation_complete)
        
        def on_battle_complete(victory, pet):
            self.main_menu.set_current_pet(pet)
            self.current_scene = GameScene.MAIN
        
        self.battle_scene.on_battle_end = on_battle_complete
    
    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            
            self._handle_events()
            self._update(dt)
            self._render()
            
            pygame.display.flip()
        
        pygame.quit()
        sys.exit()
    
    def _handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            
            elif self.current_scene == GameScene.INCUBATION:
                from incubation import INCUBATION_TIMER_EVENT, CRACK_ANIMATION_EVENT
                if event.type == INCUBATION_TIMER_EVENT or event.type == CRACK_ANIMATION_EVENT:
                    self.incubation_scene.handle_event(event)
            
            elif self.current_scene == GameScene.BATTLE:
                from battle import BATTLE_LOG_EVENT
                if event.type == BATTLE_LOG_EVENT:
                    self.battle_scene.handle_event(event)
            
            elif event.type == pygame.MOUSEBUTTONDOWN:
                pos = pygame.mouse.get_pos()
                self._handle_click(pos)
            
            elif event.type == pygame.KEYDOWN:
                if self.current_scene == GameScene.BATTLE:
                    self.battle_scene.handle_key(event.key)
                
                if event.key == pygame.K_ESCAPE:
                    if self.current_scene != GameScene.MAIN:
                        self.current_scene = GameScene.MAIN
    
    def _handle_click(self, pos: tuple):
        if self.current_scene == GameScene.MAIN:
            result = self.main_menu.handle_click(pos)
            if result:
                self._switch_scene(result)
        
        elif self.current_scene == GameScene.INCUBATION:
            if pos[0] < 120 and pos[1] < 60:
                self.current_scene = GameScene.MAIN
            else:
                self.incubation_scene.handle_click(pos)
        
        elif self.current_scene == GameScene.BATTLE:
            if pos[0] < 120 and pos[1] < 60:
                self.current_scene = GameScene.MAIN
            else:
                self.battle_scene.handle_click(pos)
        
        elif self.current_scene == GameScene.AFFECTION:
            if pos[0] < 120 and pos[1] < 60:
                self.current_scene = GameScene.MAIN
            else:
                self.affection_scene.handle_click(pos)
        
        elif self.current_scene == GameScene.POKEDEX:
            if self.pokedex_scene.handle_click(pos):
                self.current_scene = GameScene.MAIN
    
    def _switch_scene(self, scene: GameScene):
        self.current_scene = scene
        
        if scene == GameScene.BATTLE:
            pet = self.main_menu.get_current_pet()
            if pet:
                pet.heal()
                self.battle_scene.start_battle(pet)
        
        elif scene == GameScene.AFFECTION:
            pet = self.main_menu.get_current_pet()
            if pet:
                self.affection_scene.set_pet(pet)
    
    def _update(self, dt: float):
        if self.current_scene == GameScene.INCUBATION:
            self.incubation_scene.update(dt)
        
        elif self.current_scene == GameScene.BATTLE:
            self.battle_scene.update(dt)
        
        elif self.current_scene == GameScene.AFFECTION:
            self.affection_scene.update(dt)
    
    def _render(self):
        self.screen.fill(WHITE)
        
        if self.current_scene == GameScene.MAIN:
            self.main_menu.render()
        
        elif self.current_scene == GameScene.INCUBATION:
            self.incubation_scene.render()
            self._render_back_button()
        
        elif self.current_scene == GameScene.BATTLE:
            self.battle_scene.render()
            self._render_back_button()
        
        elif self.current_scene == GameScene.AFFECTION:
            self.affection_scene.render()
            self._render_back_button()
        
        elif self.current_scene == GameScene.POKEDEX:
            self.pokedex_scene.render()
    
    def _render_back_button(self):
        back_rect = pygame.Rect(20, 20, 100, 50)
        pygame.draw.rect(self.screen, ORANGE, back_rect, border_radius=10)
        
        font = pygame.font.Font(None, 32)
        text = font.render('返回', True, WHITE)
        text_rect = text.get_rect(center=back_rect.center)
        self.screen.blit(text, text_rect)


def main():
    game = Game()
    game.run()


if __name__ == '__main__':
    main()
