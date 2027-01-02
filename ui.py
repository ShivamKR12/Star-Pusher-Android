import pygame
from settings import WHITE

# Cache of pre-rendered (normal_surf, pressed_surf) bright sunny sky-white buttons
# matching Star-Pusher's #00AAFF sky & bright grass/stone tiles!
_BTN_CACHE = {}
_BTN_CACHE_MAX = 96


def clear_btn_cache():
    _BTN_CACHE.clear()


def _render_btn_pair(label, w, h, font):
    elev = 4
    body_h = max(1, h - elev)

    def _build(pressed):
        surf = pygame.Surface((w, h), pygame.SRCALPHA, 32)
        if not pressed:
            # Soft azure elevation lip + frosted bright white face + crisp sky-blue border
            pygame.draw.rect(surf, (18, 108, 178, 210), (0, elev, w, body_h), border_radius=14)
            face = pygame.Rect(0, 0, w, body_h)
            pygame.draw.rect(surf, (248, 253, 255, 245), face, border_radius=14)
            sheen = pygame.Rect(6, 4, max(1, w - 12), max(3, body_h // 3))
            pygame.draw.rect(surf, (255, 255, 255, 220), sheen, border_radius=10)
            pygame.draw.rect(surf, (32, 128, 204, 245), face.inflate(-2, -2), 3, border_radius=13)
            ty = body_h // 2
        else:
            face = pygame.Rect(0, elev, w, body_h)
            pygame.draw.rect(surf, (214, 238, 255, 248), face, border_radius=14)
            pygame.draw.rect(surf, (24, 110, 186, 255), face.inflate(-2, -2), 3, border_radius=13)
            ty = elev + body_h // 2

        lbl_surf = font.render(label, True, (22, 74, 122))
        lbl_rect = lbl_surf.get_rect(center=(w // 2, ty))
        surf.blit(lbl_surf, lbl_rect)
        try:
            return surf.convert_alpha()
        except Exception:
            return surf

    return (_build(False), _build(True))


def draw_btn(surface, label, cx, cy, w, h, target_dict, font, pressed=False):
    """Draws a cached tactile bright sky-white button and registers its rect in target_dict."""
    w, h = max(1, int(w)), max(1, int(h))
    rect = pygame.Rect(0, 0, w, h)
    rect.center = (int(cx), int(cy))
    target_dict[label] = rect

    key = (label, w, h, id(font), font.get_height())
    pair = _BTN_CACHE.get(key)
    if pair is None:
        if len(_BTN_CACHE) >= _BTN_CACHE_MAX:
            _BTN_CACHE.clear()
        pair = _render_btn_pair(label, w, h, font)
        _BTN_CACHE[key] = pair

    surface.blit(pair[1] if pressed else pair[0], rect.topleft)
