import pygame
from settings import WHITE

# Cache of pre-rendered (normal_surf, pressed_surf) button surfaces.
# Eliminates per-frame SRCALPHA Surface allocation and font.render() calls.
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
            # 3D bottom lip + normal face + glossy top sheen + crisp inner border
            pygame.draw.rect(surf, (14, 18, 24, 230), (0, elev, w, body_h), border_radius=12)
            face = pygame.Rect(0, 0, w, body_h)
            pygame.draw.rect(surf, (38, 48, 60, 228), face, border_radius=12)
            sheen = pygame.Rect(6, 4, max(1, w - 12), max(3, body_h // 3))
            pygame.draw.rect(surf, (92, 114, 138, 95), sheen, border_radius=9)
            pygame.draw.rect(surf, (168, 192, 214, 225), face.inflate(-4, -4), 2, border_radius=10)
            ty = body_h // 2
        else:
            # Sunk pressed state + subtle highlight
            face = pygame.Rect(0, elev, w, body_h)
            pygame.draw.rect(surf, (62, 74, 88, 230), face, border_radius=12)
            pygame.draw.rect(surf, (190, 215, 240, 220), face.inflate(-4, -4), 2, border_radius=10)
            ty = elev + body_h // 2

        lbl_surf = font.render(label, True, WHITE)
        lbl_rect = lbl_surf.get_rect(center=(w // 2, ty))
        surf.blit(lbl_surf, lbl_rect)
        try:
            return surf.convert_alpha()
        except Exception:
            return surf

    return (_build(False), _build(True))


def draw_btn(surface, label, cx, cy, w, h, target_dict, font, pressed=False):
    """Draws a cached tactile rounded button and registers its rect in target_dict."""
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
