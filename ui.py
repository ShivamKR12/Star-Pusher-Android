import pygame
from settings import WHITE

def draw_btn(surface, label, cx, cy, w, h, target_dict, font):
    """Draws a rounded stylized button on the surface and registers it in target_dict."""
    rect = pygame.Rect(0, 0, w, h)
    rect.center = (cx, cy)
    target_dict[label] = rect

    surf = pygame.Surface((w, h), pygame.SRCALPHA, 32)
    pygame.draw.rect(surf, (30, 30, 30, 190), surf.get_rect(), border_radius=12)
    pygame.draw.rect(surf, (100, 100, 100, 190), surf.get_rect().inflate(-4, -4), border_radius=10)

    lbl_surf = font.render(label, True, WHITE)
    lbl_rect = lbl_surf.get_rect(center=(w // 2, h // 2))
    surf.blit(lbl_surf, lbl_rect)
    surface.blit(surf, rect.topleft)
