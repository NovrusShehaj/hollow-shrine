"""Moving between areas: transitions, the locked shrine door and the fade."""

import pygame

from game.fx.particles import FallingLeaf
from game.scenes.fade import FadeTransition
from game.scenes.gameplay import GameplayScene


def _stand(game, col: int, row: int) -> None:
    """Put the player's hitbox centre in the middle of tile ``(col, row)``."""
    player = game.level.player
    player.pos.update(col * 64 + 32, row * 64 + 32)
    player.hitbox.center = (round(player.pos.x), round(player.pos.y))
    player.rect.center = player.hitbox.center


def _settle(game, frames: int = 30) -> None:
    """Run enough frames for a fade to finish."""
    for _ in range(frames):
        game.step()


def _gameplay(game) -> GameplayScene:
    scene = game.scenes.top
    assert isinstance(scene, GameplayScene)
    return scene


def test_game_starts_in_the_overworld_at_the_start_spawn(game):
    scene = _gameplay(game)
    assert scene.area_id == "overworld"
    assert scene.level._player_tile() == (33, 21)


def test_west_edge_transition_fades_into_the_grove(game):
    scene = _gameplay(game)
    _stand(game, 0, 31)
    game.step()
    assert isinstance(game.scenes.top, FadeTransition)
    _settle(game)
    assert scene.area_id == "grove"
    assert scene.spawn_name == "entry"
    assert scene.level._player_tile() == (9, 4)
    assert scene.level.visible.ground.get_size() == (704, 576)
    assert [npc.name for npc in scene.level.area.npcs] == ["Keeper"]


def test_grove_exit_returns_to_the_overworld(game):
    scene = _gameplay(game)
    scene.travel_to("grove", "entry")
    _settle(game)
    _stand(game, 10, 4)
    game.step()
    _settle(game)
    assert scene.area_id == "overworld"
    assert scene.spawn_name == "from_grove"
    assert scene.level._player_tile() == (1, 31)


def test_shrine_door_stays_shut_until_both_elders_are_defeated(game):
    scene = _gameplay(game)
    _stand(game, 27, 3)
    game.step()
    assert not isinstance(game.scenes.top, FadeTransition)
    assert scene.area_id == "overworld"

    scene.flags["elder_north"] = True
    _stand(game, 27, 3)
    game.step()
    assert not isinstance(game.scenes.top, FadeTransition)
    assert scene.area_id == "overworld"


def test_shrine_door_opens_with_both_elders_defeated(game):
    scene = _gameplay(game)
    scene.flags.update(elder_north=True, elder_south=True)
    _stand(game, 27, 3)
    game.step()
    assert isinstance(game.scenes.top, FadeTransition)
    _settle(game)
    assert scene.area_id == "shrine"
    assert scene.spawn_name == "entrance"
    assert scene.level._player_tile() == (7, 11)
    assert scene.level.visible.ground.get_size() == (960, 832)


def test_flags_are_shared_between_the_scene_and_its_level(game):
    scene = _gameplay(game)
    assert scene.flags is scene.level.flags
    scene.flags["elder_north"] = True
    assert scene.level.flags["elder_north"] is True


def test_flags_survive_an_area_change(game):
    scene = _gameplay(game)
    scene.flags["elder_north"] = True
    scene.travel_to("grove", "entry")
    _settle(game)
    assert scene.flags == {"elder_north": True}
    assert scene.level.flags is scene.flags


def test_grove_drifts_falling_leaves(game):
    scene = _gameplay(game)
    scene.travel_to("grove", "entry")
    _settle(game, frames=80)
    leaves = [sprite for sprite in game.level.visible if isinstance(sprite, FallingLeaf)]
    assert leaves, "leaf1–leaf6 should drift in the grove"


def test_overworld_does_not_drift_grove_leaves(game):
    _settle(game, frames=40)
    assert not any(isinstance(sprite, FallingLeaf) for sprite in game.level.visible)


def test_falling_leaf_drifts_then_dies(display):
    group = pygame.sprite.Group()
    frame = pygame.Surface((8, 8))
    leaf = FallingLeaf((10.0, 10.0), (frame, frame, frame), group, (20.0, 40.0))
    leaf.update(0.1)
    assert leaf.pos.x == 12.0
    assert leaf.pos.y == 14.0
    assert leaf.alive()
    leaf.update(10.0)
    assert not leaf.alive()


def test_fade_runs_its_midpoint_once_and_then_pops(game):
    calls: list[int] = []
    game.scenes.push(FadeTransition(game, lambda: calls.append(1)))
    _settle(game, frames=60)
    assert calls == [1]
    assert not isinstance(game.scenes.top, FadeTransition)
