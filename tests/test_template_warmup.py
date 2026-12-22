"""Making the catalogue's pictures at start-up must leave the machine to whoever is using it."""
import threading
from types import SimpleNamespace

import pytest

from vitruvius_hoard.template_catalog import render


class Rests(threading.Event):
    """An event whose rests take no time but are written down."""

    def __init__(self):
        super().__init__()
        self.taken = []

    def wait(self, timeout=None):
        self.taken.append(0 if self.is_set() else timeout)
        return self.is_set()


@pytest.fixture
def warmup(tmp_path, monkeypatch):
    rests, made, finished, clock = Rests(), [], threading.Event(), [0.0]
    pictures = 2 * len(render.ORIGINALS)

    def picture(services, root, id, style, width):
        clock[0] += 0.5
        made.append((id, width))
        if len(made) == pictures:
            finished.set()

    monkeypatch.setattr(render, "_hurry", rests)
    monkeypatch.setattr(render, "_warmed", set())
    monkeypatch.setattr(render, "thumbnail", picture)
    monkeypatch.setattr(render, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    services = SimpleNamespace(config=SimpleNamespace(data_dir=tmp_path), browser=SimpleNamespace(stopping=False))
    return SimpleNamespace(services=services, rests=rests, made=made, finished=finished, pictures=pictures)


def test_at_start_up_every_picture_is_followed_by_a_longer_rest(warmup):
    assert render.warm_originals(warmup.services, gentle=True)
    assert warmup.finished.wait(5)
    assert len(set(warmup.made)) == warmup.pictures
    assert warmup.rests.taken[0] == render.FIRST_REST
    assert set(warmup.rests.taken[1:]) == {0.5 * render.RESTS_PER_PICTURE}


def test_asking_for_the_pictures_makes_them_without_rests(warmup):
    assert render.warm_originals(warmup.services)
    assert warmup.finished.wait(5)
    assert len(set(warmup.made)) == warmup.pictures
    assert not any(warmup.rests.taken)


def test_asking_while_the_gentle_one_runs_ends_its_rests(warmup):
    assert render.warm_originals(warmup.services, gentle=True)
    assert render.warm_originals(warmup.services) is False
    assert warmup.rests.is_set()


def test_opening_the_catalogue_ends_the_rests(warmup):
    assert render.warm_originals(warmup.services, gentle=True)
    render.hurry()
    assert warmup.finished.wait(5)
    assert warmup.rests.is_set()
