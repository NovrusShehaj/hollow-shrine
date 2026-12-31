"""One-shot particle sprites and the player that spawns them."""

from collections.abc import Sequence

import pygame

from game.assets import AssetManager

# Named explicitly so a grep for leaf1–leaf6 finds the grass-cut and grove-drift uses.
LEAF_EFFECTS = ("leaf1", "leaf2", "leaf3", "leaf4", "leaf5", "leaf6")
DIGIT_EFFECTS = (
    "slash",
    "claw",
    "thunder",
    "leaf_attack",
    "smoke",
    "smoke2",
    "smoke_orange",
    "nova",
    "raccoon",
    "bamboo",
    "sparkle",
    "aura",
)
# Every folder under assets/graphics/particles/. heal and flame nest frames/ inside.
PARTICLE_FAMILIES = (*DIGIT_EFFECTS, *LEAF_EFFECTS, "heal", "flame")


class ParticleEffect(pygame.sprite.Sprite):
    """Plays an animation once at a point, then removes itself."""

    def __init__(
        self,
        pos: tuple[float, float],
        frames: Sequence[pygame.Surface],
        groups: pygame.sprite.AbstractGroup | Sequence[pygame.sprite.AbstractGroup],
        *,
        flip: bool = False,
    ) -> None:
        super().__init__(groups)
        if flip:
            self.frames = tuple(pygame.transform.flip(frame, True, False) for frame in frames)
        else:
            self.frames = tuple(frames)
        self.frame_index = 0.0
        self.anim_fps = 18.0
        self.image = self.frames[0]
        self.rect = self.image.get_rect(center=pos)

    def update(self, dt: float) -> None:
        """Advance the animation and disappear after the last frame."""
        self.frame_index += self.anim_fps * dt
        if self.frame_index >= len(self.frames):
            self.kill()
            return
        center = self.rect.center if self.rect is not None else (0, 0)
        self.image = self.frames[int(self.frame_index)]
        self.rect = self.image.get_rect(center=center)


class FallingLeaf(pygame.sprite.Sprite):
    """A leaf that tumbles while drifting, then disappears."""

    def __init__(
        self,
        pos: tuple[float, float],
        frames: Sequence[pygame.Surface],
        groups: pygame.sprite.AbstractGroup | Sequence[pygame.sprite.AbstractGroup],
        velocity: tuple[float, float],
        *,
        flip: bool = False,
    ) -> None:
        super().__init__(groups)
        if flip:
            self.frames = tuple(pygame.transform.flip(frame, True, False) for frame in frames)
        else:
            self.frames = tuple(frames)
        self.frame_index = 0.0
        self.anim_fps = 12.0
        self.pos = pygame.Vector2(pos)
        self.velocity = pygame.Vector2(velocity)
        self.image = self.frames[0]
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

    def update(self, dt: float) -> None:
        """Drift, advance the tumble, and vanish after the last frame."""
        self.pos += self.velocity * dt
        self.frame_index += self.anim_fps * dt
        if self.frame_index >= len(self.frames):
            self.kill()
            return
        self.image = self.frames[int(self.frame_index)]
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))


class AnimationPlayer:
    """Preloads every particle folder and spawns one-shot effects."""

    def __init__(
        self,
        assets: AssetManager,
        group: pygame.sprite.AbstractGroup,
    ) -> None:
        self.group = group
        self.frames: dict[str, tuple[pygame.Surface, ...]] = {}
        for folder in DIGIT_EFFECTS:
            self.frames[folder] = assets.animation(f"particles/{folder}", digits_only=True)
        self.frames["heal"] = assets.animation("particles/heal/frames", digits_only=True)
        self.frames["flame"] = assets.animation("particles/flame/frames", digits_only=True)
        for leaf in LEAF_EFFECTS:
            self.frames[leaf] = assets.animation(f"particles/{leaf}")

    def spawn(self, name: str, pos: tuple[float, float], *, flip: bool = False) -> ParticleEffect:
        """Play ``name`` centred on ``pos``. ``flip`` mirrors the frames."""
        effect = ParticleEffect(pos, self.frames[name], self.group, flip=flip)
        return effect

    def spawn_falling(
        self,
        name: str,
        pos: tuple[float, float],
        velocity: tuple[float, float],
        *,
        flip: bool = False,
    ) -> FallingLeaf:
        """Drift a leaf across the grove using the same leaf1–leaf6 folders."""
        return FallingLeaf(pos, self.frames[name], self.group, velocity, flip=flip)
