"""Blackjack under Pennsylvania rules: strategy, Hi-Lo counting, odds and the table.

No Streamlit code here, so everything can be tested on its own (see test_engine.py).

Fixed by 58 Pa. Code Chapter 633a: the dealer stands on soft 17, you may double
any first two cards and after a split, you may surrender your first two cards,
blackjack pays 3 to 2, insurance pays 2 to 1, and the dealer checks for blackjack.
Left to each casino: how many times you can split, including aces.

A card is (rank, suit): rank 1 (ace) to 13 (king), suit 0 to 3.
Dealer upcards and card values run from 1 (ace) to 10.
Actions: H hit, S stand, D double, P split, R surrender.
"""
import random
from functools import lru_cache

UPS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 1]
NAME = {"H": "Hit", "S": "Stand", "D": "Double", "P": "Split", "R": "Surrender"}
INSURANCE_AT = 3


def val(card):
    return min(card[0], 10)


def tag(card):
    """Hi-Lo value of a card."""
    v = val(card)
    return 1 if 2 <= v <= 6 else 0 if 7 <= v <= 9 else -1


def total(cards):
    """(best total, is it soft)"""
    t = sum(val(c) for c in cards)
    soft = any(c[0] == 1 for c in cards) and t + 10 <= 21
    return (t + 10 if soft else t), soft


def is_pair(cards):
    return len(cards) == 2 and val(cards[0]) == val(cards[1])


def is_blackjack(cards):
    return len(cards) == 2 and total(cards)[0] == 21


# ---------- Basic strategy: 6 or 8 decks, Pennsylvania rules ----------
# D = double or else hit, Ds = double or else stand, Rh = surrender or else hit.

def hard_code(t, u):
    if t <= 8:
        return "H"
    if t == 9:
        return "D" if 3 <= u <= 6 else "H"
    if t == 10:
        return "D" if 2 <= u <= 9 else "H"
    if t == 11:
        return "D" if u != 1 else "H"
    if t == 12:
        return "S" if 4 <= u <= 6 else "H"
    if t <= 16:
        if 2 <= u <= 6:
            return "S"
        if (t == 16 and u in (9, 10, 1)) or (t == 15 and u == 10):
            return "Rh"
        return "H"
    return "S"


def soft_code(t, u):
    if t <= 14:
        return "D" if 5 <= u <= 6 else "H"
    if t <= 16:
        return "D" if 4 <= u <= 6 else "H"
    if t == 17:
        return "D" if 3 <= u <= 6 else "H"
    if t == 18:
        return "Ds" if 3 <= u <= 6 else "S" if u in (2, 7, 8) else "H"
    return "S"


def pair_code(v, u):
    if v in (1, 8):
        return "P"
    if v in (2, 3, 7):
        return "P" if 2 <= u <= 7 else "H"
    if v == 4:
        return "P" if 5 <= u <= 6 else "H"
    if v == 5:
        return hard_code(10, u)
    if v == 6:
        return "P" if 2 <= u <= 6 else "H"
    if v == 9:
        return "P" if 2 <= u <= 6 or u in (8, 9) else "S"
    return "S"


def code_for(kind, n, u):
    return {"h": hard_code, "s": soft_code, "p": pair_code}[kind](n, u)


def row_of(cards, can):
    """Which chart row a hand belongs to: ('h' | 's' | 'p', number)."""
    if "P" in can and is_pair(cards):
        return "p", val(cards[0])
    t, soft = total(cards)
    return ("s" if soft else "h"), t


def basic(cards, u, can):
    """Best play by the chart. can holds the extra options open: any of D, P, R."""
    kind, n = row_of(cards, can)
    if kind == "s" and n == 12:          # two aces that cannot be split again
        return "H"
    code = code_for(kind, n, u)
    if code == "Rh":
        return "R" if "R" in can else "H"
    if code[0] == "D":
        return "D" if "D" in can else "S" if code == "Ds" else "H"
    return code


# ---------- Count-based changes (Hi-Lo: the Illustrious 18 and Fab 4) ----------
# (your total, dealer card, true count, play at or above it, play below it)
DEVIATIONS = [
    (16, 10, 0, "S", "H"), (15, 10, 4, "S", "H"), (20, 5, 5, "P", "S"), (20, 6, 4, "P", "S"),
    (10, 10, 4, "D", "H"), (12, 3, 2, "S", "H"), (12, 2, 3, "S", "H"), (11, 1, 1, "D", "H"),
    (9, 2, 1, "D", "H"), (10, 1, 4, "D", "H"), (9, 7, 3, "D", "H"), (16, 9, 5, "S", "H"),
    (13, 2, -1, "S", "H"), (12, 4, 0, "S", "H"), (12, 5, -2, "S", "H"), (12, 6, -1, "S", "H"),
    (13, 3, -2, "S", "H"),
    (14, 10, 3, "R", "H"), (15, 10, 0, "R", "H"), (15, 9, 2, "R", "H"), (15, 1, 1, "R", "H"),
]


def by_count(cards, u, can, tc):
    """(best play at this true count, the count rule used or None)"""
    b = basic(cards, u, can)
    t, soft = total(cards)
    if soft:
        return b, None
    pair = val(cards[0]) if "P" in can and is_pair(cards) else 0
    rules = [d for d in DEVIATIONS if d[:2] == (t, u) and pair in ((10,) if d[3] == "P" else (0, 5))]
    for d in rules:
        if d[3] == "R" and "R" in can:
            return ("R" if tc >= d[2] else "H"), d
    if b == "R":
        return b, None
    for d in rules:
        if d[3] == "S" or (d[3] in "DP" and d[3] in can):
            return (d[3] if tc >= d[2] else d[4]), d
    return b, None


def decks_left(cards):
    """To the nearest half deck, as you would judge it by eye."""
    return max(0.5, int(cards / 26 + 0.5) / 2)


def bet_units(tc):
    f = int(tc // 1)
    return 1 if f <= 1 else {2: 2, 3: 4, 4: 6}.get(f, 8)


# ---------- Expected value per 1 bet, once the dealer has no blackjack ----------
# Card odds come from the full shoe less the cards in view, tilted to the true
# count, and are held steady while the hand plays out.

def _odds(known, tc, decks):
    n = [0.0] * 11
    for v in range(1, 11):
        per = 16 + tc * .4 if v == 10 else 4 + tc * .1 if v == 1 else 4 - tc * .1 if v <= 6 else 4
        n[v] = per * decks
    for v in known:
        n[v] -= 1
    s = sum(n)
    return [x / s for x in n]


def _add(t, soft, v):
    t += v
    if v == 1 and t + 10 <= 21:
        t, soft = t + 10, True
    if t > 21 and soft:
        t, soft = t - 10, False
    return t, soft


def _dealer(u, p):
    memo = {}

    def run(t, soft):
        if t > 21:
            return {22: 1.0}
        if t >= 17:                      # stands on every 17, soft ones included
            return {t: 1.0}
        if (t, soft) not in memo:
            out = {}
            for v in range(1, 11):
                for k, q in run(*_add(t, soft, v)).items():
                    out[k] = out.get(k, 0) + p[v] * q
            memo[t, soft] = out
        return memo[t, soft]

    bad = {1: 10, 10: 1}.get(u)          # hole card that would have made blackjack
    out, scale = {}, 1 - (p[bad] if bad else 0)
    start = _add(0, False, u)
    for v in range(1, 11):
        if v != bad:
            for k, q in run(*_add(*start, v)).items():
                out[k] = out.get(k, 0) + p[v] / scale * q
    return out


@lru_cache(maxsize=4096)
def _evs(vals, u, can, tc, decks):
    p, memo = _odds([*vals, u], tc, decks), {}
    d = _dealer(u, p)

    def stand(t):
        if t > 21:
            return -1.0
        return sum(q * (1 if k == 22 or k < t else -1 if k > t else 0) for k, q in d.items())

    def hit(t, soft):
        if (t, soft) not in memo:
            e = 0.0
            for v in range(1, 11):
                n, s = _add(t, soft, v)
                e += p[v] * (-1 if n > 21 else max(stand(n), hit(n, s)))
            memo[t, soft] = e
        return memo[t, soft]

    def double(t, soft):
        return 2 * sum(p[v] * stand(_add(t, soft, v)[0]) for v in range(1, 11))

    t, soft = total([(v, 0) for v in vals])
    out = {"H": hit(t, soft), "S": stand(t)}
    if "D" in can:
        out["D"] = double(t, soft)
    if "R" in can:
        out["R"] = -0.5
    if "P" in can and len(vals) == 2 and vals[0] == vals[1]:
        r = vals[0]
        start = _add(0, False, r)

        def one(v):
            n, s = _add(*start, v)
            return stand(n) if r == 1 else max(stand(n), hit(n, s), double(n, s))

        def each(more):                  # one split hand, allowing a re-split
            return sum(p[v] * (max(one(v), 2 * each(more - 1)) if v == r != 1 and more else one(v))
                       for v in range(1, 11))
        out["P"] = 2 * each(1)
    return out


def evs(cards, u, can, tc=0, decks=6):
    return dict(_evs(tuple(val(c) for c in cards), u, "".join(sorted(can)), tc, decks))


def insurance_ev(tc, decks=6):
    return 3 * _odds([1], tc, decks)[10] - 1


# ---------- The rule to memorise for each chart row ----------
def tip(kind, n):
    if kind == "p":
        return {
            1: "Always split aces. Each one starts a new hand at 11.",
            2: "Split twos and threes against 2 to 7. Otherwise hit.",
            3: "Split twos and threes against 2 to 7. Otherwise hit.",
            4: "Split fours only against 5 and 6. Otherwise hit.",
            5: "Never split fives. Play them as 10: double against 2 to 9, otherwise hit.",
            6: "Split sixes against 2 to 6. Otherwise hit.",
            7: "Split sevens against 2 to 7. Otherwise hit.",
            8: "Always split eights. 16 is the worst total you can hold.",
            9: "Split nines against 2 to 9, except 7. Stand against 7, 10 and ace.",
            10: "Never split tens. 20 is already a winning hand.",
        }[n]
    if kind == "s":
        if n <= 12:
            return "Aces you can’t split again count as soft 12, so hit."
        if n <= 14:
            return "Soft 13 and 14: double against 5 and 6, otherwise hit."
        if n <= 16:
            return "Soft 15 and 16: double against 4 to 6, otherwise hit."
        if n == 17:
            return "Never stand on soft 17. Double against 3 to 6, otherwise hit."
        if n == 18:
            return "Soft 18: double against 3 to 6, stand against 2, 7 and 8, and hit against 9, 10 and ace."
        return "Always stand on soft 19 or more."
    if n <= 8:
        return "Always hit 8 or less. No single card can bust you."
    return {
        9: "Double 9 against 3 to 6. Otherwise hit.",
        10: "Double 10 against 2 to 9. Otherwise hit.",
        11: "Double 11 against everything except an ace, where you hit.",
        12: "Stand on 12 against 4 to 6. Otherwise hit.",
        13: "Stand on 13 and 14 against 2 to 6, when the dealer busts most. Otherwise hit.",
        14: "Stand on 13 and 14 against 2 to 6, when the dealer busts most. Otherwise hit.",
        15: "Stand on 15 against 2 to 6. Otherwise hit, but surrender first against a 10 if you can.",
        16: "Stand on 16 against 2 to 6. Otherwise hit, but surrender first against 9, 10 and ace if you can.",
    }.get(n, "Always stand on hard 17 or more.")


# ---------- Shoe and table ----------
def new_shoe(decks, rng=random):
    shoe = [(r, s) for _ in range(decks) for s in range(4) for r in range(1, 14)]
    rng.shuffle(shoe)
    return shoe


class Table:
    """One player against the dealer. phase is 'bet', 'ins' (insurance offered) or 'play'."""

    def __init__(self, decks=6, max_hands=4, resplit_aces=False, bank=1000, rng=random):
        self.decks, self.max_hands, self.resplit_aces = decks, max_hands, resplit_aces
        self.bank, self.rng = bank, rng
        self.phase, self.rounds, self.result = "bet", 0, None
        self.dealer, self.hands, self.cur, self.hidden = [], [], 0, False
        self.shuffle()

    def shuffle(self):
        self.shoe, self.pos, self.running = new_shoe(self.decks, self.rng), 0, 0

    @property
    def shuffle_due(self):
        return self.pos > len(self.shoe) * .75

    @property
    def left(self):
        """Cards you have not seen, the dealer's hole card included."""
        return len(self.shoe) - self.pos + (1 if self.hidden else 0)

    @property
    def true(self):
        return self.running / decks_left(self.left)

    def draw(self, seen=True):
        c = self.shoe[self.pos]
        self.pos += 1
        if seen:
            self.running += tag(c)
        return c

    def deal(self, bet):
        if self.phase != "bet" or bet > self.bank:
            return
        self.fresh = self.shuffle_due or self.pos == 0
        if self.shuffle_due:
            self.shuffle()
        self.bank -= bet
        self.stake, self.insured, self.result, self.cur = bet, 0, None, 0
        a, up, b, hole = self.draw(), self.draw(), self.draw(), self.draw(seen=False)
        self.dealer, self.hidden = [up, hole], True
        self.hands = [dict(cards=[a, b], bet=bet, split=False, done=False, gone=False, res="")]
        if val(up) == 1:
            self.phase = "ins"
        else:
            self._check()

    def insure(self, yes):
        if self.phase != "ins":
            return
        if yes:
            self.insured = min(self.stake / 2, self.bank)
            self.bank -= self.insured
        self._check()

    def _check(self):
        self.phase = "play"
        if is_blackjack(self.dealer) or is_blackjack(self.hands[0]["cards"]):
            self._finish()
        else:
            self._advance()

    def _split_ace(self, h):
        return h["split"] and h["cards"][0][0] == 1

    def _can_split(self, h):
        return (is_pair(h["cards"]) and self.bank >= h["bet"] and len(self.hands) < self.max_hands
                and (not self._split_ace(h) or self.resplit_aces))

    def options(self):
        """Every action open on the current hand."""
        h = self.hands[self.cur]
        if self._split_ace(h):           # one card each, so only a re-split is left
            return "SP" if self._can_split(h) else "S"
        out, first = "HS", len(h["cards"]) == 2
        if first and self.bank >= h["bet"]:
            out += "D"
        if self._can_split(h):
            out += "P"
        if first and not h["split"]:
            out += "R"
        return out

    def advice(self, count=False):
        h, u = self.hands[self.cur], val(self.dealer[0])
        if count:
            return by_count(h["cards"], u, self.options(), self.true)
        return basic(h["cards"], u, self.options()), None

    def act(self, a):
        if self.phase != "play" or a not in self.options():
            return
        h = self.hands[self.cur]
        if a == "H":
            h["cards"].append(self.draw())
        elif a == "S":
            h["done"] = True
        elif a == "D":
            self.bank -= h["bet"]
            h["bet"] *= 2
            h["cards"].append(self.draw())
            h["done"] = True
        elif a == "R":
            h["gone"] = h["done"] = True
        elif a == "P":
            self.bank -= h["bet"]
            self.hands[self.cur:self.cur + 1] = [
                dict(cards=[c], bet=h["bet"], split=True, done=False, gone=False, res="") for c in h["cards"]]
        self._advance()

    def _advance(self):
        while self.cur < len(self.hands):
            h = self.hands[self.cur]
            if len(h["cards"]) == 1:
                h["cards"].append(self.draw())
            if total(h["cards"])[0] >= 21 or (self._split_ace(h) and not self._can_split(h)):
                h["done"] = True
            if not h["done"]:
                return
            self.cur += 1
        self._finish()

    def _finish(self):
        self.hidden = False
        self.running += tag(self.dealer[1])
        dealer_bj = is_blackjack(self.dealer)

        def natural(h):
            return not h["split"] and is_blackjack(h["cards"])

        if not dealer_bj and any(not h["gone"] and total(h["cards"])[0] <= 21 and not natural(h) for h in self.hands):
            while total(self.dealer)[0] < 17:
                self.dealer.append(self.draw())
        dt, back, staked = total(self.dealer)[0], 0, self.insured
        for h in self.hands:
            t = total(h["cards"])[0]
            if h["gone"]:
                pay, h["res"] = .5, "Surrendered"
            elif t > 21:
                pay, h["res"] = 0, "Bust"
            elif natural(h) and not dealer_bj:
                pay, h["res"] = 2.5, "Blackjack"
            elif dealer_bj and not natural(h):
                pay, h["res"] = 0, "Lost"
            elif dt > 21 or t > dt:
                pay, h["res"] = 2, "Won"
            elif t == dt:
                pay, h["res"] = 1, "Push"
            else:
                pay, h["res"] = 0, "Lost"
            back += pay * h["bet"]
            staked += h["bet"]
        if self.insured and dealer_bj:
            back += self.insured * 3
        self.bank += back
        self.result, self.phase = back - staked, "bet"
        self.rounds += 1
