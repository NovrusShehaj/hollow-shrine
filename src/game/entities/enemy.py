"""Monsters that idle, chase and attack the player."""

from collections.abc import Sequence
from typing import assert_never

import pygame

from game.assets import AssetManager
from game.data import AttackPattern, EnemyCatalog, EnemyStats
from game.entities.entity import Action, Entity, Facing
from game.timers import Cooldown

CHARGE_WINDUP_MS = 420
CHARGE_DASH_MS = 280
CHARGE_SPEED_MULT = 5.5
PHASE_HEALTH_RATIO = 0.66
PHASE_COOLDOWN_MS = 3600


class Enemy(Entity):
    """An ``Entity`` whose animation folders are ``idle``, ``move`` and ``attack``.

    Distance to the player picks the state: idle beyond the notice radius, chase
    inside it, and attack inside the attack radius once the cooldown is ready.
    ``resistance`` is the knockback speed in pixels per second.

    Regular monsters melee. Bosses set ``pattern`` in ``data/enemies.toml``:
    a projectile, a telegraphed charge, or a phase that repositions and summons.
    """

    def __init__(
        self,
        pos: tuple[int, int],
        groups: pygame.sprite.AbstractGroup | Sequence[pygame.sprite.AbstractGroup],
        obstacle_sprites: pygame.sprite.Group,
        assets: AssetManager,
        stats: EnemyStats,
        catalog: EnemyCatalog,
        player: Entity,
    ) -> None:
        super().__init__(groups)
        self.name = stats.name
        self.stats = stats
        self.catalog = catalog
        self.player = player
        self.obstacle_sprites = obstacle_sprites
        self.animations = {
            action: assets.animation(f"monsters/{stats.art_folder}/{action}", digits_only=True)
            for action in ("idle", "move", "attack")
        }
        self.image = self.animations["idle"][0]
        self.rect = self.image.get_rect(topleft=pos)
        self.hitbox = self.rect.inflate(-16, -16)
        self.pos = pygame.Vector2(self.hitbox.center)
        self.action = Action.IDLE
        self.speed = stats.speed_px_s
        self.anim_fps = 8
        self.health = float(stats.health)
        self.attacking = False
        self.pending_hit = False
        self.pending_projectile = False
        self.pending_phase = False
        self.projectile_dir = pygame.Vector2()
        self.summoned = False
        self._knocking = False
        self._winding = False
        self._dashing = False
        self.pending_charge_hit = False
        self._charge_dir = pygame.Vector2()
        self.attack_cooldown = Cooldown(stats.attack_cooldown_ms)
        self.hurt = Cooldown(catalog.iframe_ms)
        self.knockback = Cooldown(catalog.knockback_ms)
        self.windup = Cooldown(CHARGE_WINDUP_MS)
        self.dash = Cooldown(CHARGE_DASH_MS)
        self.phase_cooldown = Cooldown(PHASE_COOLDOWN_MS)

    @property
    def status(self) -> str:
        """Monster folders are named after the action, not the facing."""
        return self.action.value

    @property
    def winding(self) -> bool:
        """True during the telegraphed pause before a charge."""
        return self._winding

    @property
    def dashing(self) -> bool:
        """True while this monster is lunging in a stored direction."""
        return self._dashing

    def update(self, dt: float) -> None:
        """Choose a state, animate and move."""
        if self.health <= 0:
            return
        if self.invincible and not self.hurt.active:
            self.invincible = False
        self._update_ai()
        self.animate(dt)
        if self.facing is Facing.LEFT and self.image is not None:
            center = self.rect.center if self.rect is not None else self.hitbox.center
            self.image = pygame.transform.flip(self.image, True, False)
            self.rect = self.image.get_rect(center=center)
        self.move(dt)

    def consume_attack(self) -> bool:
        """True on the single frame a melee attack begins."""
        if not self.pending_hit:
            return False
        self.pending_hit = False
        return True

    def consume_projectile(self) -> pygame.Vector2 | None:
        """Direction of a bolt that should spawn this frame, or ``None``."""
        if not self.pending_projectile:
            return None
        self.pending_projectile = False
        return pygame.Vector2(self.projectile_dir)

    def consume_phase(self) -> bool:
        """True on the single frame this monster should vanish and reposition."""
        if not self.pending_phase:
            return False
        self.pending_phase = False
        return True

    def consume_charge_hit(self) -> bool:
        """True once per dash, the first frame the lunge overlaps the player."""
        if not (self._dashing and self.pending_charge_hit):
            return False
        self.pending_charge_hit = False
        return True

    def take_hit(self, amount: float, source: Entity) -> bool:
        """Apply damage and knock the monster away from ``source``."""
        if self.invincible or self.health <= 0:
            return False
        self.health = max(0, self.health - amount)
        self.invincible = True
        self.flash_s = 0.08
        self.hurt.start(self.catalog.iframe_ms)
        away = pygame.Vector2(self.hitbox.center) - pygame.Vector2(source.hitbox.center)
        if away.length_squared() == 0:
            away.update(0, -1)
        self.direction = away.normalize()
        self.speed = self.stats.resistance
        self._knocking = True
        self._cancel_charge()
        self.knockback.start(self.catalog.knockback_ms)
        return True

    def _cancel_charge(self) -> None:
        self._winding = False
        self._dashing = False
        self.pending_charge_hit = False
        self.attacking = False

    def _update_ai(self) -> None:
        if self._knocking:
            if self.knockback.active:
                self.action = Action.MOVE
                return
            self._knocking = False
            self.speed = self.stats.speed_px_s
        if self.stats.pattern is AttackPattern.CHARGE and self._update_charge():
            return
        if self.attacking:
            self.direction.update(0, 0)
            self.action = Action.ATTACK
            if self.attack_cooldown.ready:
                self.attacking = False
            return
        offset = pygame.Vector2(self.player.hitbox.center) - pygame.Vector2(self.hitbox.center)
        distance = offset.length()
        if distance <= self.stats.attack_radius and self.attack_cooldown.ready:
            self._begin_attack(offset)
            return
        if 0 < distance <= self.stats.notice_radius:
            self.direction = offset.normalize()
            self.action = Action.MOVE
            self.facing = Facing.LEFT if self.direction.x < 0 else Facing.RIGHT
            return
        self.direction.update(0, 0)
        self.action = Action.IDLE

    def _begin_attack(self, offset: pygame.Vector2) -> None:
        self.attacking = True
        self.attack_cooldown.start(self.stats.attack_cooldown_ms)
        self.direction.update(0, 0)
        self.action = Action.ATTACK
        if offset.x < 0:
            self.facing = Facing.LEFT
        elif offset.x > 0:
            self.facing = Facing.RIGHT
        aim = offset.normalize() if offset.length_squared() else pygame.Vector2(0, -1)
        pattern = self.stats.pattern
        if pattern is AttackPattern.MELEE:
            self.pending_hit = True
        elif pattern is AttackPattern.PROJECTILE:
            self.pending_projectile = True
            self.projectile_dir = aim
        elif pattern is AttackPattern.CHARGE:
            self._winding = True
            self._charge_dir = aim
            self.windup.start(CHARGE_WINDUP_MS)
        elif pattern is AttackPattern.PHASE:
            if self._wants_phase():
                self.pending_phase = True
                self.phase_cooldown.start(PHASE_COOLDOWN_MS)
            else:
                self.pending_hit = True
        else:
            assert_never(pattern)

    def _wants_phase(self) -> bool:
        wounded = self.health <= self.stats.health * PHASE_HEALTH_RATIO
        return wounded and self.phase_cooldown.ready

    def _update_charge(self) -> bool:
        if self._winding:
            self.action = Action.ATTACK
            self.direction.update(0, 0)
            if not self.windup.active:
                self._winding = False
                self._dashing = True
                self.pending_charge_hit = True
                self.dash.start(CHARGE_DASH_MS)
            return True
        if self._dashing:
            self.action = Action.MOVE
            self.direction = pygame.Vector2(self._charge_dir)
            self.speed = self.stats.speed_px_s * CHARGE_SPEED_MULT
            self.facing = Facing.LEFT if self.direction.x < 0 else Facing.RIGHT
            if not self.dash.active:
                self._dashing = False
                self.pending_charge_hit = False
                self.attacking = False
                self.speed = self.stats.speed_px_s
            return True
        return False
