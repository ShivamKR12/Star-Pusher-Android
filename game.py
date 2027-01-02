import os
import sys
import copy
import json
import pygame
from pygame.locals import *

from settings import (
    FPS, TILEWIDTH, TILEHEIGHT, TILEFLOORHEIGHT,
    BGCOLOR, WHITE, UP, DOWN, LEFT, RIGHT,
    resource_path, get_save_path
)
from level_loader import read_levels_file, decorate_map, is_wall_tile
from ui import draw_btn
from android_lifecycle import LifecycleManager, is_back_event, is_edge_touch, open_url

class Game:
    def __init__(self):
        # Allow SDL2 to rotate freely across portrait & landscape even when using SCALED
        os.environ['SDL_ORIENTATIONS'] = 'LandscapeLeft LandscapeRight Portrait PortraitUpsideDown'
        pygame.init()
        self.clock = pygame.time.Clock()
        
        info = pygame.display.Info()
        init_w = info.current_w if info.current_w > 0 else 540
        init_h = info.current_h if info.current_h > 0 else 1080
        self.screen = pygame.display.set_mode((init_w, init_h), pygame.SCALED | pygame.FULLSCREEN | pygame.RESIZABLE)
        self.width, self.height = self.screen.get_size()
        self._pending_resize = None
        self._pending_resize_at = 0
        self._last_window_orient = (self.height > self.width)
            
        # Fonts
        self.font = pygame.font.Font(None, 34)
        self.large_font = pygame.font.Font(None, 56)  
        self.load_assets()
        
        self.levels = read_levels_file(resource_path('starPusherLevels.txt'))
        self.current_level_index = 0
        
        # State tracking
        self.state = 'START_SCREEN'
        self.menu_open = False
        
        # Touch controls tracking state — strictly mutually exclusive ('swipe' or 'dpad')
        self.swipe_threshold = 0.05  
        self.finger_start_pos = None  
        self.finger_id = None
        self.ignore_swipe = False  
        self.control_mode = 'swipe'
        self.sound_enabled = True
        self._pressed_pos = None
        self.sounds = {}
        self._load_audio()
        
        # Virtual UI Buttons mapping state
        self.ui_buttons = {}
        self.dir_buttons = {}
        
        self.load_progress()
        self.lifecycle = LifecycleManager(
            has_audio=True,
            on_pause=self._on_lifecycle_pause,
            on_volume_scale=lambda _s: self._apply_audio(),
            on_low_memory=lambda: setattr(self, '_cached_scaled_map', None),
        )
        self._apply_audio()
        if 'bgm' in self.sounds:
            try:
                self.sounds['bgm'].play(-1)
            except Exception:
                pass

    def _load_audio(self):
        for name, fn in (('click', 'click.ogg'), ('push', 'push.wav'), ('star', 'star.ogg'), ('win', 'win.wav'), ('bgm', 'bgm.ogg')):
            try:
                self.sounds[name] = pygame.mixer.Sound(resource_path(f'audio/{fn}'))
            except Exception:
                pass

    def _apply_audio(self):
        base = 1.0 if self.sound_enabled else 0.0
        duck = self.lifecycle.volume_scale if hasattr(self, 'lifecycle') else 1.0
        for name, snd in self.sounds.items():
            try:
                snd.set_volume(max(0.0, min(1.0, base * duck * (0.26 if name == 'bgm' else 0.85))))
            except Exception:
                pass

    def _play_sfx(self, name):
        snd = self.sounds.get(name)
        if snd and self.sound_enabled:
            try:
                snd.play()
            except Exception:
                pass

    def _on_lifecycle_pause(self):
        self.finger_id = None
        self.finger_start_pos = None
        self.ignore_swipe = False
        self._pressed_pos = None
        self.save_progress()

    def load_assets(self):
        def safe_load(path, size=(TILEWIDTH, TILEHEIGHT), color=(200, 200, 200)):
            try:
                return pygame.image.load(resource_path(path)).convert_alpha()
            except Exception:
                surf = pygame.Surface(size)
                surf.fill(color)
                return surf

        self.images = {
            'uncovered goal': safe_load('RedSelector.png', color=(255, 0, 0)),
            'covered goal': safe_load('Selector.png', color=(0, 255, 0)),
            'star': safe_load('Star.png', color=(255, 255, 0)),
            'corner': safe_load('Wall_Block_Tall.png', color=(139, 69, 19)),
            'wall': safe_load('Wood_Block_Tall.png', color=(205, 133, 63)),
            'inside floor': safe_load('Plain_Block.png', color=(220, 220, 220)),
            'outside floor': safe_load('Grass_Block.png', color=(34, 139, 34)),
            'title': safe_load('star_title.png', (300, 150), (0, 170, 255)),
            'solved': safe_load('star_solved.png', (200, 100), (0, 0, 0)),
            'princess': safe_load('princess.png', color=(255, 192, 203)),
            'boy': safe_load('boy.png', color=(30, 144, 255)),
            'catgirl': safe_load('catgirl.png', color=(218, 112, 214)),
            'horngirl': safe_load('horngirl.png', color=(255, 69, 0)),
            'pinkgirl': safe_load('pinkgirl.png', color=(255, 105, 180)),
            'rock': safe_load('Rock.png', color=(128, 128, 128)),
            'short tree': safe_load('Tree_Short.png', color=(0, 100, 0)),
            'tall tree': safe_load('Tree_Tall.png', color=(0, 128, 0)),
            'ugly tree': safe_load('Tree_Ugly.png', color=(85, 107, 47))
        }

        self.tile_mapping = {
            'x': self.images['corner'],
            '#': self.images['wall'],
            'o': self.images['inside floor'],
            ' ': self.images['outside floor']
        }
        self.outside_deco_mapping = {
            '1': self.images['rock'],
            '2': self.images['short tree'],
            '3': self.images['tall tree'],
            '4': self.images['ugly tree']
        }

        self.player_images = [
            self.images['princess'], self.images['boy'], 
            self.images['catgirl'], self.images['horngirl'], self.images['pinkgirl']
        ]
        self.player_names = ['PRINCESS', 'BOY', 'CATGIRL', 'HORNGIRL', 'PINKGIRL']
        self.current_image_idx = 0
        self._social_icons = {}
        for _k in ('itch', 'github'):
            try:
                self._social_icons[_k] = pygame.image.load(resource_path(f'social/{_k}.png')).convert_alpha()
            except Exception:
                pass

    def load_progress(self):
        save_path = get_save_path()
        try:
            if os.path.exists(save_path):
                with open(save_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                self.current_level_index = data.get('level_index', 0)
                self.current_image_idx = int(data.get('char_index', 0)) % len(self.player_images)
                self.sound_enabled = bool(data.get('sound_enabled', True))
                if data.get('control_mode') in ('swipe', 'dpad'):
                    self.control_mode = data['control_mode']
                elif 'swipe_enabled' in data:
                    self.control_mode = 'swipe' if data['swipe_enabled'] else 'dpad'
                else:
                    self.control_mode = 'swipe'
                
                saved_game_state = data.get('game_state', None)
                self.load_level(saved_game_state)
            else:
                self.load_level()
        except Exception:
            self.load_level()

    def save_progress(self):
        save_path = get_save_path()
        data = {
            'level_index': self.current_level_index,
            'char_index': self.current_image_idx,
            'control_mode': self.control_mode,
            'sound_enabled': self.sound_enabled,
            'game_state': self.game_state
        }
        try:
            with open(save_path, 'w', encoding='utf-8') as f:
                json.dump(data, f)
        except Exception as e:
            print(f"Error saving progress: {e}")

    def load_level(self, saved_state=None):
        self.level_obj = self.levels[self.current_level_index]
        self.map_obj = decorate_map(
            self.level_obj['mapObj'], 
            self.level_obj['startState']['player'],
            list(self.outside_deco_mapping.keys())
        )
        
        if saved_state:
            self.game_state = saved_state
            self.game_state['player'] = tuple(self.game_state['player'])
            self.game_state['stars'] = [tuple(s) for s in self.game_state['stars']]
        else:
            self.game_state = copy.deepcopy(self.level_obj['startState'])
            
        self.map_needs_redraw = True
        self.menu_open = False

    def run(self):
        while True:
            res = self.lifecycle.wait_if_paused(self.screen, self.clock)
            if res == 'quit':
                self.terminate()
            self.handle_events()
            self.update()
            self.draw()
            self.clock.tick(FPS)

    def handle_events(self):
        for event in pygame.event.get():
            if self.lifecycle.handle_event(event):
                continue
            if event.type == QUIT:
                self.terminate()
            if is_back_event(event):
                if self.state == 'SETTINGS':
                    self.state = 'START_SCREEN'
                elif self.state == 'PLAYING':
                    if self.menu_open:
                        self.menu_open = False
                    else:
                        self.state = 'START_SCREEN'
                else:
                    self.terminate()
                continue
                
            elif event.type in (VIDEORESIZE, getattr(pygame, 'WINDOWSIZECHANGED', -1), getattr(pygame, 'WINDOWRESIZED', -1)):
                # Debounce resize so we re-bind the display surface ONLY after Android
                # finishes surfaceChanged() — avoids both mid-rotation races and EGL_BAD_ACCESS.
                ew = getattr(event, 'w', 0) or getattr(event, 'x', 0)
                eh = getattr(event, 'h', 0) or getattr(event, 'y', 0)
                if ew > 0 and eh > 0:
                    self._pending_resize = (ew, eh)
                    self._pending_resize_at = pygame.time.get_ticks() + 200

            elif event.type == FINGERDOWN:
                # Ignore Android bottom nav-bar / top status-bar gesture zones
                if is_edge_touch(event, bottom_margin=0.09, top_margin=0.03):
                    self.ignore_swipe = True
                    continue
                if self.finger_id is None:
                    self.finger_id = event.finger_id
                    self.finger_start_pos = (event.x, event.y)
                    self.ignore_swipe = False
                
                px_x = int(event.x * self.width)
                px_y = int(event.y * self.height)
                self._pressed_pos = (px_x, px_y)
                
                if self.check_ui_clicks((px_x, px_y)):
                    self.ignore_swipe = True
                    return

                if self.state == 'LEVEL_COMPLETE':
                    self.advance_level('solved')
                    self.state = 'PLAYING'
                    return

            elif event.type == FINGERMOTION:
                if self.control_mode == 'swipe' and self.state == 'PLAYING' and not self.ignore_swipe and not self.menu_open:
                    if self.finger_id == event.finger_id and self.finger_start_pos:
                        start_x, start_y = self.finger_start_pos
                        dx = event.x - start_x
                        dy = event.y - start_y
                        
                        if abs(dx) > self.swipe_threshold or abs(dy) > self.swipe_threshold:
                            if abs(dx) > abs(dy):
                                direction = RIGHT if dx > 0 else LEFT
                            else:
                                direction = DOWN if dy > 0 else UP
                                
                            self.move_player(direction)
                            self.finger_start_pos = (event.x, event.y)

            elif event.type == FINGERUP:
                if self.finger_id == event.finger_id:
                    self.finger_id = None
                    self.finger_start_pos = None
                    self.ignore_swipe = False
                    self._pressed_pos = None

    def check_ui_clicks(self, pos):
        for label, rect in self.ui_buttons.items():
            if rect.collidepoint(pos):
                self._play_sfx('click')
                if label == "PLAY":
                    self.state = 'PLAYING'
                elif label == "SETTINGS":
                    self.state = 'SETTINGS'
                elif label == "BACK":
                    self.state = 'START_SCREEN'
                elif label == "MAIN MENU":
                    self.menu_open = False
                    self.state = 'START_SCREEN'
                elif label == "MENU": 
                    self.menu_open = not self.menu_open
                elif label == "RESET": 
                    self.load_level()
                    self.save_progress()
                elif label == "RESET ALL":
                    self.current_level_index = 0
                    self.load_level()
                    self.save_progress()
                elif label == "PREV": 
                    self.advance_level('back')
                elif label == "NEXT": 
                    self.advance_level('next')
                elif label == "QUIT": 
                    self.terminate()
                elif label == "__ITCH__":
                    open_url('https://shivamkr12.itch.io/')
                elif label == "__GITHUB__":
                    open_url('https://github.com/ShivamKR12/Star-Pusher-Android')
                elif label in ("CONTROLS: SWIPE", "CONTROLS: D-PAD", "MODE: SWIPE", "MODE: D-PAD"):
                    self.control_mode = 'dpad' if self.control_mode == 'swipe' else 'swipe'
                    self.save_progress()
                elif label in ("SOUND: ON", "SOUND: OFF"):
                    self.sound_enabled = not self.sound_enabled
                    self._apply_audio()
                    self.save_progress()
                elif label in ("CHANGE CHAR", "NEXT CHARACTER"):
                    self.current_image_idx = (self.current_image_idx + 1) % len(self.player_images)
                    self.map_needs_redraw = True
                    self.save_progress()
                return True
                
        if not self.menu_open and self.control_mode == 'dpad':
            for label, rect in self.dir_buttons.items():
                if rect.collidepoint(pos):
                    if label == '^': self.move_player(UP)
                    elif label == 'v': self.move_player(DOWN)
                    elif label == '<': self.move_player(LEFT)
                    elif label == '>': self.move_player(RIGHT)
                    return True
                
        return False

    def move_player(self, direction):
        player_x, player_y = self.game_state['player']
        stars = self.game_state['stars']

        x_offset, y_offset = 0, 0
        if direction == UP:    y_offset = -1
        elif direction == DOWN:  y_offset = 1
        elif direction == LEFT:  x_offset = -1
        elif direction == RIGHT: x_offset = 1

        if self.is_wall(player_x + x_offset, player_y + y_offset):
            return

        if (player_x + x_offset, player_y + y_offset) in stars:
            next_star_x = player_x + (x_offset * 2)
            next_star_y = player_y + (y_offset * 2)
            if not self.is_blocked(next_star_x, next_star_y):
                idx = stars.index((player_x + x_offset, player_y + y_offset))
                stars[idx] = (next_star_x, next_star_y)
                if (next_star_x, next_star_y) in self.level_obj['goals']:
                    self._play_sfx('star')
                else:
                    self._play_sfx('push')
            else:
                return

        self.game_state['player'] = (player_x + x_offset, player_y + y_offset)
        self.game_state['stepCounter'] += 1
        self.map_needs_redraw = True
        
        self.save_progress()

    def update(self):
        if self.state == 'PLAYING' and self.is_level_finished():
            self._play_sfx('win')
            self.state = 'LEVEL_COMPLETE'

    def _safe_smoothscale(self, surf, size):
        w, h = max(1, int(size[0])), max(1, int(size[1]))
        try:
            return pygame.transform.smoothscale(surf, (w, h))
        except Exception:
            return pygame.transform.scale(surf, (w, h))

    def _apply_pending_resize(self):
        if self._pending_resize is None:
            return
        if pygame.time.get_ticks() < self._pending_resize_at:
            return
        new_w, new_h = self._pending_resize
        self._pending_resize = None
        if new_w <= 0 or new_h <= 0:
            return
        if (new_w, new_h) != (self.width, self.height):
            try:
                self.screen = pygame.display.set_mode((new_w, new_h), pygame.SCALED | pygame.FULLSCREEN | pygame.RESIZABLE)
                self.width, self.height = self.screen.get_size()
            except Exception as e:
                print(f"[RESIZE] set_mode({new_w}, {new_h}) failed: {e}")
                return
            self.map_needs_redraw = True
            self._cached_scaled_map = None
            self._cached_menu_title_size = None
            self._cached_menu_char_key = None
            self._cached_set_title_sz = None
            self._cached_menu_btn_font_sz = None
            self._last_window_orient = (self.height > self.width)

    def draw(self):
        self._apply_pending_resize()
        # Keep dims synced if OS updated backing size directly
        cur_w, cur_h = self.screen.get_size()
        if cur_w > 0 and cur_h > 0 and (cur_w != self.width or cur_h != self.height):
            self.width, self.height = cur_w, cur_h
            self._cached_scaled_map = None
            self._cached_menu_title_size = None
            self._cached_menu_char_key = None

        self.screen.fill(BGCOLOR)
        self.ui_buttons.clear()
        self.dir_buttons.clear()

        if self.state == 'SETTINGS':
            is_portrait = self.height > self.width
            cx = self.width // 2
            title_sz = max(56, int(min(self.width, self.height) * (0.082 if is_portrait else 0.088)))
            if getattr(self, '_cached_set_title_sz', None) != title_sz:
                self._cached_set_title = pygame.font.Font(None, title_sz).render("SETTINGS", True, WHITE)
                self._cached_set_title_sz = title_sz
            title_y = int(self.height * (0.12 if is_portrait else 0.11))
            self.screen.blit(self._cached_set_title, self._cached_set_title.get_rect(center=(cx, title_y)))

            btn_w = int(self.width * (0.68 if is_portrait else 0.44))
            btn_h = max(84, int(self.height * (0.064 if is_portrait else 0.105)))
            btn_font_sz = max(40, int(min(self.width, self.height) * (0.048 if is_portrait else 0.046)))
            if getattr(self, '_cached_menu_btn_font_sz', None) != btn_font_sz:
                self._cached_menu_btn_font = pygame.font.Font(None, btn_font_sz)
                self._cached_menu_btn_font_sz = btn_font_sz

            # Live character preview pedestal inside Settings so NEXT CHARACTER is immediately visible!
            orig_char = self.player_images[self.current_image_idx % len(self.player_images)]
            char_name = self.player_names[self.current_image_idx % len(self.player_names)]
            target_ch = max(48, int(self.height * (0.14 if is_portrait else 0.24)))
            c_scale = target_ch / max(1, orig_char.get_height())
            char_size = (max(1, int(orig_char.get_width() * c_scale)), max(1, int(orig_char.get_height() * c_scale)))
            char_key = (self.current_image_idx, char_size)
            if getattr(self, '_cached_menu_char_key', None) != char_key:
                self._cached_menu_char = self._safe_smoothscale(orig_char, char_size)
                self._cached_menu_char_key = char_key

            if is_portrait:
                preview_cy = int(self.height * 0.27)
                card_w, card_h = max(char_size[0] + 120, int(self.width * 0.44)), char_size[1] + 96
                card = pygame.Rect(0, 0, card_w, card_h)
                card.center = (cx, preview_cy)
                pygame.draw.rect(self.screen, (10, 92, 165), card, 0, 18)
                pygame.draw.rect(self.screen, WHITE, card, 3, 18)
                self.screen.blit(self._cached_menu_char, self._cached_menu_char.get_rect(center=(cx, preview_cy - 18)))
                nm_surf = self.font.render(char_name, True, WHITE)
                self.screen.blit(nm_surf, nm_surf.get_rect(center=(cx, card.bottom - 30)))

                gap = int(btn_h * 1.18)
                y0 = int(self.height * 0.44)
                ctrl_lbl = "CONTROLS: SWIPE" if self.control_mode == 'swipe' else "CONTROLS: D-PAD"
                snd_lbl = f"SOUND: {'ON' if self.sound_enabled else 'OFF'}"
                draw_btn(self.screen, "NEXT CHARACTER", cx, y0, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
                draw_btn(self.screen, ctrl_lbl, cx, y0 + gap, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
                draw_btn(self.screen, snd_lbl, cx, y0 + gap * 2, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
                draw_btn(self.screen, "RESET ALL", cx, y0 + gap * 3, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
                draw_btn(self.screen, "BACK", cx, y0 + gap * 4, int(btn_w * 0.72), btn_h, self.ui_buttons, self._cached_menu_btn_font)
            else:
                # Landscape: character preview card on the left, buttons stacked on the right
                left_cx = int(self.width * 0.28)
                right_cx = int(self.width * 0.67)
                preview_cy = int(self.height * 0.54)
                card_w, card_h = max(char_size[0] + 130, int(self.width * 0.25)), char_size[1] + 104
                card = pygame.Rect(0, 0, card_w, card_h)
                card.center = (left_cx, preview_cy)
                pygame.draw.rect(self.screen, (22, 112, 184), card.move(0, 5), 0, 18)
                pygame.draw.rect(self.screen, (248, 253, 255), card, 0, 18)
                pygame.draw.rect(self.screen, (32, 128, 204), card, 3, 18)
                self.screen.blit(self._cached_menu_char, self._cached_menu_char.get_rect(center=(left_cx, preview_cy - 20)))
                nm_surf = self.font.render(char_name, True, (22, 74, 122))
                self.screen.blit(nm_surf, nm_surf.get_rect(center=(left_cx, card.bottom - 32)))

                gap = int(btn_h * 1.18)
                y0 = int(self.height * 0.25)
                ctrl_lbl = "CONTROLS: SWIPE" if self.control_mode == 'swipe' else "CONTROLS: D-PAD"
                snd_lbl = f"SOUND: {'ON' if self.sound_enabled else 'OFF'}"
                draw_btn(self.screen, "NEXT CHARACTER", right_cx, y0, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
                draw_btn(self.screen, ctrl_lbl, right_cx, y0 + gap, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
                draw_btn(self.screen, snd_lbl, right_cx, y0 + gap * 2, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
                draw_btn(self.screen, "RESET ALL", right_cx, y0 + gap * 3, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
                draw_btn(self.screen, "BACK", right_cx, y0 + gap * 4, int(btn_w * 0.72), btn_h, self.ui_buttons, self._cached_menu_btn_font)

            pygame.display.flip()
            return

        if self.state == 'START_SCREEN':
            is_portrait = self.height > self.width
            cx = self.width // 2

            # Scaled title image (bold & legible on mobile in both portrait and landscape)
            raw_title = self.images['title']
            max_tw = int(self.width * (0.86 if is_portrait else 0.50))
            max_th = int(self.height * (0.28 if is_portrait else 0.36))
            t_scale = min(max_tw / max(1, raw_title.get_width()), max_th / max(1, raw_title.get_height()))
            title_size = (max(1, int(raw_title.get_width() * t_scale)), max(1, int(raw_title.get_height() * t_scale)))
            if getattr(self, '_cached_menu_title_size', None) != title_size:
                self._cached_menu_title = self._safe_smoothscale(raw_title, title_size)
                self._cached_menu_title_size = title_size
            title_y = int(self.height * (0.28 if is_portrait else 0.27))
            title_rect = self._cached_menu_title.get_rect(center=(cx, title_y))
            self.screen.blit(self._cached_menu_title, title_rect)

            # Large easy-to-tap PLAY / SETTINGS / QUIT buttons (character preview moved to Settings)
            btn_w = int(self.width * (0.64 if is_portrait else 0.36))
            btn_h = max(92, int(self.height * (0.072 if is_portrait else 0.11)))
            btn_font_sz = max(46, int(min(self.width, self.height) * (0.055 if is_portrait else 0.052)))
            if getattr(self, '_cached_menu_btn_font_sz', None) != btn_font_sz:
                self._cached_menu_btn_font = pygame.font.Font(None, btn_font_sz)
                self._cached_menu_btn_font_sz = btn_font_sz
            gap = int(btn_h * 1.28)
            btn1_y = int(self.height * (0.52 if is_portrait else 0.56))

            draw_btn(self.screen, 'PLAY', cx, btn1_y, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
            draw_btn(self.screen, 'SETTINGS', cx, btn1_y + gap, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)
            draw_btn(self.screen, 'QUIT', cx, btn1_y + gap * 2, btn_w, btn_h, self.ui_buttons, self._cached_menu_btn_font)

            _sz = max(72, int(min(self.width, self.height) * (0.115 if is_portrait else 0.125)))
            if is_portrait:
                _sy = min(self.height - _sz - 40, btn1_y + gap * 2 + btn_h // 2 + int(_sz * 0.92))
                for _k, _dx, _key in (('itch', -int(_sz * 0.85), '__ITCH__'), ('github', int(_sz * 0.85), '__GITHUB__')):
                    if _k in self._social_icons:
                        _s = pygame.transform.scale(self._social_icons[_k], (_sz, _sz))
                        _r = _s.get_rect(center=(cx + _dx, _sy))
                        self.screen.blit(_s, _r)
                        self.ui_buttons[_key] = _r.inflate(16, 16)
            else:
                if 'itch' in self._social_icons:
                    _s = pygame.transform.scale(self._social_icons['itch'], (_sz, _sz))
                    _r = _s.get_rect(bottomleft=(56, self.height - 46))
                    self.screen.blit(_s, _r)
                    self.ui_buttons['__ITCH__'] = _r.inflate(16, 16)
                if 'github' in self._social_icons:
                    _s = pygame.transform.scale(self._social_icons['github'], (_sz, _sz))
                    _r = _s.get_rect(bottomright=(self.width - 56, self.height - 46))
                    self.screen.blit(_s, _r)
                    self.ui_buttons['__GITHUB__'] = _r.inflate(16, 16)

            pygame.display.flip()
            return

        if self.map_needs_redraw or not hasattr(self, 'map_surf'):
            self.map_surf = self.render_map_surface()
            self.map_needs_redraw = False
            self._cached_scaled_map = None

        is_portrait = self.height > self.width

        if is_portrait:
            avail_w = self.width
            if self.control_mode == 'swipe':
                avail_h = int(self.height * 0.72)
                map_center = (self.width // 2, int(self.height * 0.54))
            else:
                avail_h = int(self.height * 0.52)
                map_center = (self.width // 2, int(self.height * 0.35))
        else:
            if self.control_mode == 'swipe':
                avail_w = max(200, self.width - 260)
                avail_h = self.height - 40
                map_center = (230 + (self.width - 230) // 2, self.height // 2)
            else:
                avail_w = max(200, int(self.width * 0.52))
                avail_h = self.height - 40
                map_center = (self.width // 2, self.height // 2)
        
        map_cache_key = (self.width, self.height, is_portrait, self.control_mode)
        if self.map_needs_redraw or not hasattr(self, '_cached_scaled_map') or self._cached_scaled_map is None or getattr(self, '_map_cache_key', None) != map_cache_key:
            map_w, map_h = self.map_surf.get_size()
            scale = min(avail_w / map_w, avail_h / map_h)
            new_w = max(1, int(map_w * scale))
            new_h = max(1, int(map_h * scale))
            self._cached_scaled_map = pygame.transform.smoothscale(self.map_surf, (new_w, new_h)).convert()
            self._map_cache_key = map_cache_key

        scaled_map = self._cached_scaled_map
        map_rect = scaled_map.get_rect(center=map_center)
        self.screen.blit(scaled_map, map_rect)

        self.draw_ui(is_portrait)

        if self.state == 'LEVEL_COMPLETE':
            solved_rect = self.images['solved'].get_rect()
            solved_rect.center = map_center
            self.screen.blit(self.images['solved'], solved_rect)
            
            hint_surf = self.font.render("Tap screen to continue", True, WHITE)
            hint_rect = hint_surf.get_rect(center=(map_center[0], map_center[1] + (solved_rect.height // 2) + 20))
            self.screen.blit(hint_surf, hint_rect)

        pygame.display.flip()

    def draw_ui(self, is_portrait):
        # MENU Button (safe cutout margin on edge-to-edge screens)
        btn_w, btn_h = 180, 100
        menu_x = 125 if not is_portrait else 115
        menu_y = 140 if is_portrait else 95
        draw_btn(self.screen, 'MENU', menu_x, menu_y, btn_w, btn_h, self.ui_buttons, self.font)

        # Top Bar Info (render as separate lines; pygame.font.render does not interpret '\n')
        level_str = f"Level {self.current_level_index + 1}/{len(self.levels)}"
        steps_str = f"Steps: {self.game_state['stepCounter']}"
        if is_portrait:
            hud_surf = self.large_font.render(f"{level_str}  |  {steps_str}", True, WHITE)
            self.screen.blit(hud_surf, (230, menu_y - 22))
        else:
            lvl_surf = self.font.render(level_str, True, WHITE)
            stp_surf = self.font.render(steps_str, True, WHITE)
            if not self.menu_open:
                self.screen.blit(lvl_surf, (menu_x - btn_w // 2, menu_y + btn_h // 2 + 24))
                self.screen.blit(stp_surf, (menu_x - btn_w // 2, menu_y + btn_h // 2 + 64))
            else:
                self.screen.blit(lvl_surf, (menu_x + btn_w // 2 + 20, menu_y - 36))
                self.screen.blit(stp_surf, (menu_x + btn_w // 2 + 20, menu_y + 4))

        # Dropdown Menu Items
        if self.menu_open:
            dd_w, dd_h = 200, 85
            mode_opt = "MODE: SWIPE" if self.control_mode == 'swipe' else "MODE: D-PAD"
            options = ['RESET', 'PREV', 'NEXT', mode_opt, 'MAIN MENU', 'QUIT']
            
            for i, option in enumerate(options):
                opt_y = menu_y + btn_h + 20 + (i * (dd_h + 30))
                draw_btn(self.screen, option, menu_x + 90, opt_y, dd_w, dd_h, self.ui_buttons, self.font)
                
        # Directional D-Pad — strictly hidden in 'swipe' mode so controls never conflict!
        if self.control_mode == 'dpad':
            def _is_p(cx, cy, w, h):
                if not self._pressed_pos:
                    return False
                r = pygame.Rect(0, 0, w, h)
                r.center = (cx, cy)
                return r.collidepoint(self._pressed_pos)

            if is_portrait:
                dpad_size = 140
                dpad_space = 155
                bottom_cy = self.height * 0.76
                dpad_cx = self.width * 0.5
                draw_btn(self.screen, '^', dpad_cx, bottom_cy - dpad_space, dpad_size, dpad_size, self.dir_buttons, self.large_font, pressed=_is_p(dpad_cx, bottom_cy - dpad_space, dpad_size, dpad_size))
                draw_btn(self.screen, 'v', dpad_cx, bottom_cy + dpad_space, dpad_size, dpad_size, self.dir_buttons, self.large_font, pressed=_is_p(dpad_cx, bottom_cy + dpad_space, dpad_size, dpad_size))
                draw_btn(self.screen, '<', dpad_cx - dpad_space, bottom_cy, dpad_size, dpad_size, self.dir_buttons, self.large_font, pressed=_is_p(dpad_cx - dpad_space, bottom_cy, dpad_size, dpad_size))
                draw_btn(self.screen, '>', dpad_cx + dpad_space, bottom_cy, dpad_size, dpad_size, self.dir_buttons, self.large_font, pressed=_is_p(dpad_cx + dpad_space, bottom_cy, dpad_size, dpad_size))
            else:
                dpad_size = 125
                dpad_space = 130
                dpad_cx = min(self.width - dpad_space - dpad_size // 2 - 16, int(self.width * 0.85))
                dpad_cy = self.height // 2
                draw_btn(self.screen, '^', dpad_cx, dpad_cy - dpad_space, dpad_size, dpad_size, self.dir_buttons, self.large_font, pressed=_is_p(dpad_cx, dpad_cy - dpad_space, dpad_size, dpad_size))
                draw_btn(self.screen, 'v', dpad_cx, dpad_cy + dpad_space, dpad_size, dpad_size, self.dir_buttons, self.large_font, pressed=_is_p(dpad_cx, dpad_cy + dpad_space, dpad_size, dpad_size))
                draw_btn(self.screen, '<', dpad_cx - dpad_space, dpad_cy, dpad_size, dpad_size, self.dir_buttons, self.large_font, pressed=_is_p(dpad_cx - dpad_space, dpad_cy, dpad_size, dpad_size))
                draw_btn(self.screen, '>', dpad_cx + dpad_space, dpad_cy, dpad_size, dpad_size, self.dir_buttons, self.large_font, pressed=_is_p(dpad_cx + dpad_space, dpad_cy, dpad_size, dpad_size))

    def render_map_surface(self):
        map_surf_w = len(self.map_obj) * TILEWIDTH
        map_surf_h = (len(self.map_obj[0]) - 1) * TILEFLOORHEIGHT + TILEHEIGHT
        surf = pygame.Surface((map_surf_w, map_surf_h))
        surf.fill(BGCOLOR)

        for x in range(len(self.map_obj)):
            for y in range(len(self.map_obj[x])):
                rect = pygame.Rect((x * TILEWIDTH, y * TILEFLOORHEIGHT, TILEWIDTH, TILEHEIGHT))
                base_tile = self.tile_mapping.get(self.map_obj[x][y], self.tile_mapping[' '])
                
                if self.map_obj[x][y] in self.outside_deco_mapping:
                    base_tile = self.tile_mapping[' ']

                surf.blit(base_tile, rect)

                if self.map_obj[x][y] in self.outside_deco_mapping:
                    surf.blit(self.outside_deco_mapping[self.map_obj[x][y]], rect)
                elif (x, y) in self.game_state['stars']:
                    if (x, y) in self.level_obj['goals']:
                        surf.blit(self.images['covered goal'], rect)
                    surf.blit(self.images['star'], rect)
                elif (x, y) in self.level_obj['goals']:
                    surf.blit(self.images['uncovered goal'], rect)

                if (x, y) == self.game_state['player']:
                    surf.blit(self.player_images[self.current_image_idx], rect)
        return surf

    def advance_level(self, outcome):
        if outcome in ('solved', 'next'):
            self.current_level_index = (self.current_level_index + 1) % len(self.levels)
        elif outcome == 'back':
            self.current_level_index = (self.current_level_index - 1) % len(self.levels)
        self.load_level()
        self.save_progress()

    def is_wall(self, x, y, map_obj=None):
        if map_obj is None:
            map_obj = self.map_obj
        return is_wall_tile(map_obj, x, y)

    def is_blocked(self, x, y):
        if self.is_wall(x, y): return True
        if x < 0 or x >= len(self.map_obj) or y < 0 or y >= len(self.map_obj[x]): return True
        if (x, y) in self.game_state['stars']: return True
        return False

    def is_level_finished(self):
        return all(goal in self.game_state['stars'] for goal in self.level_obj['goals'])

    def terminate(self):
        pygame.quit()
        sys.exit()
