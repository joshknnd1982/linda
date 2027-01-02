import pygame
pygame.init(); s = pygame.display.set_mode((640, 400)); pygame.display.set_caption("Space game")
f = pygame.font.Font(None, 42); at = 0; c = pygame.time.Clock()
while True:
    for e in pygame.event.get():
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_DOWN, pygame.K_TAB): at = (at + 1) % 3
    s.fill((10, 10, 40))
    for i, t in enumerate(("New game", "Load game", "Options")):
        s.blit(f.render(t, True, (10, 10, 40) if i == at else (230, 230, 230), (250, 220, 80) if i == at else None), (60, 60 + 70 * i))
    pygame.display.flip(); c.tick(20)
