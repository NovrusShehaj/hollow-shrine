"""Hostile shots fired by bosses. They fly in a straight line and then vanish."""

from collections.abc import Sequence

import pygame

PROJECTILE_SPEED_PX_S = 320.0
PROJECTILE_LIFETIME_MS = 1400
PROJECTILE_ANIM_FPS = 14.0


class Projectile(pygame.sprite.Sprite):
    """A one-shot bolt that damages the player on contact.

    The image is a particle animation; this sprite does not load files. It dies
    when it hits an obstacle, the player, or its lifetime runs out.
    """

    def __init__(
        self,
        pos: tuple[float, float],
        direction: pygame.Vector2,
        frames: Sequence[pygame.Surface],
        damage: float,
        groups: pygame.sprite.AbstractGroup | Sequence[pygame.sprite.AbstractGroup],
        obstacles: pygame.sprite.Group,
    ) -> None:
        super().__init__(groups)
        self.frames = tuple(frames)
        self.damage = damage
        self.obstacles = obstacles
        self.direction = pygame.Vector2(direction)
        if self.direction.length_squared() == 0:
            self.direction.update(0, -1)
        else:
            self.direction = self.direction.normalize()
        self.speed = PROJECTILE_SPEED_PX_S
        self.frame_index = 0.0
        self.age_s = 0.0
        self.image = self.frames[0]
        self.rect = self.image.get_rect(center=pos)
        self.hitbox = self.rect.inflate(-8, -8)
        self.pos = pygame.Vector2(self.hitbox.center)

    def update(self, dt: float) -> None:
        """Fly forward, animate, and disappear on a wall or when time is up."""
        self.age_s += dt
        if self.age_s * 1000 >= PROJECTILE_LIFETIME_MS:
            self.kill()
            return
        self.pos += self.direction * self.speed * dt
        self.hitbox.center = (round(self.pos.x), round(self.pos.y))
        if self._hits_obstacle():
            self.kill()
            return
        self.frame_index = (self.frame_index + PROJECTILE_ANIM_FPS * dt) % len(self.frames)
        self.image = self.frames[int(self.frame_index)]
        self.rect = self.image.get_rect(center=self.hitbox.center)

    def _hits_obstacle(self) -> bool:
        near = getattr(self.obstacles, "near", None)
        candidates = near(self.hitbox) if callable(near) else self.obstacles
        for sprite in candidates:
            hitbox = getattr(sprite, "hitbox", None)
            if hitbox is not None and hitbox.colliderect(self.hitbox):
                return True
        return False
