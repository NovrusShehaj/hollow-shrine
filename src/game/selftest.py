"""A headless self-check for installed and packaged builds: ``hollow-shrine --smoke-test``.

P6-02 asks for every desktop build to be proven on a machine without Python. The
release workflow and the clean-container check run this against the frozen
binary: it boots the real game with SDL's dummy drivers, starts a new game, walks,
swings, casts, pauses and resumes, then travels to every area through the normal
fade. It also checks corrupted-save recovery, a settings write and a fresh App
Continue from the saved area. Any missing file or broken import raises, and the
exit code is non-zero.

The player's real save and settings are never touched: the data directory is
redirected to a temporary folder for the duration of the run.
"""

import os
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

import pygame

from game import __version__
from game.app import App
from game.logs import build_kind, logger
from game.save import DATA_DIR_ENV, load_save, save_path
from game.scenes.gameplay import GameplayScene
from game.scenes.title import TitleScene
from game.world.area import MAPS_DIR, load_area

DEFAULT_FRAMES = 240
# Generous upper bound for a scene change (title fade, area fade) in frames.
SCENE_CHANGE_FRAMES = 180


class SmokeTestError(RuntimeError):
    """The scripted session did not reach a state it expected."""


@contextmanager
def headless_scratch() -> Iterator[str]:
    """Dummy SDL drivers and a throwaway data directory, restored afterwards.

    Force a dummy display; an explicit no-device audio driver remains supported.
    """
    keys = ("SDL_VIDEODRIVER", "SDL_AUDIODRIVER", DATA_DIR_ENV)
    previous = {key: os.environ.get(key) for key in keys}
    with tempfile.TemporaryDirectory(prefix="hollow-shrine-smoke-") as scratch:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        os.environ[DATA_DIR_ENV] = scratch
        try:
            yield scratch
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def tap(app: App, key: int) -> None:
    """Press and release ``key`` across two frames, the way a player would."""
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
    app.step()
    pygame.event.post(pygame.event.Event(pygame.KEYUP, key=key))
    app.step()


def hold(app: App, key: int, frames: int) -> None:
    """Hold ``key`` down for ``frames`` frames, then let go."""
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
    for _ in range(frames):
        app.step()
    pygame.event.post(pygame.event.Event(pygame.KEYUP, key=key))
    app.step()


def play_session(app: App, frames: int = DEFAULT_FRAMES) -> list[str]:
    """Drive ``app`` from the title through every area. Returns the areas visited.

    Raises ``SmokeTestError`` if a scene change never happens, and lets any other
    error (a missing asset, a broken import) propagate.
    """
    for _ in range(5):
        app.step()
    tap(app, pygame.K_RETURN)  # New Game is selected on a fresh install
    for _ in range(SCENE_CHANGE_FRAMES):
        if isinstance(app.scenes.top, GameplayScene):
            break
        app.step()
    gameplay = app.scenes.top
    if not isinstance(gameplay, GameplayScene):
        raise SmokeTestError("New Game did not reach the gameplay scene")

    per_move = max(1, frames // 8)
    for key in (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_LEFT, pygame.K_UP):
        hold(app, key, per_move)
    for key in (pygame.K_SPACE, pygame.K_q, pygame.K_LCTRL):  # swing, next weapon, cast
        tap(app, key)
    tap(app, pygame.K_ESCAPE)  # pause
    tap(app, pygame.K_ESCAPE)  # resume
    for _ in range(per_move):
        app.step()

    visited: list[str] = []
    areas = sorted(path.parent.name for path in MAPS_DIR.glob("*/area.toml"))
    if not areas:
        raise SmokeTestError(f"No areas found under {MAPS_DIR}")
    for area_id in areas:
        spawn = next(iter(load_area(area_id).spawns))
        gameplay.travel_to(area_id, spawn)
        for _ in range(SCENE_CHANGE_FRAMES):
            app.step()
            if gameplay.area_id == area_id and app.scenes.top is gameplay:
                break
        if gameplay.area_id != area_id or app.scenes.top is not gameplay:
            raise SmokeTestError(f"Travelling to {area_id!r} did not finish")
        for _ in range(per_move):
            app.step()
        visited.append(area_id)
    if not app.running:
        raise SmokeTestError("The game stopped during the self-test")
    return visited


def check_relaunch(app: App, visited: list[str]) -> None:
    """Save through the gameplay scene, recreate the app and Continue in scratch."""
    gameplay = app.scenes.top
    if not isinstance(gameplay, GameplayScene):
        raise SmokeTestError("No gameplay scene to save at the end of the session")
    gameplay.save_now()
    progress, notice = load_save()
    if progress is None or notice or progress.area_id != visited[-1]:
        raise SmokeTestError("The scripted session could not save its final area")
    app.quit()
    pygame.quit()
    reopened = App(seed=1)
    title = reopened.scenes.top
    if not isinstance(title, TitleScene) or title.choices[title.index] != "Continue":
        raise SmokeTestError("Continue was not available after relaunch")
    if not reopened.settings.reduce_flashing:
        raise SmokeTestError("Settings were not restored after relaunch")
    tap(reopened, pygame.K_RETURN)
    for _ in range(SCENE_CHANGE_FRAMES):
        if isinstance(reopened.scenes.top, GameplayScene):
            break
        reopened.step()
    resumed = reopened.scenes.top
    if not isinstance(resumed, GameplayScene) or resumed.area_id != progress.area_id:
        raise SmokeTestError("Continue did not restore the saved area")


def run_smoke_test(frames: int = DEFAULT_FRAMES) -> int:
    """Play a short scripted session headlessly. Returns 0 on success, 1 on failure."""
    started = time.monotonic()
    # The dummy drivers only have to be set before ``pygame.init`` (inside ``App``).
    with headless_scratch():
        try:
            # Synthetic corrupt fixture, exclusively in the self-test scratch dir.
            corrupt = b"{synthetic invalid save"
            save = save_path()
            save.write_bytes(corrupt)
            app = App(seed=1)
            title = app.scenes.top
            backup = save.with_suffix(".corrupt")
            if (
                not isinstance(title, TitleScene)
                or not title.notice
                or "Continue" in title.choices
                or not backup.is_file()
                or backup.read_bytes() != corrupt
            ):
                raise SmokeTestError("Corrupt-save recovery did not preserve the fixture")
            app.apply_settings(replace(app.settings, reduce_flashing=True))
            visited = play_session(app, frames)
            check_relaunch(app, visited)
        except Exception:
            logger.exception("Smoke test failed")
            return 1
        finally:
            pygame.quit()
    logger.info(
        "Smoke test passed: The Hollow Shrine %s (%s build), areas %s, "
        "save recovery/settings/Continue, %.1f s",
        __version__,
        build_kind(),
        ", ".join(visited),
        time.monotonic() - started,
    )
    return 0
