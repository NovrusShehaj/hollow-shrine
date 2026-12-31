"""Dialogue: loading, page selection by quest flags, and talking to NPCs."""

import pygame
from tests.test_progress import _choose, _new_app

from game.dialogue import DialogueError, load_dialogue, wrap
from game.scenes.dialogue import DialogueScene
from game.scenes.gameplay import GameplayScene

VALID = """
[[pages]]
text = "First."
requires = ["flag_a"]
sets = "read_first"

[[pages]]
text = "Fallback."
"""


def _write(tmp_path, body: str):
    (tmp_path / "keeper.toml").write_text(body, encoding="utf-8")
    return tmp_path


def test_forager_dialogue_loads_with_pages_in_priority_order():
    dialogue = load_dialogue("forager")
    assert dialogue.name == "forager"
    assert len(dialogue.pages) >= 3
    assert dialogue.pages[-1].requires == ()
    assert dialogue.pages[-1].sets == "met_forager"
    assert "met_forager" in dialogue.pages[1].requires
    assert dialogue.pages[1].requires == ("met_forager",)
    assert dialogue.pages[0].requires == ("elder_south", "met_forager")
    assert dialogue.pages[0].sets == "forager_pointed_north"


def test_forager_pages_follow_the_flags_the_earlier_pages_set():
    dialogue = load_dialogue("forager")
    first = dialogue.page_for({})
    assert first.sets == "met_forager"
    second = dialogue.page_for({first.sets: True})
    assert second.requires == (first.sets,)
    assert "south" in second.text and "pair waits" in second.text
    third = dialogue.page_for({first.sets: True, "elder_south": True})
    assert "northern" in third.text
    assert third.sets == "forager_pointed_north"


def test_every_forager_page_is_reachable_for_some_flag_combination():
    dialogue = load_dialogue("forager")
    flags = ["met_forager", "forager_asked_south", "forager_pointed_north", "elder_south"]
    seen = set()
    for mask in range(1 << len(flags)):
        state = {flag: bool(mask >> index & 1) for index, flag in enumerate(flags)}
        seen.add(dialogue.page_for(state).text)
    assert seen == {page.text for page in dialogue.pages}


def test_keeper_dialogue_loads_with_pages_in_priority_order():
    dialogue = load_dialogue("keeper")
    assert dialogue.name == "keeper"
    assert len(dialogue.pages) == 6
    assert dialogue.pages[0].requires == ("warden",)
    assert dialogue.pages[-1].requires == ()
    assert dialogue.pages[-1].sets == "met_keeper"


def test_first_matching_page_wins():
    dialogue = load_dialogue("keeper")
    assert dialogue.page_for({}).sets == "met_keeper"
    assert dialogue.page_for({"met_keeper": True}).sets == "told_of_elders"
    assert dialogue.page_for({"elder_north": True}).text.startswith("The northern Elder")
    assert dialogue.page_for({"elder_south": True}).text.startswith("The southern Elder")
    both = dialogue.page_for({"elder_north": True, "elder_south": True})
    assert both.sets == "told_of_shrine"
    assert dialogue.page_for({"warden": True}).text.startswith("The shrine is open")


def test_every_page_is_reachable_for_some_flag_combination():
    """No page in the shipped dialogue is dead: each one is the answer to some state."""
    dialogue = load_dialogue("keeper")
    flags = [
        "met_keeper",
        "told_of_elders",
        "told_of_shrine",
        "elder_north",
        "elder_south",
        "warden",
    ]
    seen = set()
    for mask in range(1 << len(flags)):
        state = {flag: bool(mask >> index & 1) for index, flag in enumerate(flags)}
        seen.add(dialogue.page_for(state).text)
    assert seen == {page.text for page in dialogue.pages}


def test_missing_dialogue_is_rejected(tmp_path):
    try:
        load_dialogue("nobody", _write(tmp_path, VALID))
    except DialogueError as error:
        assert "Missing dialogue" in str(error)
    else:
        raise AssertionError("expected DialogueError")


def test_dialogue_with_no_pages_is_rejected(tmp_path):
    try:
        load_dialogue("keeper", _write(tmp_path, "# a file with no pages at all\n"))
    except DialogueError as error:
        assert "at least one" in str(error)
    else:
        raise AssertionError("expected DialogueError")


def test_last_page_must_be_a_fallback(tmp_path):
    body = '[[pages]]\ntext = "Only."\nrequires = ["never"]\n'
    try:
        load_dialogue("keeper", _write(tmp_path, body))
    except DialogueError as error:
        assert "must not have" in str(error)
    else:
        raise AssertionError("expected DialogueError")


def test_unknown_keys_and_bad_types_are_rejected(tmp_path):
    for body, message in (
        ('extra = 1\n[[pages]]\ntext = "x"\n', "unknown keys"),
        ('[[pages]]\ntext = "x"\nwho = "y"\n', "unknown keys"),
        ('[[pages]]\ntext = ""\n', "non-empty"),
        ('[[pages]]\ntext = "x"\nrequires = "flag"\n', "list of flag names"),
    ):
        try:
            load_dialogue("keeper", _write(tmp_path, body))
        except DialogueError as error:
            assert message in str(error), body
        else:
            raise AssertionError(f"expected DialogueError for {body!r}")


def test_wrap_breaks_on_word_boundaries(display):
    font = pygame.font.Font(None, 20)
    lines = wrap("the quick brown fox jumps over the lazy dog", font, 120)
    assert len(lines) > 1
    assert " ".join(lines) == "the quick brown fox jumps over the lazy dog"
    assert all(font.size(line)[0] <= 120 for line in lines)
    assert wrap("", font, 120) == []


def _in_grove(display, fake_keys, fake_clock, tmp_path, monkeypatch):
    app = _new_app(display, fake_keys, fake_clock, tmp_path, monkeypatch)
    _choose(fake_keys, app, "New Game")
    scene = app.scenes.top
    assert isinstance(scene, GameplayScene)
    scene.travel_to("grove", "entry")
    for _ in range(30):
        app.step()
    return app, scene


def _stand(scene, col: int, row: int) -> None:
    player = scene.level.player
    player.pos.update(col * 64 + 32, row * 64 + 32)
    player.hitbox.center = (round(player.pos.x), round(player.pos.y))
    player.rect.center = player.hitbox.center


def test_keeper_is_found_only_inside_their_standing_area(
    display, fake_keys, fake_clock, tmp_path, monkeypatch
):
    app, scene = _in_grove(display, fake_keys, fake_clock, tmp_path, monkeypatch)
    assert scene.level.npc_here() is None, "the grove entry is outside the Keeper's area"
    _stand(scene, 4, 4)
    npc = scene.level.npc_here()
    assert npc is not None and npc.name == "Keeper"


def test_talking_types_the_text_and_sets_a_flag(
    display, fake_keys, fake_clock, tmp_path, monkeypatch
):
    app, scene = _in_grove(display, fake_keys, fake_clock, tmp_path, monkeypatch)
    _stand(scene, 4, 4)
    fake_keys.press(pygame.K_f)
    app.step()
    fake_keys.release(pygame.K_f)
    box = app.scenes.top
    assert isinstance(box, DialogueScene)
    assert box.speaker == "Keeper"
    assert scene.flags == {"met_keeper": True}, "reading the page sets its flag"
    assert (tmp_path / "save.json").exists(), "talking saves the quest flag"

    assert not box.finished_typing
    for _ in range(120):
        app.step()
    assert box.finished_typing


def test_confirm_completes_the_line_then_closes(
    display, fake_keys, fake_clock, tmp_path, monkeypatch
):
    app, scene = _in_grove(display, fake_keys, fake_clock, tmp_path, monkeypatch)
    _stand(scene, 4, 4)
    fake_keys.press(pygame.K_f)
    app.step()
    fake_keys.release(pygame.K_f)
    app.step()
    box = app.scenes.top
    assert isinstance(box, DialogueScene)

    fake_keys.press(pygame.K_RETURN)
    app.step()
    fake_keys.release(pygame.K_RETURN)
    app.step()
    assert box.finished_typing, "the first confirm completes the line"
    assert app.scenes.top is box

    fake_keys.press(pygame.K_RETURN)
    app.step()
    fake_keys.release(pygame.K_RETURN)
    assert app.scenes.top is scene, "the second confirm closes the box"


def test_dialogue_freezes_gameplay_while_open(
    display, fake_keys, fake_clock, tmp_path, monkeypatch
):
    app, scene = _in_grove(display, fake_keys, fake_clock, tmp_path, monkeypatch)
    _stand(scene, 4, 4)
    fake_keys.press(pygame.K_f)
    app.step()
    fake_keys.release(pygame.K_f)
    app.step()
    before = tuple(scene.level.player.pos)
    fake_keys.press(pygame.K_RIGHT)
    for _ in range(10):
        app.step()
    fake_keys.release(pygame.K_RIGHT)
    assert tuple(scene.level.player.pos) == before, "the world must not move during dialogue"


def test_keeper_tracks_the_players_progress(display, fake_keys, fake_clock, tmp_path, monkeypatch):
    app, scene = _in_grove(display, fake_keys, fake_clock, tmp_path, monkeypatch)
    _stand(scene, 4, 4)

    def talk() -> str:
        fake_keys.press(pygame.K_f)
        app.step()
        fake_keys.release(pygame.K_f)
        app.step()
        box = app.scenes.top
        assert isinstance(box, DialogueScene)
        text = box.page.text
        for _ in range(2):
            fake_keys.press(pygame.K_RETURN)
            app.step()
            fake_keys.release(pygame.K_RETURN)
            app.step()
        return text

    assert talk().startswith("So the Wanderer returns")
    assert talk().startswith("Two Elders guarded")
    scene.flags["elder_north"] = True
    assert talk().startswith("The northern Elder has fallen")
    scene.flags["elder_south"] = True
    assert talk().startswith("Both Elders rest now")
    assert scene.flags["told_of_shrine"] is True
    scene.flags["warden"] = True
    assert talk().startswith("The shrine is open")


def test_quest_flags_survive_a_reload(display, fake_keys, fake_clock, tmp_path, monkeypatch):
    app, scene = _in_grove(display, fake_keys, fake_clock, tmp_path, monkeypatch)
    _stand(scene, 4, 4)
    fake_keys.press(pygame.K_f)
    app.step()
    fake_keys.release(pygame.K_f)
    assert scene.flags == {"met_keeper": True}

    app2 = _new_app(display, fake_keys, fake_clock, tmp_path, monkeypatch)
    _choose(fake_keys, app2, "Continue")
    scene2 = app2.scenes.top
    assert isinstance(scene2, GameplayScene)
    assert scene2.flags == {"met_keeper": True}


def test_talking_to_the_forager_advances_the_chain(game, fake_keys):
    scene = game.scenes.top
    assert isinstance(scene, GameplayScene)
    assert scene.level.npc_here() is None, "the start spawn must stay clear of the Forager"
    _stand(scene, 35, 18)
    npc = scene.level.npc_here()
    assert npc is not None and npc.name == "Forager"

    def talk() -> str:
        fake_keys.press(pygame.K_f)
        game.step()
        fake_keys.release(pygame.K_f)
        game.step()
        box = game.scenes.top
        assert isinstance(box, DialogueScene)
        text = box.page.text
        for _ in range(2):
            fake_keys.press(pygame.K_RETURN)
            game.step()
            fake_keys.release(pygame.K_RETURN)
            game.step()
        return text

    assert talk().startswith("A forager, not a fighter")
    assert scene.flags["met_forager"] is True
    assert talk().startswith("I will not walk south")
    assert scene.flags["forager_asked_south"] is True
    scene.flags["elder_south"] = True
    assert "northern one" in talk()
    assert scene.flags["forager_pointed_north"] is True
