"""Clicks through every page of the app. Run with: python -m pytest -q test_app.py"""
import random

import pytest
from streamlit.testing.v1 import AppTest

import engine as E


def start(page, **opts):
    at = AppTest.from_file("app.py", default_timeout=30).run()
    at.session_state.opts.update(auto=False, **opts)
    at.sidebar.radio(key="page").set_value(page).run()
    assert not at.exception
    return at


def press(at, label):
    next(b for b in at.button if b.label == label and not b.disabled).click().run()
    assert not at.exception


def text(at):
    return " ".join(m.value for m in at.markdown)


def test_strategy():
    at = start("Strategy")
    for i in range(12):
        q = at.session_state.q
        a = q["right"] if i % 3 else random.choice([x for x in q["can"] if x != q["right"]])
        at.button(key=f"q_{a}").click().run()
        assert not at.exception
        assert ("Right: " in text(at)) == (a == q["right"])
        press(at, "Next hand")
    assert at.session_state.stats["strat"]["ok"] == 8
    at.radio(key="w_filter").set_value("missed").run()
    assert not at.exception
    q = at.session_state.q
    assert f"{q['kind']}{q['n']}v{q['u']}" in at.session_state.debt


def test_card_values():
    at = start("Card values")
    for _ in range(5):
        at.button(key=f"v{E.tag(at.session_state.g['card'])}").click().run()
    assert not at.exception and at.session_state.stats["values"]["ok"] == 5


@pytest.mark.parametrize("size,shown,pace", [(51, 3, 0.0), (20, 1, 0.0), (10, 2, 0.6)])
def test_running_count(size, shown, pace):
    at = start("Running count", size=size, at=shown, pace=pace)
    press(at, "Start")
    while at.session_state.k["phase"] == "run":
        press(at, "Next")
    k = at.session_state.k
    at.number_input[0].set_value(sum(map(E.tag, k["cards"])))
    press(at, "Check")
    assert at.session_state.k["phase"] == "done" and at.session_state.stats["running"]["ok"] == 1
    if size == 51:
        assert at.session_state.k["sum"] == -E.tag(k["hidden"])


def test_true_count():
    at = start("True count")
    for wrong in (0, 1):
        x = at.session_state.x
        at.number_input[0].set_value(int(x["rc"] // x["left"]) + 50 * wrong)
        press(at, "Check")
        press(at, "Next one")
    assert at.session_state.stats["true"] == dict(n=2, ok=1, run=0, best=1)


def test_playing_the_count():
    at = start("Playing the count")
    for _ in range(12):
        v = at.session_state.v
        press(at, dict(Y="Take insurance", N="No insurance", **E.NAME)[v["right"]])
        press(at, "Next hand")
    assert at.session_state.stats["dev"]["ok"] == 12


def test_table_and_settings():
    at = start("Table", dev=True, peek=True, quiz=3)
    for _ in range(15):
        press(at, "Shuffle and deal" if at.session_state.t.shuffle_due else "Deal")
        t = at.session_state.t
        if t.phase == "ins":
            press(at, next(b.label for b in at.button if b.label in ("No thanks", "No insurance")))
        while at.session_state.t.phase == "play":
            press(at, E.NAME[at.session_state.t.advice(True)[0]])
        if at.session_state.quiz:
            at.number_input[0].set_value(at.session_state.t.running)
            press(at, "Check")
    assert at.session_state.t.rounds == 15 and at.session_state.stats["running"] == dict(n=5, ok=5, run=5, best=5)
    assert at.session_state.bank == at.session_state.t.bank
    at.radio(key="w_decks").set_value(8).run()
    assert not at.exception and len(at.session_state.t.shoe) == 416


def test_charts():
    assert "Hard totals" in text(start("Charts"))
