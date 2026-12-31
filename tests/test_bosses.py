"""Boss attack patterns: projectile, charge and phase, distinct from fodder melee."""

import pygame

from game.data import AttackPattern, load_game_data
from game.entities.enemy import Enemy
from game.fx.projectile import Projectile
from game.scenes.gameplay import GameplayScene


def _enemy(game, name: str) -> Enemy:
    return next(enemy for enemy in game.level.enemies if enemy.name == name)


def _place(player, enemy: Enemy, gap: int) -> None:
    enemy.pos.update(player.hitbox.centerx + gap, player.hitbox.centery)
    enemy.hitbox.center = (round(enemy.pos.x), round(enemy.pos.y))
    enemy.rect.center = enemy.hitbox.center


def _quiet_duel(game, name: str, gap: int = 48) -> tuple[object, Enemy]:
    """Strip other monsters so only this fight can deal damage."""
    for other in list(game.level.enemies):
        if other.name != name:
            other.kill()
    player = game.level.player
    enemy = _enemy(game, name)
    _place(player, enemy, gap)
    return player, enemy


def _enter_shrine(game) -> GameplayScene:
    scene = game.scenes.top
    assert isinstance(scene, GameplayScene)
    scene.flags.update(elder_north=True, elder_south=True)
    scene.travel_to("shrine", "entrance")
    for _ in range(30):
        game.step()
    return scene


def test_each_boss_has_a_unique_pattern_fodder_do_not():
    data = load_game_data()
    assert data.enemies.by_name["elder_north"].pattern is AttackPattern.PROJECTILE
    assert data.enemies.by_name["elder_south"].pattern is AttackPattern.CHARGE
    assert data.enemies.by_name["warden"].pattern is AttackPattern.PHASE
    assert data.enemies.by_name["warden"].summon == "spirit"
    for name in ("bamboo", "spirit", "raccoon", "squid"):
        assert data.enemies.by_name[name].pattern is AttackPattern.MELEE


def test_elder_north_fires_a_projectile_that_can_hit(game):
    player, enemy = _quiet_duel(game, "elder_north", gap=110)
    health = player.health
    shot = None
    for _ in range(8):
        game.step()
        if game.level.projectiles:
            shot = next(iter(game.level.projectiles))
            break
    assert isinstance(shot, Projectile)
    assert enemy.stats.pattern is AttackPattern.PROJECTILE
    for _ in range(40):
        game.step()
        if player.health < health:
            break
    assert player.health < health


def test_elder_north_projectile_can_be_dodged(game):
    player, enemy = _quiet_duel(game, "elder_north", gap=110)
    health = player.health
    for _ in range(8):
        game.step()
        if game.level.projectiles:
            break
    assert game.level.projectiles
    player.pos.update(player.pos.x, player.pos.y + 360)
    player.hitbox.center = (round(player.pos.x), round(player.pos.y))
    player.rect.center = player.hitbox.center
    enemy.kill()
    for _ in range(50):
        game.step()
    assert player.health == health
    assert not game.level.projectiles or not any(
        shot.hitbox.colliderect(player.hitbox) for shot in game.level.projectiles
    )


def test_elder_south_telegraphs_then_charges(game):
    player, enemy = _quiet_duel(game, "elder_south", gap=88)
    health = player.health
    for _ in range(18):
        game.step()
    assert player.health == health, "the wind-up must not damage"
    assert enemy.winding or enemy.dashing or enemy.action.name == "ATTACK"
    for _ in range(40):
        game.step()
        if player.health < health:
            break
    assert player.health < health


def test_elder_south_charge_can_be_sidestepped(game):
    player, enemy = _quiet_duel(game, "elder_south", gap=88)
    health = player.health
    for _ in range(8):
        game.step()
        if enemy.winding:
            break
    assert enemy.winding
    player.pos.update(player.pos.x, player.pos.y + 280)
    player.hitbox.center = (round(player.pos.x), round(player.pos.y))
    player.rect.center = player.hitbox.center
    for _ in range(40):
        game.step()
    assert player.health == health


def test_warden_melees_at_full_health(game):
    _enter_shrine(game)
    player, enemy = _quiet_duel(game, "warden", gap=40)
    health = player.health
    for _ in range(8):
        game.step()
        if player.health < health:
            break
    assert player.health < health
    assert not any(sprite.summoned for sprite in game.level.enemies if isinstance(sprite, Enemy))


def test_warden_phases_when_wounded(game):
    _enter_shrine(game)
    player, enemy = _quiet_duel(game, "warden", gap=40)
    enemy.health = enemy.stats.health * 0.4
    start = pygame.Vector2(enemy.hitbox.center)
    for _ in range(10):
        game.step()
        if enemy.invincible and pygame.Vector2(enemy.hitbox.center).distance_to(start) > 40:
            break
    assert enemy.invincible
    assert pygame.Vector2(enemy.hitbox.center).distance_to(start) > 40
    summons = [
        sprite for sprite in game.level.enemies if isinstance(sprite, Enemy) and sprite.summoned
    ]
    assert len(summons) == 1
    assert summons[0].name == "spirit"
    assert not summons[0].stats.unique
