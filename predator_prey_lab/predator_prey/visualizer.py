from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

from predator_prey.config import VisualConfig
from predator_prey.entities import PREDATOR_VARIANT_COUNT, PREY_VARIANT_COUNT, Predator, Prey

if TYPE_CHECKING:
    from predator_prey.world import World


def _sysfont(size: int, bold: bool = False) -> pygame.font.Font:
    try:
        return pygame.font.SysFont("segoe ui", size, bold=bold)
    except Exception:
        return pygame.font.Font(None, size)


def _aim_angle(ax: float, ay: float, tx: float, ty: float) -> float:
    dx, dy = tx - ax, ty - ay
    if dx * dx + dy * dy < 1e-8:
        return -math.pi / 2
    return math.atan2(dy, dx)


def _rot(px: float, py: float, cx: float, cy: float, angle: float) -> tuple[float, float]:
    ca, sa = math.cos(angle), math.sin(angle)
    dx, dy = px - cx, py - cy
    return cx + dx * ca - dy * sa, cy + dx * sa + dy * ca


def _poly(surface: pygame.Surface, color: tuple[int, int, int], points: list[tuple[float, float]]) -> None:
    ip = [(int(round(p[0])), int(round(p[1]))) for p in points]
    if len(ip) >= 3:
        pygame.draw.polygon(surface, color, ip)


class PygameVisualizer:
    def __init__(self, world: World, vcfg: VisualConfig | None = None) -> None:
        pygame.init()
        self.world = world
        self.vcfg = vcfg or VisualConfig()
        self.cell_size = self.vcfg.cell_size

        self.world_width = world.width * self.cell_size
        self.world_height = world.height * self.cell_size
        gw = self.vcfg.graph_width
        self.width = self.world_width + gw
        self.height = max(self.world_height + 58, self.vcfg.graph_height + 72, 600)

        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("Хищник и жертва — симуляция")

        self.font_large = _sysfont(26, True)
        self.font_medium = _sysfont(19)
        self.font_small = _sysfont(15)

        self.colors = {
            "background": (10, 14, 22),
            "sky_glow": (18, 32, 48),
            "grid": (32, 40, 52),
            "grass_0": (24, 38, 32),
            "grass_1": (32, 78, 42),
            "grass_2": (44, 118, 52),
            "grass_3": (58, 158, 68),
            "grass_blade": (72, 190, 88),
            "shadow": (0, 0, 0),
            "prey_palette": [
                ((95, 215, 145), (28, 95, 62)),
                ((110, 205, 195), (35, 105, 105)),
                ((140, 225, 165), (40, 115, 72)),
                ((160, 230, 210), (55, 130, 118)),
            ],
            "pred_palette": [
                ((255, 88, 58), (145, 28, 18)),
                ((255, 140, 45), (165, 55, 15)),
                ((235, 60, 75), (125, 18, 35)),
                ((255, 110, 70), (175, 45, 25)),
            ],
            "prey_marker": (72, 200, 155),
            "pred_marker": (255, 115, 40),
            "text_primary": (238, 244, 250),
            "text_secondary": (150, 162, 176),
            "panel_bg": (16, 22, 32),
            "panel_border": (55, 68, 86),
            "graph_bg": (14, 20, 30),
            "graph_grid": (40, 50, 64),
            "energy_bar_bg": (36, 42, 52),
            "energy_bar_fg": (90, 220, 130),
            "energy_bar_low": (240, 80, 90),
            "pause_overlay": (8, 12, 20),
        }

        self._shadow_surf = pygame.Surface((self.cell_size * 2, self.cell_size * 2), pygame.SRCALPHA)
        pygame.draw.ellipse(
            self._shadow_surf,
            (0, 0, 0, 55),
            self._shadow_surf.get_rect().inflate(-4, -8),
        )

        self.clock = pygame.time.Clock()
        self.show_energy_bars = True
        self.show_grid = False
        self.sim_speed = 1
        self.current_fps = self.vcfg.fps

    def close(self) -> None:
        pass

    def effective_steps_per_frame(self) -> int:
        return max(1, self.vcfg.steps_per_frame * self.sim_speed)

    def _draw_world_backdrop(self) -> None:
        self.screen.fill(self.colors["background"])
        for y in range(self.world_height):
            t = y / max(self.world_height, 1)
            c = self.colors["background"]
            g = self.colors["sky_glow"]
            r = int(c[0] + (g[0] - c[0]) * t * 0.35)
            gg = int(c[1] + (g[1] - c[1]) * t * 0.35)
            b = int(c[2] + (g[2] - c[2]) * t * 0.35)
            pygame.draw.line(self.screen, (r, gg, b), (0, y), (self.world_width, y))
        if self.show_grid:
            for x in range(0, self.world_width + 1, self.cell_size):
                pygame.draw.line(self.screen, self.colors["grid"], (x, 0), (x, self.world_height), 1)
            for y in range(0, self.world_height + 1, self.cell_size):
                pygame.draw.line(self.screen, self.colors["grid"], (0, y), (self.world_width, y), 1)

    def draw_grass(self) -> None:
        cs = self.cell_size
        w, h = self.world.width, self.world.height
        for gy in range(h):
            for gx in range(w):
                g = self.world.grass_grid[gy][gx]
                if g <= 0:
                    base = self.colors["grass_0"]
                    pygame.draw.rect(
                        self.screen,
                        base,
                        (gx * cs + 1, gy * cs + 1, cs - 2, cs - 2),
                        border_radius=2,
                    )
                    continue
                noise = (gx * 7 + gy * 13) % 4
                if g < 6:
                    col = self.colors["grass_1"]
                elif g < 12:
                    col = self.colors["grass_2"]
                else:
                    col = self.colors["grass_3"]
                r, gg, bb = col
                r = max(0, min(255, r + noise - 2))
                gg = max(0, min(255, gg + noise - 1))
                inset = 1
                rect = pygame.Rect(gx * cs + inset, gy * cs + inset, cs - 2 * inset, cs - 2 * inset)
                pygame.draw.rect(self.screen, (r, gg, bb), rect, border_radius=max(1, cs // 8))
                if g > 10 and cs >= 8:
                    bx = gx * cs + cs // 2
                    by = gy * cs + cs // 2 + 1
                    pygame.draw.line(
                        self.screen,
                        self.colors["grass_blade"],
                        (bx - 2, by + 2),
                        (bx - 3, by - cs // 4),
                        1,
                    )
                    pygame.draw.line(
                        self.screen,
                        self.colors["grass_blade"],
                        (bx + 1, by + 2),
                        (bx + 2, by - cs // 5),
                        1,
                    )

    def draw_energy_bar(self, px: float, py: float, animal: Predator | Prey) -> None:
        bar_w = self.cell_size - 4
        bar_h = max(3, self.cell_size // 5)
        bar_x = int(px + 2)
        bar_y = int(py - bar_h - 3)
        pygame.draw.rect(self.screen, self.colors["energy_bar_bg"], (bar_x, bar_y, bar_w, bar_h), border_radius=2)
        ew = int(bar_w * animal.get_energy_percent())
        if ew > 0:
            pct = animal.get_energy_percent()
            if isinstance(animal, Predator):
                ok = (255, 150, 70)
                low = (240, 60, 55)
                c = low if pct < 0.3 else ok
            else:
                c = self.colors["energy_bar_low"] if pct < 0.3 else self.colors["energy_bar_fg"]
            pygame.draw.rect(self.screen, c, (bar_x, bar_y, ew, bar_h), border_radius=2)

    def _blit_shadow(self, cx: int, cy: int) -> None:
        sw, sh = self._shadow_surf.get_size()
        self.screen.blit(self._shadow_surf, (cx - sw // 2, cy - sh // 2 + 2))

    def draw_prey(self, animal: Prey, cx: float, cy: float, step: int) -> None:
        v = min(animal.prey_variant, PREY_VARIANT_COUNT - 1)
        pal = self.colors["prey_palette"][v % len(self.colors["prey_palette"])]
        fill, outline = pal
        cs = self.cell_size
        r = max(2.8, cs * 0.30)
        ang = _aim_angle(animal.x, animal.y, animal.target_x, animal.target_y)
        bob = math.sin(step * 0.11 + (id(animal) % 97) * 0.1) * (cs * 0.04)

        self._blit_shadow(int(cx), int(cy + bob))
        pm = self.colors["prey_marker"]
        pygame.draw.circle(self.screen, pm, (int(cx), int(cy + bob)), int(r) + 4, 1)

        if v == 0:
            pygame.draw.circle(self.screen, outline, (int(cx), int(cy + bob)), int(r) + 1)
            pygame.draw.circle(self.screen, fill, (int(cx), int(cy + bob)), int(r))
            ex, ey = _rot(cx - r * 0.35, cy + bob - r * 0.25, cx, cy + bob, ang)
            pygame.draw.circle(self.screen, (255, 255, 255), (int(ex), int(ey)), max(2, int(r * 0.28)))
            pygame.draw.circle(self.screen, (28, 32, 44), (int(ex - 1), int(ey)), max(1, int(r * 0.12)))
            e2x, e2y = _rot(cx + r * 0.55, cy + bob - r * 0.85, cx, cy + bob, ang)
            e3x, e3y = _rot(cx + r * 0.75, cy + bob - r * 0.85, cx, cy + bob, ang)
            pygame.draw.line(self.screen, outline, (int(e2x), int(e2y)), (int(e3x), int(e3y)), 3)
        elif v == 1:
            w, h = r * 1.6, r * 1.05
            pts = [
                _rot(cx - w, cy + bob, cx, cy + bob, ang),
                _rot(cx + w, cy + bob, cx, cy + bob, ang),
                _rot(cx + w * 0.7, cy + bob - h, cx, cy + bob, ang),
                _rot(cx - w * 0.7, cy + bob - h, cx, cy + bob, ang),
            ]
            _poly(self.screen, outline, pts + [pts[0]])
            inner = [
                _rot(cx - w + 1, cy + bob - 1, cx, cy + bob, ang),
                _rot(cx + w - 1, cy + bob - 1, cx, cy + bob, ang),
                _rot(cx + w * 0.55, cy + bob - h + 1, cx, cy + bob, ang),
                _rot(cx - w * 0.55, cy + bob - h + 1, cx, cy + bob, ang),
            ]
            _poly(self.screen, fill, inner)
            ex, ey = _rot(cx - w * 0.35, cy + bob - h * 0.35, cx, cy + bob, ang)
            pygame.draw.circle(self.screen, (20, 24, 34), (int(ex), int(ey)), max(2, int(r * 0.2)))
        elif v == 2:
            tip = _rot(cx, cy + bob - r * 1.2, cx, cy + bob, ang)
            left = _rot(cx - r * 0.95, cy + bob + r * 0.65, cx, cy + bob, ang)
            right = _rot(cx + r * 0.95, cy + bob + r * 0.65, cx, cy + bob, ang)
            _poly(self.screen, outline, [tip, right, left, tip])
            mid = _rot(cx, cy + bob + r * 0.1, cx, cy + bob, ang)
            _poly(self.screen, fill, [tip, right, mid, left])
            wx1, wy1 = _rot(cx - r * 0.5, cy + bob - r * 0.2, cx, cy + bob, ang)
            wx2, wy2 = _rot(cx + r * 0.5, cy + bob - r * 0.2, cx, cy + bob, ang)
            pygame.draw.line(self.screen, (230, 240, 252), (int(wx1), int(wy1)), (int(wx2), int(wy2)), 2)
        else:
            pts = [
                _rot(cx, cy + bob - r * 1.1, cx, cy + bob, ang),
                _rot(cx + r * 1.0, cy + bob, cx, cy + bob, ang),
                _rot(cx, cy + bob + r * 1.0, cx, cy + bob, ang),
                _rot(cx - r * 1.0, cy + bob, cx, cy + bob, ang),
            ]
            _poly(self.screen, outline, pts)
            inner = [
                _rot(cx, cy + bob - r * 0.85, cx, cy + bob, ang),
                _rot(cx + r * 0.75, cy + bob, cx, cy + bob, ang),
                _rot(cx, cy + bob + r * 0.75, cx, cy + bob, ang),
                _rot(cx - r * 0.75, cy + bob, cx, cy + bob, ang),
            ]
            _poly(self.screen, fill, inner)
            pygame.draw.circle(self.screen, (40, 44, 58), (int(cx + math.cos(ang) * r * 0.25), int(cy + bob + math.sin(ang) * r * 0.25)), max(2, int(r * 0.18)))

    def draw_predator(self, animal: Predator, cx: float, cy: float, step: int) -> None:
        v = min(animal.predator_variant, PREDATOR_VARIANT_COUNT - 1)
        pal = self.colors["pred_palette"][v % len(self.colors["pred_palette"])]
        fill, dark = pal
        cs = self.cell_size
        r = max(4.0, cs * 0.44)
        ang = _aim_angle(animal.x, animal.y, animal.target_x, animal.target_y)
        bob = math.sin(step * 0.09 + (id(animal) % 83) * 0.13) * (cs * 0.035)

        self._blit_shadow(int(cx), int(cy + bob + 1))
        om = self.colors["pred_marker"]
        pygame.draw.circle(self.screen, om, (int(cx), int(cy + bob)), int(r) + 5, 2)
        pygame.draw.circle(self.screen, (255, 200, 120), (int(cx), int(cy + bob)), int(r) + 7, 1)

        if v == 0:
            tip = _rot(cx + r * 1.15, cy + bob, cx, cy + bob, ang)
            jaw_l = _rot(cx - r * 0.35, cy + bob + r * 0.75, cx, cy + bob, ang)
            jaw_r = _rot(cx - r * 0.2, cy + bob - r * 0.75, cx, cy + bob, ang)
            _poly(self.screen, dark, [tip, jaw_l, jaw_r])
            mid = _rot(cx + r * 0.15, cy + bob, cx, cy + bob, ang)
            _poly(self.screen, fill, [tip, jaw_l, mid, jaw_r])
            eye = _rot(cx + r * 0.35, cy + bob - r * 0.25, cx, cy + bob, ang)
            pygame.draw.circle(self.screen, (255, 240, 240), (int(eye[0]), int(eye[1])), max(2, int(r * 0.22)))
            pygame.draw.circle(self.screen, (12, 8, 20), (int(eye[0] + 1), int(eye[1])), max(1, int(r * 0.1)))
        elif v == 1:
            w, h = r * 1.15, r * 1.25
            corners = [
                _rot(cx - w * 0.8, cy + bob + h * 0.2, cx, cy + bob, ang),
                _rot(cx + w * 0.5, cy + bob + h * 0.25, cx, cy + bob, ang),
                _rot(cx + w * 0.55, cy + bob - h * 0.55, cx, cy + bob, ang),
                _rot(cx - w * 0.45, cy + bob - h * 0.65, cx, cy + bob, ang),
            ]
            _poly(self.screen, dark, corners)
            inner = [(p[0] * 0.92 + cx * 0.08, p[1] * 0.92 + (cy + bob) * 0.08) for p in corners]
            _poly(self.screen, fill, inner)
            e1 = _rot(cx + w * 0.1, cy + bob - h * 0.15, cx, cy + bob, ang)
            pygame.draw.circle(self.screen, (255, 255, 255), (int(e1[0]), int(e1[1])), max(2, int(r * 0.2)))
            ear = _rot(cx - w * 0.3, cy + bob - h * 0.9, cx, cy + bob, ang)
            pygame.draw.circle(self.screen, dark, (int(ear[0]), int(ear[1])), max(2, int(r * 0.25)))
        elif v == 2:
            body = pygame.Rect(0, 0, int(r * 2.4), int(r * 1.5))
            body.center = (int(cx), int(cy + bob))
            pts = [body.topleft, body.topright, body.bottomright, body.bottomleft]
            rot_pts = [_rot(p[0], p[1], cx, cy + bob, ang) for p in pts]
            _poly(self.screen, dark, rot_pts)
            shrink = pygame.Rect(0, 0, int(r * 2.1), int(r * 1.2))
            shrink.center = (int(cx), int(cy + bob))
            rp = [shrink.topleft, shrink.topright, shrink.bottomright, shrink.bottomleft]
            rot2 = [_rot(p[0], p[1], cx, cy + bob, ang) for p in rp]
            _poly(self.screen, fill, rot2)
            snout = _rot(cx + r * 1.1, cy + bob + r * 0.1, cx, cy + bob, ang)
            pygame.draw.circle(self.screen, dark, (int(snout[0]), int(snout[1])), max(2, int(r * 0.35)))
        else:
            for i in range(6):
                a0 = ang + i * math.pi / 3
                a1 = ang + (i + 1) * math.pi / 3
                p0 = cx + math.cos(a0) * r * 0.35, cy + bob + math.sin(a0) * r * 0.35
                p1 = cx + math.cos(a0) * r * 1.05, cy + bob + math.sin(a0) * r * 1.05
                p2 = cx + math.cos(a1) * r * 1.05, cy + bob + math.sin(a1) * r * 1.05
                _poly(self.screen, dark, [p0, p1, p2])
            pygame.draw.circle(self.screen, fill, (int(cx), int(cy + bob)), int(r * 0.55))
            pygame.draw.circle(self.screen, (255, 220, 100), (int(cx + math.cos(ang) * r * 0.25), int(cy + bob + math.sin(ang) * r * 0.25)), max(2, int(r * 0.18)))

    def draw_animal(self, animal: Predator | Prey, step: int) -> None:
        px = animal.x * self.cell_size
        py = animal.y * self.cell_size
        cx = px + self.cell_size / 2
        cy = py + self.cell_size / 2

        if isinstance(animal, Prey):
            self.draw_prey(animal, cx, cy, step)
        else:
            self.draw_predator(animal, cx, cy, step)

        if self.show_energy_bars:
            self.draw_energy_bar(px, py, animal)

    def draw_graph(self) -> None:
        graph_x = self.world_width + 14
        graph_y = 14
        graph_w = self.vcfg.graph_width - 28
        graph_h = self.vcfg.graph_height

        rect = pygame.Rect(graph_x, graph_y, graph_w, graph_h)
        pygame.draw.rect(self.screen, self.colors["graph_bg"], rect, border_radius=8)
        pygame.draw.rect(self.screen, self.colors["panel_border"], rect, 2, border_radius=8)

        title = self.font_medium.render("Популяции", True, self.colors["text_primary"])
        self.screen.blit(title, (graph_x + 12, graph_y + 8))

        plot_x = graph_x + 14
        plot_y = graph_y + 36
        plot_w = graph_w - 28
        plot_h = graph_h - 78

        for i in range(5):
            yy = plot_y + i * plot_h // 4
            pygame.draw.line(self.screen, self.colors["graph_grid"], (plot_x, yy), (plot_x + plot_w, yy), 1)

        prey_hist = list(self.world.prey_history)[-140:]
        pred_hist = list(self.world.predator_history)[-140:]
        max_p = max(max(prey_hist, default=1), max(pred_hist, default=1), 1)
        max_val = max_p

        def series_points(history: list[int]) -> list[tuple[int, int]]:
            pts: list[tuple[int, int]] = []
            if len(history) < 2:
                return pts
            n = len(history)
            for i, value in enumerate(history):
                xx = plot_x + (i * plot_w // max(n - 1, 1))
                yy = plot_y + plot_h - int((value / max_val) * plot_h)
                pts.append((xx, yy))
            return pts

        pp = series_points(prey_hist)
        pd = series_points(pred_hist)
        prey_c = self.colors["prey_palette"][0][0]
        pred_c = self.colors["pred_palette"][0][0]
        if len(pp) > 1:
            for off in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                adj = [(p[0] + off[0], p[1] + off[1]) for p in pp]
                pygame.draw.lines(self.screen, (prey_c[0] // 4, prey_c[1] // 4, prey_c[2] // 4), False, adj, 3)
            pygame.draw.lines(self.screen, prey_c, False, pp, 2)
        if len(pd) > 1:
            for off in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                adj = [(p[0] + off[0], p[1] + off[1]) for p in pd]
                pygame.draw.lines(self.screen, (pred_c[0] // 4, pred_c[1] // 4, pred_c[2] // 4), False, adj, 3)
            pygame.draw.lines(self.screen, pred_c, False, pd, 2)

        scale_txt = self.font_small.render(f"max ~ {max_val}", True, self.colors["text_secondary"])
        self.screen.blit(scale_txt, (plot_x + plot_w - scale_txt.get_width() - 4, plot_y + 2))

        stats = self.world.get_stats()
        ly = plot_y + plot_h + 6
        self.screen.blit(
            self.font_small.render(f"Жертвы: {stats['prey']}", True, prey_c),
            (graph_x + 12, ly),
        )
        self.screen.blit(
            self.font_small.render(f"Хищники: {stats['predators']}", True, pred_c),
            (graph_x + 140, ly),
        )

    def draw_stats_panel(self) -> None:
        panel_y = self.world_height + 4
        ph = 48
        pygame.draw.rect(self.screen, self.colors["panel_bg"], (8, panel_y, self.width - 16, ph), border_radius=6)
        pygame.draw.rect(self.screen, self.colors["panel_border"], (8, panel_y, self.width - 16, ph), 1, border_radius=6)

        stats = self.world.get_stats()
        prey_c = self.colors["prey_palette"][0][0]
        pred_c = self.colors["pred_palette"][0][0]
        line = self.font_medium.render(
            f"Шаг {stats['step']}      Ж {stats['prey']}      Х {stats['predators']}",
            True,
            self.colors["text_primary"],
        )
        self.screen.blit(line, (14, panel_y + 6))
        spd = self.font_small.render(f"x{self.sim_speed}  {self.current_fps} FPS", True, self.colors["text_secondary"])
        self.screen.blit(spd, (self.width - spd.get_width() - 14, panel_y + 9))

        bw = min(self.world_width - 28, self.width - self.vcfg.graph_width - 40)
        bar_y = panel_y + 30
        if bw > 80 and stats["prey"] + stats["predators"] > 0:
            total = stats["prey"] + stats["predators"]
            pw = int(bw * (stats["prey"] / total))
            pygame.draw.rect(self.screen, (40, 48, 58), (14, bar_y, bw, 6), border_radius=3)
            if pw > 0:
                pygame.draw.rect(self.screen, prey_c, (14, bar_y, pw, 6), border_radius=3)
            if bw - pw > 0:
                pygame.draw.rect(self.screen, pred_c, (14 + pw, bar_y, bw - pw, 6), border_radius=3)

    def draw_pause_overlay(self) -> None:
        overlay = pygame.Surface((self.world_width, self.world_height), pygame.SRCALPHA)
        overlay.fill((*self.colors["pause_overlay"], 160))
        self.screen.blit(overlay, (0, 0))
        msg = self.font_large.render("ПАУЗА", True, (250, 252, 255))
        r = msg.get_rect(center=(self.world_width // 2, self.world_height // 2))
        self.screen.blit(msg, r)

    def draw(self, paused: bool = False) -> None:
        step = self.world.step_count
        self._draw_world_backdrop()
        self.draw_grass()

        prey = [a for a in self.world.animals if a.alive and isinstance(a, Prey)]
        predators = [a for a in self.world.animals if a.alive and isinstance(a, Predator)]
        for animal in prey:
            self.draw_animal(animal, step)
        for animal in predators:
            self.draw_animal(animal, step)

        self.draw_graph()
        self.draw_stats_panel()
        if paused:
            self.draw_pause_overlay()
        pygame.display.flip()

    def handle_events(self) -> bool | str:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type != pygame.KEYDOWN:
                continue
            k = event.key
            if k == pygame.K_SPACE:
                return "pause"
            if k == pygame.K_e:
                self.show_energy_bars = not self.show_energy_bars
            if k == pygame.K_r:
                return "reset"
            if k == pygame.K_ESCAPE:
                return False
            if k == pygame.K_m:
                return "menu"
            if k == pygame.K_g:
                self.show_grid = not self.show_grid
            if k in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.sim_speed = min(self.vcfg.speed_max, self.sim_speed + 1)
            if k in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.sim_speed = max(self.vcfg.speed_min, self.sim_speed - 1)
            if k == pygame.K_RIGHTBRACKET:
                self.current_fps = min(90, self.current_fps + 2)
            if k == pygame.K_LEFTBRACKET:
                self.current_fps = max(3, self.current_fps - 2)
        return True
