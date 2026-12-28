"""Run with: python -m pytest -q"""
import random
from collections import defaultdict

import pytest
import engine as E

C = lambda *ranks: [(r, 0) for r in ranks]


def hands(kind, n):
    """Every two-card hand in a chart row, with how often it comes up."""
    if kind == "p":
        return [(C(n, n), 1)]
    if kind == "s":
        return [(C(1, n - 11), 1)]
    return [(C(a, n - a), 4 if n - a == 10 else 1) for a in range(2, 11) if a < n - a <= 10]


ROWS = [("h", t) for t in range(5, 20)] + [("s", t) for t in range(13, 21)] + [("p", v) for v in range(1, 11)]


@pytest.mark.parametrize("decks", [6, 8])
@pytest.mark.parametrize("can", ["DPR", "DP", "P", "D", ""])
def test_chart_is_the_best_play(decks, can):
    wrong = []
    for kind, n in ROWS:
        if kind == "p" and "P" not in can:
            continue
        for u in E.UPS:
            ev = defaultdict(float)
            for cards, w in hands(kind, n):
                for a, e in E.evs(cards, u, can, decks=decks).items():
                    ev[a] += w * e
            best, play = max(ev, key=ev.get), E.basic(hands(kind, n)[0][0], u, can)
            # Too close for this method with 8 decks; test_exact.py settles it.
            if best != play and (decks, kind, n, u) != (8, "s", 13, 5):
                wrong.append((kind, n, u, play, best, ev[best] - ev[play]))
    assert not wrong


@pytest.mark.parametrize("d", E.DEVIATIONS)
def test_count_rules_sit_where_the_play_flips(d):
    t, u, idx, hi, lo = d
    hs = [(C(10, 10), 1)] if hi == "P" else hands("h", t)

    def gap(tc):
        return sum(w * (e[hi] - e[lo]) for c, w in hs for e in [E.evs(c, u, "DPR", tc)])
    flip = next(x / 10 for x in range(-120, 121) if gap(x / 10) >= 0)
    assert abs(flip - idx) <= 1.3


def test_insurance_breaks_even_near_three():
    assert E.insurance_ev(2.5) < 0 < E.insurance_ev(3.5)


def test_pennsylvania_specifics():
    assert E.basic(C(10, 7), 1, "DR") == "S"        # no surrender with 17: dealer stands on soft 17
    assert E.basic(C(8, 8), 1, "DPR") == "P"
    assert E.basic(C(6, 5), 1, "DR") == "H"
    assert E.basic(C(1, 7), 2, "DR") == "S"
    assert E.basic(C(1, 8), 6, "DR") == "S"
    assert E.basic(C(10, 5), 1, "DR") == "H"
    assert E.basic(C(2, 2), 2, "DPR") == "P"        # because you can double after a split


def test_count_play_choices():
    assert E.by_count(C(10, 4, 2), 10, "", 0)[0] == "S"
    assert E.by_count(C(10, 4, 2), 10, "", -1)[0] == "H"
    assert E.by_count(C(10, 6), 10, "DR", 9)[0] == "R"
    assert E.by_count(C(10, 5), 10, "DR", -1)[0] == "H"
    assert E.by_count(C(13, 12), 6, "DPR", 4)[0] == "P"
    assert E.by_count(C(13, 12), 6, "D", 9)[0] == "S"
    assert E.by_count(C(6, 6), 2, "DPR", 5)[0] == "P"
    assert E.by_count(C(5, 5), 10, "DPR", 4)[0] == "D"


def rig(t, *ranks):
    """Stack the shoe: player, dealer up, player, dealer hole, then draws."""
    t.shoe, t.pos, t.running = [(r, 0) for r in ranks] + E.new_shoe(6), 0, 0
    return t


def test_dealer_stands_on_soft_17():
    t = rig(E.Table(), 10, 6, 8, 1, 5)
    t.deal(10); t.act("S")
    assert len(t.dealer) == 2 and t.result == 10


def test_payouts():
    t = rig(E.Table(), 1, 5, 13, 9); t.deal(10)
    assert t.result == 15
    t = rig(E.Table(), 10, 9, 6, 8); t.deal(10); t.act("R")
    assert t.result == -5
    t = rig(E.Table(), 10, 1, 9, 13); t.deal(10); t.insure(True)
    assert t.result == 0
    t = rig(E.Table(), 1, 1, 13, 13); t.deal(10); t.insure(True)
    assert t.result == 10                            # same as even money


def test_split_then_double():
    t = rig(E.Table(), 8, 6, 8, 10, 3, 10, 10, 10)   # 8+3 doubled to 21, 8+10 stands, dealer busts
    t.deal(10); t.act("P")
    assert "D" in t.options() and "R" not in t.options()
    t.act("D"); t.act("S")
    assert t.result == 30 and t.bank == 1030


def test_split_aces_and_the_casino_options():
    t = rig(E.Table(), 1, 6, 1, 10, 1, 9, 10); t.deal(10); t.act("P")
    assert t.phase == "bet" and len(t.hands) == 2
    t = rig(E.Table(resplit_aces=True), 1, 6, 1, 10, 1, 9, 5, 7, 10); t.deal(10); t.act("P")
    assert t.options() == "SP" and t.advice()[0] == "P"
    t.act("P")
    assert len(t.hands) == 3 and t.phase == "bet"
    t = rig(E.Table(max_hands=2), 8, 6, 8, 10, 8); t.deal(10); t.act("P")
    assert "P" not in t.options()


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_many_hands_of_perfect_play(seed):
    """The books balance every hand, and the house edge is small, as published for these rules."""
    t = E.Table(bank=10**9, rng=random.Random(seed))
    n, net, start = 400_000, 0, t.bank
    for i in range(n):
        t.deal(10)
        t.insure(False)
        while t.phase == "play":
            t.act(t.advice()[0])
        net += t.result
        if i < 20_000:
            assert t.running == sum(E.tag(c) for c in t.shoe[:t.pos])
            assert t.bank - start == net
    edge = -net / (10 * n) * 100
    print(f"house edge {edge:.2f}%")
    assert -0.2 < edge < 0.9                         # 400,000 hands pin it to about 0.4 either way
