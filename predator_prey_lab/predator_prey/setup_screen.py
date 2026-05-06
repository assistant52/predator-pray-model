from __future__ import annotations

from dataclasses import dataclass, replace

import pygame

from predator_prey.config import DEFAULT_SIMULATION, DEFAULT_VISUAL, SimulationConfig, VisualConfig


@dataclass(frozen=True)
class LaunchResult:
    simulation: SimulationConfig
    visual: VisualConfig
    save_csv: bool
    save_db: bool  


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    try:
        return pygame.font.SysFont("segoe ui", size, bold=bold)
    except Exception:
        return pygame.font.Font(None, size)


def fit_visual_to_world(sim: SimulationConfig, base: VisualConfig) -> VisualConfig:
    budget = 920
    cell = max(5, min(20, budget // max(sim.world_width, 20)))
    gh = max(180, min(280, sim.world_height * 3 + 80))
    return replace(
        base,
        cell_size=cell,
        graph_height=gh,
        graph_width=max(300, min(420, 300 + sim.world_width)),
    )


@dataclass
class _Slider:
    label: str
    key: str
    lo: int
    hi: int
    value: int
    x: int
    y: int
    w: int
    dragging: bool = False

    def track_rect(self) -> pygame.Rect:
        return pygame.Rect(self.x, self.y + 20, self.w, 8)

    def thumb_x(self) -> float:
        t = (self.value - self.lo) / max(self.hi - self.lo, 1)
        return self.x + 6 + t * (self.w - 12)

    def set_from_mouse(self, mx: int) -> None:
        tr = self.track_rect()
        rel = (mx - (tr.x + 6)) / max(tr.width - 12, 1)
        rel = max(0.0, min(1.0, rel))
        span = self.hi - self.lo
        self.value = int(round(self.lo + rel * span))
        self.value = max(self.lo, min(self.hi, self.value))

    def contains_track(self, mx: int, my: int) -> bool:
        return self.track_rect().inflate(0, 14).collidepoint(mx, my)


@dataclass
class _Button:
    label: str
    rect: pygame.Rect
    action: str


class SetupScreen:
    def __init__(self) -> None:
        pygame.init()
        self.w, self.h = 640, 560  
        self.screen = pygame.display.set_mode((self.w, self.h))
        pygame.display.set_caption("Хищник и жертва")

        self.font_title = _font(28, True)
        self.font_label = _font(16)
        self.font_value = _font(15)
        self.font_btn = _font(18, True)
        self.font_hint = _font(14)
        self.font_small = _font(13)

        d = DEFAULT_SIMULATION
        col_w = 420
        x0 = (self.w - col_w) // 2
        row = 46
        y0 = 88

        self.sliders: list[_Slider] = [
            _Slider("Ширина поля", "world_width", 24, 100, d.world_width, x0, y0, col_w),
            _Slider("Высота поля", "world_height", 18, 72, d.world_height, x0, y0 + row, col_w),
            _Slider("Жертвы в начале", "initial_prey", 5, 120, d.initial_prey, x0, y0 + 2 * row, col_w),
            _Slider("Хищники в начале", "initial_predators", 2, 30, d.initial_predators, x0, y0 + 3 * row, col_w),
            _Slider("Скорость картинки (FPS)", "fps", 3, 40, DEFAULT_VISUAL.fps, x0, y0 + 4 * row, col_w),
        ]

        
        self.save_csv = True
        self.save_db = False
        self.csv_row_y = y0 + 5 * row + 8
        self.db_row_y = self.csv_row_y + 36  
        
        self.csv_hit = pygame.Rect(x0, self.csv_row_y, 24, 24)
        self.db_hit = pygame.Rect(x0, self.db_row_y, 24, 24)
        self.label_x = x0 + 34

        by = self.db_row_y + 50
        self.buttons = [
            _Button("Запуск", pygame.Rect(self.w // 2 - 200, by, 180, 44), "start"),
            _Button("Сброс", pygame.Rect(self.w // 2 + 20, by, 180, 44), "defaults"),
        ]

        self.colors = {
            "bg_top": (12, 18, 32),
            "bg_bot": (8, 28, 36),
            "accent": (72, 196, 168),
            "accent_dim": (48, 140, 118),
            "track": (40, 52, 64),
            "thumb": (110, 230, 200),
            "text": (235, 242, 248),
            "muted": (130, 145, 158),
            "btn": (52, 124, 112),
            "btn_hover": (68, 168, 148),
            "btn_sec": (48, 64, 82),
        }

        self.clock = pygame.time.Clock()
        self._drag_slider: _Slider | None = None

    def _draw_gradient_bg(self) -> None:
        for y in range(self.h):
            t = y / max(self.h - 1, 1)
            c1, c2 = self.colors["bg_top"], self.colors["bg_bot"]
            r = int(c1[0] + (c2[0] - c1[0]) * t)
            g = int(c1[1] + (c2[1] - c1[1]) * t)
            b = int(c1[2] + (c2[2] - c1[2]) * t)
            pygame.draw.line(self.screen, (r, g, b), (0, y), (self.w, y))

    def _draw_checkbox(self, rect: pygame.Rect, active: bool, label: str, hint: str = "") -> None:
        cbox = self.colors["accent"] if active else (60, 70, 82)
        pygame.draw.rect(self.screen, cbox, rect, border_radius=4)
        pygame.draw.rect(self.screen, self.colors["accent_dim"], rect, 2, border_radius=4)
        
        if active:
            pygame.draw.line(self.screen, (20, 30, 28), (rect.left + 5, rect.centery), (rect.centerx - 2, rect.bottom - 6), 3)
            pygame.draw.line(self.screen, (20, 30, 28), (rect.centerx - 2, rect.bottom - 6), (rect.right - 4, rect.top + 5), 3)
            
        self.screen.blit(self.font_label.render(label, True, self.colors["text"]), (self.label_x, rect.top + 2))
        if hint:
            self.screen.blit(self.font_small.render(hint, True, self.colors["muted"]), (self.label_x, rect.top + 22))

    def _sim_from_sliders(self) -> SimulationConfig:
        vals = {s.key: s.value for s in self.sliders}
        return replace(
            DEFAULT_SIMULATION,
            world_width=vals["world_width"],
            world_height=vals["world_height"],
            initial_prey=vals["initial_prey"],
            initial_predators=vals["initial_predators"],
        )

    def _apply_defaults(self) -> None:
        d = DEFAULT_SIMULATION
        vmap = {
            "world_width": d.world_width,
            "world_height": d.world_height,
            "initial_prey": d.initial_prey,
            "initial_predators": d.initial_predators,
            "fps": DEFAULT_VISUAL.fps,
        }
        for s in self.sliders:
            if s.key in vmap:
                s.value = vmap[s.key]
        self.save_csv = True
        self.save_db = False

    def _draw(self, mouse: tuple[int, int]) -> None:
        self._draw_gradient_bg()

        title = self.font_title.render("Параметры запуска", True, self.colors["text"])
        self.screen.blit(title, (self.w // 2 - title.get_width() // 2, 28))
        sub = self.font_hint.render("ESC — выход", True, self.colors["muted"])
        self.screen.blit(sub, (self.w // 2 - sub.get_width() // 2, 62))

        for s in self.sliders:
            lab = self.font_label.render(s.label, True, self.colors["text"])
            self.screen.blit(lab, (s.x, s.y))
            val_t = self.font_value.render(str(s.value), True, self.colors["accent"])
            self.screen.blit(val_t, (s.x + s.w - val_t.get_width(), s.y))

            tr = s.track_rect()
            pygame.draw.rect(self.screen, self.colors["track"], tr, border_radius=4)
            pygame.draw.rect(self.screen, self.colors["accent_dim"], tr, 1, border_radius=4)

            tx = int(s.thumb_x())
            thumb_r = pygame.Rect(tx - 8, tr.centery - 8, 16, 16)
            hover = thumb_r.inflate(18, 18).collidepoint(mouse) or s.contains_track(*mouse)
            col = self.colors["thumb"] if hover or s.dragging else (90, 200, 175)
            pygame.draw.rect(self.screen, col, thumb_r, border_radius=5)

        self._draw_checkbox(self.csv_hit, self.save_csv, "Запись шагов в CSV", "Папка data/runs")
        self._draw_checkbox(self.db_hit, self.save_db, "Запись в базу данных (PostgreSQL)", "Требуется активное подключение")

        for b in self.buttons:
            hov = b.rect.collidepoint(mouse)
            if b.action == "start":
                bg = self.colors["btn_hover"] if hov else self.colors["btn"]
            else:
                bg = (62, 78, 96) if hov else self.colors["btn_sec"]
            pygame.draw.rect(self.screen, bg, b.rect, border_radius=10)
            pygame.draw.rect(self.screen, self.colors["accent_dim"], b.rect, 2, border_radius=10)
            t = self.font_btn.render(b.label, True, self.colors["text"])
            self.screen.blit(t, (b.rect.centerx - t.get_width() // 2, b.rect.centery - t.get_height() // 2))

        pygame.display.flip()

    def run(self) -> LaunchResult | None:
        while True:
            mouse = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return None
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return None
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                   
                    if self.csv_hit.collidepoint(event.pos):
                        self.save_csv = not self.save_csv
                    if self.db_hit.collidepoint(event.pos):
                        self.save_db = not self.save_db
                        
                    for b in self.buttons:
                        if b.rect.collidepoint(event.pos):
                            if b.action == "defaults":
                                self._apply_defaults()
                            elif b.action == "start":
                                sim = self._sim_from_sliders()
                                fps = next(s.value for s in self.sliders if s.key == "fps")
                                vis = replace(DEFAULT_VISUAL, fps=max(3, min(60, fps)))
                                vis = fit_visual_to_world(sim, vis)
                                return LaunchResult(
                                    simulation=sim, 
                                    visual=vis, 
                                    save_csv=self.save_csv, 
                                    save_db=self.save_db
                                )
                    for s in self.sliders:
                        if s.contains_track(*event.pos) or pygame.Rect(
                            int(s.thumb_x()) - 12, s.track_rect().centery - 12, 24, 24
                        ).collidepoint(event.pos):
                            s.dragging = True
                            s.set_from_mouse(event.pos[0])
                            self._drag_slider = s
                            break
                if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    if self._drag_slider:
                        self._drag_slider.dragging = False
                        self._drag_slider = None
                    for s in self.sliders:
                        s.dragging = False
                if event.type == pygame.MOUSEMOTION and self._drag_slider:
                    self._drag_slider.set_from_mouse(event.pos[0])

            self._draw(mouse)
            self.clock.tick(60)