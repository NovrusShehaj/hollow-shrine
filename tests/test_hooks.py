"""Per-area mechanical hooks: grove cover, overworld day/night, shrine seals."""

import pygame
from tests.test_tilemap import VALID, _write_area

from game.entities.enemy import Enemy
from game.entities.entity import Action
from game.scenes.dialogue import DialogueScene
from game.scenes.fade import FadeTransition
from game.scenes.gameplay import GameplayScene
from game.world.area import AreaError, load_area


def _gameplay(game) -> GameplayScene:
    scene = game.scenes.top
    assert isinstance(scene, GameplayScene)
    return scene


def _stand(game, col: int, row: int) -> None:
    player = game.level.player
    player.pos.update(col * 64 + 32, row * 64 + 32)
    player.hitbox.center = (round(player.pos.x), round(player.pos.y))
    player.rect.center = player.hitbox.center


def _settle(game, frames: int = 30) -> None:
    for _ in range(frames):
        game.step()


def _bamboo(game) -> Enemy:
    return next(enemy for enemy in game.level.enemies if enemy.name == "bamboo")


def _park_bamboo(bamboo: Enemy, col: int, row: int) -> None:
    bamboo.pos.update(col * 64 + 32, row * 64 + 32)
    bamboo.hitbox.center = (round(bamboo.pos.x), round(bamboo.pos.y))
    bamboo.rect.center = bamboo.hitbox.center
    bamboo.direction.update(0, 0)
    bamboo.action = Action.IDLE


def test_area_sidecars_declare_one_hook_each():
    grove = load_area("grove")
    overworld = load_area("overworld")
    shrine = load_area("shrine")
    assert grove.grass is not None and grove.grass.cover
    assert grove.day_night is None and grove.gate is None
    assert overworld.day_night is not None
    assert overworld.grass is None and overworld.seals == ()
    assert len(shrine.seals) >= 3
    assert shrine.gate is not None
    assert shrine.day_night is None and shrine.grass is None


def test_gate_without_seals_is_rejected(tmp_path):
    _write_area(tmp_path, VALID + "\n[gate]\nrow = 0\n")
    try:
        load_area("test", tmp_path)
    except AreaError as error:
        assert "seals" in str(error)
    else:
        raise AssertionError("expected AreaError")


def test_grove_grass_hides_the_player_from_notice(game):
    scene = _gameplay(game)
    scene.travel_to("grove", "entry")
    _settle(game)
    bamboo = _bamboo(game)
    _park_bamboo(bamboo, 8, 7)
    _stand(game, 9, 4)
    game.step()
    assert not game.level._player_in_cover()
    assert bamboo.action.name == "MOVE"
    _park_bamboo(bamboo, 8, 7)
    _stand(game, 8, 4)
    game.step()
    assert game.level._player_in_cover()
    assert bamboo.player_hidden
    assert bamboo.action.name == "IDLE"


def test_cutting_grove_grass_can_drop_a_pickup(game, monkeypatch):
    scene = _gameplay(game)
    scene.travel_to("grove", "entry")
    _settle(game)
    rolls = iter((0.9, 0.0))
    monkeypatch.setattr("game.world.level.random", lambda: next(rolls))
    grasses = [
        sprite for sprite in game.level.attackables if getattr(sprite, "sprite_type", "") == "grass"
    ]
    grass = grasses[0]
    game.level._cut_grass(grass)
    assert not grass.alive()
    assert list(game.level.pickups)


def test_overworld_night_extends_notice_radius(game):
    scene = _gameplay(game)
    player = scene.level.player
    bamboo = _bamboo(game)
    # 300 px is outside the day notice (260) and inside night notice (364).
    bamboo.pos.update(player.hitbox.centerx + 300, player.hitbox.centery)
    bamboo.hitbox.center = (round(bamboo.pos.x), round(bamboo.pos.y))
    bamboo.rect.center = bamboo.hitbox.center
    for _ in range(6):
        game.step()
    assert bamboo.action.name == "IDLE"
    scene.play_time_s = 70
    scene.level.play_time_s = 70
    assert scene.level.is_night
    for _ in range(6):
        game.step()
    assert bamboo.notice_scale == 1.4
    assert bamboo.action.name == "MOVE"


def test_shrine_gate_blocks_until_the_seals_are_lit(game, fake_keys):
    scene = _gameplay(game)
    scene.flags.update(elder_north=True, elder_south=True)
    scene.travel_to("shrine", "entrance")
    _settle(game)
    assert scene.level._gate_tiles
    _stand(game, 7, 7)
    start_y = scene.level.player.pos.y
    fake_keys.press(pygame.K_UP)
    for _ in range(25):
        game.step()
    fake_keys.release(pygame.K_UP)
    assert scene.level.player.pos.y <= start_y + 8
    assert scene.level._player_tile()[1] >= 6

    _stand(game, 7, 10)
    fake_keys.press(pygame.K_f)
    game.step()
    fake_keys.release(pygame.K_f)
    box = game.scenes.top
    assert isinstance(box, DialogueScene)
    assert box.speaker == "Seal"
    assert scene.flags["shrine_seal_threshold"] is True
    for _ in range(2):
        fake_keys.press(pygame.K_RETURN)
        game.step()
        fake_keys.release(pygame.K_RETURN)
        game.step()

    scene.flags.update(shrine_seal_sw=True, shrine_seal_se=True)
    scene.level.refresh_gate()
    assert scene.level.seals_complete()
    assert not scene.level._gate_tiles
    _stand(game, 7, 7)
    fake_keys.press(pygame.K_UP)
    for _ in range(40):
        game.step()
    fake_keys.release(pygame.K_UP)
    assert scene.level._player_tile()[1] < 6


def test_shrine_gate_skips_a_player_already_in_the_inner_hall(game):
    scene = _gameplay(game)
    scene.flags.update(elder_north=True, elder_south=True)
    scene.travel_to("shrine", "altar")
    _settle(game)
    assert not isinstance(game.scenes.top, FadeTransition)
    assert scene.level._player_tile()[1] < 6
    assert not scene.level._gate_tiles
