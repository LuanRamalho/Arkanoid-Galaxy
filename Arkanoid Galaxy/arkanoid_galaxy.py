import pygame
import sys
import math
import random
import json
import os
import time

# ─────────────────────────────────────────────
#  CONFIGURAÇÕES GERAIS
# ─────────────────────────────────────────────
COLS           = 15
ROWS           = 12
BONUS_DURATION = 15      # segundos
MAX_LIVES      = 3
HIGHSCORE_FILE = "highscore.json"
LASER_COOLDOWN = 0.25    # segundos entre tiros

# Pontuação e cores por linha (de cima para baixo)
ROW_DATA = [
    {"color": (255,  50,  50), "pts": 100},  # 0  – vermelho
    {"color": (255,  80,  20), "pts":  90},  # 1  – laranja-escuro
    {"color": (255, 140,   0), "pts":  80},  # 2  – laranja
    {"color": (255, 210,   0), "pts":  70},  # 3  – amarelo
    {"color": ( 50, 220,  50), "pts":  60},  # 4  – verde
    {"color": (  0, 200, 100), "pts":  50},  # 5  – verde-água
    {"color": (  0, 180, 230), "pts":  45},  # 6  – ciano
    {"color": ( 30, 120, 255), "pts":  40},  # 7  – azul
    {"color": (100,  60, 255), "pts":  35},  # 8  – índigo
    {"color": (180,   0, 255), "pts":  30},  # 9  – violeta
    {"color": (255,   0, 180), "pts":  25},  # 10 – rosa
    {"color": (180, 180, 180), "pts":  20},  # 11 – cinza
]

BONUS_TYPES = ["through", "wide_paddle", "multi_ball", "big_ball", "laser"]
BONUS_COLORS = {
    "through":    (  0, 255, 200),
    "wide_paddle":(  0, 180, 255),
    "multi_ball": (255, 200,   0),
    "big_ball":   (255,  80, 200),
    "laser":      (255,  60,  60),
}
BONUS_LABELS = {
    "through":    "ATRAVESSA",
    "wide_paddle":"PALETA+",
    "multi_ball": "x3 BOLAS",
    "big_ball":   "BOLA+",
    "laser":      "LASER",
}

# ─────────────────────────────────────────────
#  HIGHSCORE  (JSON)
# ─────────────────────────────────────────────
def load_highscore():
    if os.path.exists(HIGHSCORE_FILE):
        try:
            with open(HIGHSCORE_FILE) as f:
                return json.load(f).get("highscore", 0)
        except Exception:
            pass
    return 0

def save_highscore(value):
    with open(HIGHSCORE_FILE, "w") as f:
        json.dump({"highscore": value}, f)

# ─────────────────────────────────────────────
#  BACKGROUND PROCEDURAL
#  (coloque 'background.png' na mesma pasta para
#   usar a imagem gerada por IA)
# ─────────────────────────────────────────────
def make_background(w, h):
    surf = pygame.Surface((w, h))
    for y in range(h):
        t = y / h
        pygame.draw.line(surf,
                         (int(5+15*t), int(0+10*t), int(30+40*t)),
                         (0, y), (w, y))

    rng = random.Random(42)
    for _ in range(350):
        x  = rng.randint(0, w-1)
        y  = rng.randint(0, h-1)
        br = rng.randint(100, 255)
        r  = rng.randint(2, 4)
        pygame.draw.circle(surf, (br, br, br), (x, y), r)

    neb = pygame.Surface((w, h), pygame.SRCALPHA)
    for _ in range(6):
        nx  = rng.randint(0, w)
        ny  = rng.randint(0, h)
        nr  = rng.randint(100, 300)
        col = rng.choice([(80,0,160,18),(0,80,180,18),(180,0,80,15),(0,160,120,15)])
        pygame.draw.circle(neb, col, (nx, ny), nr)
    surf.blit(neb, (0, 0))

    grid = pygame.Surface((w, h), pygame.SRCALPHA)
    for x in range(0, w, 80):
        pygame.draw.line(grid, (0, 200, 255, 12), (x, 0), (x, h))
    for y in range(0, h, 80):
        pygame.draw.line(grid, (0, 200, 255, 12), (0, y), (w, y))
    surf.blit(grid, (0, 0))
    return surf

# ─────────────────────────────────────────────
#  CLASSES
# ─────────────────────────────────────────────

class Block:
    def __init__(self, row, col, rect):
        self.row   = row
        self.col   = col
        self.rect  = pygame.Rect(rect)
        self.color = ROW_DATA[row]["color"]
        self.pts   = ROW_DATA[row]["pts"]
        self.alive = True

    def draw(self, surf):
        if not self.alive:
            return
        pygame.draw.rect(surf, (0,0,0), self.rect.move(3,3), border_radius=4)
        pygame.draw.rect(surf, self.color, self.rect, border_radius=4)
        lighter = tuple(min(255, c+70) for c in self.color)
        pygame.draw.rect(surf, lighter,
                         (self.rect.x+2, self.rect.y+2, self.rect.width-4, 4),
                         border_radius=2)
        pygame.draw.rect(surf, (255,255,255), self.rect, width=1, border_radius=4)


# ── LASER ─────────────────────────────────────
class Laser:
    W   = 5
    SPD = 14

    def __init__(self, x, y):
        self.x     = int(x)
        self.y     = float(y)
        self.alive = True
        self.trail = []   # rastro visual

    @property
    def rect(self):
        return pygame.Rect(self.x - self.W//2, int(self.y) - 20, self.W, 20)

    def update(self, top_limit):
        self.trail.append((self.x, int(self.y)))
        if len(self.trail) > 8:
            self.trail.pop(0)
        self.y -= self.SPD
        if self.y < top_limit:
            self.alive = False

    def draw(self, surf):
        if not self.alive:
            return
        n = len(self.trail)
        for i, (tx, ty) in enumerate(self.trail):
            fade = int(200 * (i / n)) if n else 0
            col  = (255, max(0, 60 - (n-i)*10), max(0, 60 - (n-i)*10))
            pygame.draw.rect(surf, col,
                             (tx - self.W//2, ty - 20, self.W, 20))
        cx, cy = self.x, int(self.y)
        # Corpo principal
        pygame.draw.rect(surf, (255, 80, 80),
                         (cx - self.W//2, cy - 20, self.W, 20), border_radius=3)
        # Núcleo branco
        pygame.draw.rect(surf, (255, 220, 220),
                         (cx - 1, cy - 18, 3, 16), border_radius=2)
        # Ponta brilhante
        pygame.draw.circle(surf, (255, 255, 255), (cx, cy - 20), 4)


# ── BÔNUS DROP ────────────────────────────────
class BonusDrop:
    SIZE = 22
    SPD  = 3

    def __init__(self, x, y, kind):
        self.x     = x
        self.y     = float(y)
        self.kind  = kind
        self.color = BONUS_COLORS[kind]
        self.label = BONUS_LABELS[kind]
        self.rect  = pygame.Rect(x - self.SIZE, int(y), self.SIZE*2, self.SIZE)
        self.alive = True

    def update(self):
        self.y     += self.SPD
        self.rect.y = int(self.y)

    def draw(self, surf, font):
        if not self.alive:
            return
        r = self.rect
        pygame.draw.rect(surf, self.color, r, border_radius=6)
        pygame.draw.rect(surf, (255,255,255), r, width=1, border_radius=6)
        txt = font.render(self.label, True, (10,10,30))
        surf.blit(txt, txt.get_rect(center=r.center))


# ── BOLA ──────────────────────────────────────
class Ball:
    BASE_RADIUS = 8
    BASE_SPEED  = 12

    def __init__(self, x, y, vx=None, vy=None, radius=None, speed=None):
        self.x  = float(x)
        self.y  = float(y)
        sp      = speed or self.BASE_SPEED
        if vx is None:
            angle   = random.uniform(-60, 60)
            rad     = math.radians(angle)
            self.vx = sp * math.sin(rad)
            self.vy = -sp * math.cos(rad)
        else:
            mag     = math.hypot(vx, vy) or 1
            self.vx = vx / mag * sp
            self.vy = vy / mag * sp
        self.radius = radius or self.BASE_RADIUS
        self.alive  = True

    @property
    def rect(self):
        r = int(self.radius)
        return pygame.Rect(int(self.x)-r, int(self.y)-r, r*2, r*2)

    def update(self, W, H, paddle, blocks, bonuses_active, score_cb, bonus_drop_cb):
        r       = self.radius
        through = "through" in bonuses_active

        # Sub-passos de 3 px: impede tunneling independente de velocidade/nível
        speed = math.hypot(self.vx, self.vy)
        steps = max(1, int(math.ceil(speed / 3.0)))
        sx    = self.vx / steps
        sy    = self.vy / steps

        for _ in range(steps):
            self.x += sx
            self.y += sy

            # Paredes laterais
            if self.x - r < 0:
                self.x = r;  self.vx = abs(self.vx);  sx = self.vx / steps
            if self.x + r > W:
                self.x = W - r;  self.vx = -abs(self.vx);  sx = self.vx / steps

            # Teto
            if self.y - r < 0:
                self.y = r;  self.vy = abs(self.vy);  sy = self.vy / steps

            # Paleta
            if self.vy > 0 and paddle.rect.colliderect(self.rect):
                rel     = (self.x - paddle.rect.centerx) / (paddle.rect.width / 2)
                rel     = max(-0.95, min(0.95, rel))
                ang     = rel * 70
                sp2     = math.hypot(self.vx, self.vy)
                rad     = math.radians(ang)
                self.vx =  sp2 * math.sin(rad)
                self.vy = -sp2 * math.cos(rad)
                self.y  = paddle.rect.top - r
                sx = self.vx / steps
                sy = self.vy / steps

            # Blocos
            brect = self.rect
            for blk in blocks:
                if not blk.alive:
                    continue
                if not brect.colliderect(blk.rect):
                    continue

                blk.alive = False
                score_cb(blk.pts)
                bonus_drop_cb(blk)

                if not through:
                    # Sobreposição em cada eixo determina a face de impacto
                    ox = (r + blk.rect.width  / 2) - abs(self.x - blk.rect.centerx)
                    oy = (r + blk.rect.height / 2) - abs(self.y - blk.rect.centery)

                    if ox < oy:
                        self.vx = -self.vx
                        self.x += ox * (1 if self.vx > 0 else -1)
                    else:
                        self.vy = -self.vy
                        self.y += oy * (1 if self.vy > 0 else -1)

                    sx = self.vx / steps
                    sy = self.vy / steps

                break  # um bloco por sub-passo

    def draw(self, surf):
        if not self.alive:
            return
        r  = int(self.radius)
        cx = int(self.x);  cy = int(self.y)
        glow = pygame.Surface((r*4, r*4), pygame.SRCALPHA)
        for i in range(r*2, 0, -1):
            a = int(80 * (i / (r*2)))
            pygame.draw.circle(glow, (255,255,255,a), (r*2, r*2), i)
        surf.blit(glow, (cx-r*2, cy-r*2))
        pygame.draw.circle(surf, (230, 230, 255), (cx, cy), r)
        pygame.draw.circle(surf, (255, 255, 255), (cx - r//3, cy - r//3), max(2, r//3))


# ── PALETA ────────────────────────────────────
class Paddle:
    BASE_W = 120
    H      = 14

    def __init__(self, W, H_screen):
        self.base_w = self.BASE_W
        self.w      = self.BASE_W
        self.h      = self.H
        self.W      = W
        self.y      = H_screen - 50
        self.x      = W // 2 - self.w // 2

    @property
    def rect(self):
        return pygame.Rect(self.x, self.y, self.w, self.h)

    def update(self, mouse_x):
        self.x = mouse_x - self.w // 2
        self.x = max(0, min(self.W - self.w, self.x))

    def draw(self, surf, laser_active=False):
        r = self.rect
        for i in range(self.h):
            t = i / self.h
            pygame.draw.line(surf,
                             (int(0+100*t), int(180-80*t), int(255-80*t)),
                             (r.x, r.y+i), (r.x+r.width, r.y+i))
        border_col = (255, 80, 80) if laser_active else (0, 230, 255)
        pygame.draw.rect(surf, border_col, r, width=2, border_radius=7)
        pygame.draw.rect(surf, (200,255,255),
                         (r.x+4, r.y+2, r.width-8, 3), border_radius=3)

        # Canhões visíveis quando laser está ativo
        if laser_active:
            for cx in (r.x + 8, r.x + r.width - 8):
                # Cano do canhão
                pygame.draw.rect(surf, (200, 40, 40),
                                 (cx-4, r.y-10, 8, 12), border_radius=3)
                # Ponteira brilhante
                pygame.draw.rect(surf, (255, 140, 140),
                                 (cx-2, r.y-12, 4, 4), border_radius=2)
                # Brilho quente
                glow = pygame.Surface((20, 20), pygame.SRCALPHA)
                pygame.draw.circle(glow, (255, 60, 60, 80), (10, 10), 10)
                surf.blit(glow, (cx-10, r.y-20))


# ─────────────────────────────────────────────
#  JOGO PRINCIPAL
# ─────────────────────────────────────────────
class Game:
    BLOCK_MARGIN = 4
    TOP_OFFSET   = 80

    def __init__(self):
        pygame.init()
        pygame.mouse.set_visible(False)

        info   = pygame.display.Info()
        self.W = info.current_w
        self.H = info.current_h

        self.screen = pygame.display.set_mode(
            (self.W, self.H),
            pygame.FULLSCREEN | pygame.HWSURFACE | pygame.DOUBLEBUF
        )
        pygame.display.set_caption("Arkanoid Galaxy")

        self.clock   = pygame.time.Clock()
        self.font_s  = pygame.font.SysFont("segoeui", 14, bold=True)
        self.font_m  = pygame.font.SysFont("segoeui", 22, bold=True)
        self.font_l  = pygame.font.SysFont("segoeui", 42, bold=True)
        self.font_xl = pygame.font.SysFont("segoeui", 72, bold=True)

        bg_path = "background.png"
        if os.path.exists(bg_path):
            try:
                img     = pygame.image.load(bg_path).convert()
                self.bg = pygame.transform.scale(img, (self.W, self.H))
            except Exception:
                self.bg = make_background(self.W, self.H)
        else:
            self.bg = make_background(self.W, self.H)

        self.highscore = load_highscore()
        self.reset_game()

    # ── Layout dos blocos ─────────────────────
    def _block_layout(self):
        m     = self.BLOCK_MARGIN
        blk_w = (self.W - m*(COLS+1)) // COLS
        blk_h = 24
        top   = self.TOP_OFFSET + 10
        blocks = []
        for row in range(ROWS):
            for col in range(COLS):
                x = m + col*(blk_w+m)
                y = top + row*(blk_h+m)
                blocks.append(Block(row, col, (x, y, blk_w, blk_h)))
        return blocks

    # ── Reset completo ────────────────────────
    def reset_game(self):
        self.score           = 0
        self.lives           = MAX_LIVES
        self.level           = 1
        self.state           = "playing"
        self.blocks          = self._block_layout()
        self.paddle          = Paddle(self.W, self.H)
        self.balls           = [Ball(self.W//2, self.H-80)]
        self.drops           = []
        self.lasers          = []
        self.bonuses_active  = {}
        self.particles       = []
        self._pending_launch = True
        self._last_laser_t   = 0.0

    # ── Próximo nível ─────────────────────────
    def _next_level(self):
        self.level += 1
        self.blocks = self._block_layout()

        # Zera TUDO — nenhum bônus do nível anterior persiste
        self.bonuses_active.clear()
        self.drops.clear()
        self.lasers.clear()
        self.particles.clear()
        self.paddle.w = self.paddle.base_w

        # Uma única bola nova, raio padrão, velocidade do novo nível
        speed = Ball.BASE_SPEED + self.level * 0.4
        self.balls = [Ball(self.W // 2, self.H - 80)]
        self.balls[0].vx = 0.0
        self.balls[0].vy = -speed
        self._pending_launch = False

    # ── Drop de bônus ─────────────────────────
    def _maybe_drop_bonus(self, blk):
        if random.random() < 0.18:
            kind = random.choice(BONUS_TYPES)
            self.drops.append(BonusDrop(blk.rect.centerx, blk.rect.centery, kind))

    # ── Ativar bônus ──────────────────────────
    def _activate_bonus(self, kind):
        expiry = time.time() + BONUS_DURATION
        self.bonuses_active[kind] = expiry

        if kind == "wide_paddle":
            self.paddle.w = min(self.W-20, int(self.paddle.base_w*2))
        elif kind == "multi_ball":
            new_balls = []
            for b in self.balls[:]:
                sp   = math.hypot(b.vx, b.vy)
                ang1 = math.atan2(b.vy, b.vx) + math.radians(25)
                ang2 = math.atan2(b.vy, b.vx) - math.radians(25)
                new_balls.append(Ball(b.x, b.y,
                                      sp*math.cos(ang1), sp*math.sin(ang1),
                                      radius=b.radius, speed=sp))
                new_balls.append(Ball(b.x, b.y,
                                      sp*math.cos(ang2), sp*math.sin(ang2),
                                      radius=b.radius, speed=sp))
            self.balls.extend(new_balls)
        elif kind == "big_ball":
            for b in self.balls:
                b.radius = Ball.BASE_RADIUS * 2
        # "laser" e "through" não precisam de setup extra

    # ── Expirar bônus ─────────────────────────
    def _expire_bonuses(self):
        now  = time.time()
        gone = [k for k, t in self.bonuses_active.items() if now >= t]
        for k in gone:
            del self.bonuses_active[k]
            if k == "wide_paddle":
                self.paddle.w = self.paddle.base_w
            elif k == "big_ball":
                for b in self.balls:
                    b.radius = Ball.BASE_RADIUS
            elif k == "laser":
                self.lasers.clear()

    # ── Disparar laser ────────────────────────
    def _fire_laser(self):
        now = time.time()
        if now - self._last_laser_t < LASER_COOLDOWN:
            return
        self._last_laser_t = now
        pr = self.paddle.rect
        self.lasers.append(Laser(pr.x + 8,            pr.top))
        self.lasers.append(Laser(pr.x + pr.width - 8, pr.top))

    # ── Atualizar e colidir lasers ────────────
    def _update_lasers(self):
        for laser in self.lasers:
            laser.update(self.TOP_OFFSET)
            if not laser.alive:
                continue
            lrect = laser.rect
            for blk in self.blocks:
                if blk.alive and lrect.colliderect(blk.rect):
                    blk.alive  = False
                    laser.alive = False
                    self._add_score(blk.pts)
                    self._maybe_drop_bonus(blk)
                    self._spawn_particles(blk.rect.centerx,
                                          blk.rect.centery, blk.color)
                    break
        self.lasers = [l for l in self.lasers if l.alive]

    # ── Pontuação ─────────────────────────────
    def _add_score(self, pts):
        self.score += pts
        if self.score > self.highscore:
            self.highscore = self.score
            save_highscore(self.highscore)

    # ── Partículas ────────────────────────────
    def _spawn_particles(self, x, y, color):
        for _ in range(10):
            angle = random.uniform(0, 2*math.pi)
            speed = random.uniform(1, 4)
            self.particles.append({
                "x": x, "y": y,
                "vx": speed*math.cos(angle),
                "vy": speed*math.sin(angle),
                "life": 30, "color": color,
            })

    # ── HUD ───────────────────────────────────
    def _draw_hud(self):
        surf    = self.screen
        hud_bar = pygame.Surface((self.W, self.TOP_OFFSET), pygame.SRCALPHA)
        hud_bar.fill((0, 0, 20, 160))
        surf.blit(hud_bar, (0, 0))

        sc_txt = self.font_m.render(f"SCORE: {self.score:,}", True, (0, 230, 255))
        surf.blit(sc_txt, (20, 10))

        hi_txt = self.font_m.render(f"HIGHSCORE: {self.highscore:,}", True, (255, 200, 0))
        surf.blit(hi_txt, (self.W//2 - hi_txt.get_width()//2, 10))

        lv_txt = self.font_m.render(f"NÍVEL {self.level}", True, (180, 100, 255))
        surf.blit(lv_txt, (self.W - lv_txt.get_width() - 20, 10))

        # Vidas (corações)
        for i in range(self.lives):
            hx = 20 + i*34
            hy = 42
            pygame.draw.polygon(surf, (255, 50, 80), [
                (hx+12,hy+4),(hx+20,hy-2),(hx+26,hy+6),
                (hx+12,hy+18),(hx-2,hy+6),(hx+4,hy-2)
            ])

        # Bônus ativos com tempo restante
        now = time.time()
        bx  = self.W//2 - 220
        for kind, expiry in self.bonuses_active.items():
            remaining = max(0, expiry - now)
            col   = BONUS_COLORS[kind]
            label = f"{BONUS_LABELS[kind]}  {remaining:.1f}s"
            txt   = self.font_s.render(label, True, col)
            surf.blit(txt, (bx, 52))
            bx += txt.get_width() + 24

        # Dica de laser no rodapé
        if "laser" in self.bonuses_active:
            hint = self.font_s.render("[ CLIQUE ] para atirar laser", True, (255, 120, 120))
            surf.blit(hint, hint.get_rect(center=(self.W//2, self.H - 22)))

    # ── Tela GAME OVER ────────────────────────
    def _draw_gameover(self):
        overlay = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        overlay.fill((0, 0, 20, 180))
        self.screen.blit(overlay, (0, 0))

        go = self.font_xl.render("GAME OVER", True, (255, 50, 50))
        self.screen.blit(go, go.get_rect(center=(self.W//2, self.H//2-80)))

        sc = self.font_l.render(f"Pontuação: {self.score:,}", True, (255, 220, 0))
        self.screen.blit(sc, sc.get_rect(center=(self.W//2, self.H//2)))

        hi = self.font_l.render(f"Highscore: {self.highscore:,}", True, (0, 230, 255))
        self.screen.blit(hi, hi.get_rect(center=(self.W//2, self.H//2+70)))

        rs = self.font_m.render("Pressione R para reiniciar  |  ESC para sair",
                                 True, (200, 200, 255))
        self.screen.blit(rs, rs.get_rect(center=(self.W//2, self.H//2+150)))

    # ── Loop principal ────────────────────────
    def run(self):
        running = True
        while running:
            self.clock.tick(60)
            laser_active = "laser" in self.bonuses_active

            # ── Eventos ──────────────────────
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    if event.key == pygame.K_r and self.state == "gameover":
                        self.reset_game()
                    if event.key == pygame.K_SPACE and self._pending_launch:
                        self._pending_launch = False

                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self._pending_launch:
                        self._pending_launch = False
                    elif laser_active and self.state == "playing":
                        self._fire_laser()

            # Disparo contínuo com botão mantido
            if (pygame.mouse.get_pressed()[0]
                    and laser_active
                    and self.state == "playing"
                    and not self._pending_launch):
                self._fire_laser()

            mx, _ = pygame.mouse.get_pos()

            # ── Desenho ──────────────────────
            self.screen.blit(self.bg, (0, 0))

            for blk in self.blocks:
                blk.draw(self.screen)

            if self.state == "playing":
                self.paddle.update(mx)
                self._expire_bonuses()
                laser_active = "laser" in self.bonuses_active  # reavalia após expirar

                if self._pending_launch:
                    bx = self.paddle.rect.centerx
                    by = self.paddle.rect.top - Ball.BASE_RADIUS - 2
                    pygame.draw.circle(self.screen, (230, 230, 255), (bx, by), Ball.BASE_RADIUS)
                    hint = self.font_s.render("Clique ou ESPAÇO para lançar", True, (200, 200, 255))
                    self.screen.blit(hint, hint.get_rect(center=(self.W//2, self.H-30)))
                else:
                    # ── Bolas ──
                    dead_blocks_before = {id(b) for b in self.blocks if not b.alive}
                    for ball in self.balls:
                        ball.update(
                            self.W, self.H, self.paddle, self.blocks,
                            self.bonuses_active, self._add_score, self._maybe_drop_bonus,
                        )
                    # Partículas para blocos recém destruídos pela bola
                    for blk in self.blocks:
                        if not blk.alive and id(blk) not in dead_blocks_before:
                            self._spawn_particles(blk.rect.centerx, blk.rect.centery, blk.color)

                    # ── Lasers ──
                    self._update_lasers()

                    # Bolas que saíram pela base
                    alive_balls = [b for b in self.balls if b.y - b.radius < self.H]
                    if len(alive_balls) < len(self.balls):
                        self.balls = alive_balls
                    if not self.balls:
                        self.lives -= 1
                        if self.lives <= 0:
                            self.state = "gameover"
                        else:
                            self.balls = [Ball(self.W//2, self.H-80)]
                            self.bonuses_active.clear()
                            self.paddle.w = self.paddle.base_w
                            self.lasers.clear()
                            self._pending_launch = True

                    if all(not b.alive for b in self.blocks):
                        self._next_level()

                # ── Drops de bônus ──
                for drop in self.drops:
                    drop.update()
                    drop.draw(self.screen, self.font_s)
                    if drop.alive and drop.rect.colliderect(self.paddle.rect):
                        self._activate_bonus(drop.kind)
                        drop.alive = False
                self.drops = [d for d in self.drops if d.alive and d.y < self.H+30]

                # ── Partículas ──
                next_p = []
                for p in self.particles:
                    p["x"] += p["vx"];  p["y"] += p["vy"];  p["life"] -= 1
                    if p["life"] > 0:
                        pygame.draw.circle(self.screen,
                                           tuple(min(255,c) for c in p["color"]),
                                           (int(p["x"]), int(p["y"])), 3)
                        next_p.append(p)
                self.particles = next_p

                # ── Lasers (visual) ──
                for laser in self.lasers:
                    laser.draw(self.screen)

                # ── Paddle e bolas ──
                self.paddle.draw(self.screen, laser_active=laser_active)
                for ball in self.balls:
                    ball.draw(self.screen)

            elif self.state == "gameover":
                self.paddle.draw(self.screen)
                self._draw_gameover()

            self._draw_hud()
            pygame.display.flip()

        pygame.quit()
        sys.exit()


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    game = Game()
    game.run()