"""Blackjack trainer for Pennsylvania casinos. Run with: streamlit run app.py"""
import inspect
import json
import math
import random
import time
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import engine as E

RANK = ["", "A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUIT = [s + "\uFE0E" for s in "♠♥♦♣"]
SS = st.session_state
# Newer Streamlit renamed the full-width setting.
WIDE = {"width": "stretch"} if "width" in inspect.signature(st.button).parameters else {"use_container_width": True}


# ---------- Saved progress ----------
browser_storage = components.declare_component("browser_storage", path=str(Path(__file__).with_name("browser_storage")))


def load(saved=None):
    """Start with defaults, then lay any saved progress over them."""
    SS.stats, SS.debt, SS.bank = {}, {}, 1000
    SS.opts = dict(decks=6, max_hands=4, rsa=False, filter="all", auto=True, size=20, at=1, pace=0.0,
                   marks=True, peek=False, dev=False, quiz=3, bet=10)
    try:
        old = json.loads(saved or "{}")
        SS.stats = {k: {f: int(v[f]) for f in ("n", "ok", "run", "best")} for k, v in old.get("stats", {}).items()}
        SS.debt = {k: int(v) for k, v in old.get("debt", {}).items()}
        SS.bank = float(old.get("bank", 1000))
        SS.opts.update({k: v for k, v in old.get("opts", {}).items() if type(v) is type(SS.opts.get(k))})
    except (ValueError, KeyError, TypeError, AttributeError):
        pass                                # unreadable, so keep what loaded


def sync():
    """Keep progress in the visitor's own browser, so it survives reloads and nobody shares scores."""
    ready = SS.get("synced", False)
    data = json.dumps(dict(stats=SS.stats, debt=SS.debt, bank=SS.bank, opts=SS.opts)) if ready else None
    saved = browser_storage(save=data, default=None, key="browser_storage")
    if saved and not ready:
        SS.synced = True
        if not SS.stats:                    # nothing played in the moment before this arrived
            load(saved)
            for k in [k for k in SS if k in ("q", "t", "x") or str(k).startswith("w_")]:
                del SS[k]
            st.rerun()


def score(key, ok):
    s = SS.stats.setdefault(key, dict(n=0, ok=0, run=0, best=0))
    s["n"] += 1
    s["ok"] += ok
    s["run"] = s["run"] + 1 if ok else 0
    s["best"] = max(s["best"], s["run"])


# ---------- Small pieces ----------
def html(s):
    st.markdown(s, unsafe_allow_html=True)


def sign(n):
    n = int(n) if float(n).is_integer() else n
    return f"+{n}" if n > 0 else f"−{abs(n)}" if n < 0 else "0"


def money(x):
    return f"${x:,.0f}" if float(x).is_integer() else f"${x:,.2f}"


def up_name(u):
    return "an ace" if u == 1 else "an 8" if u == 8 else f"a {u}"


def total_text(cards):
    t, soft = E.total(cards)
    return "Blackjack" if E.is_blackjack(cards) else f"Soft {t}" if soft else str(t)


def hand_name(cards, can=""):
    if "P" in can and E.is_pair(cards):
        v = E.val(cards[0])
        return "a pair of " + ("aces" if v == 1 else f"{v}s")
    return total_text(cards).lower()


def suited(v):
    return (v if v < 10 else random.randint(10, 13), random.randrange(4))


def card(c):
    r, s = c
    cls = ("red " if s in (1, 2) else "") + ("face" if r > 10 else "")
    return f'<div class="card {cls}"><b>{RANK[r]}<i>{SUIT[s]}</i></b><i>{SUIT[s]}</i></div>'


BACK = '<div class="card back"></div>'


def hand(cards, hide=False):
    return '<div class="hand">' + "".join(BACK if hide and i == 1 else card(c) for i, c in enumerate(cards)) + "</div>"


ARC = ('<svg class="arc" viewBox="0 0 560 74"><path id="arcp" d="M20 12Q280 74 540 12" fill="none"></path>'
       '<text font-size="30" font-weight="700" letter-spacing="2"><textPath href="#arcp" startOffset="50%">BLACKJACK PAYS 3 TO 2</textPath></text>'
       '<text x="280" y="72" font-size="17" style="fill:#fff">Dealer stands on soft 17</text></svg>')


def felt(inner):
    html(f'<div class="felt">{inner}</div>')


def verdict(ok, text):
    html(f'<p class="verdict {"good" if ok else "bad"}">{text}</p>')


def stat_line(key, one, many):
    s = SS.stats.get(key)
    if s:
        html(f'<div class="stats"><span><b>{round(s["ok"] / s["n"] * 100)}%</b> right</span><span><b>{s["n"]}</b> {one if s["n"] == 1 else many}</span>'
             f'<span><b>{s["run"]}</b> in a row</span><span><b>{s["best"]}</b> best run</span></div>')
    else:
        html('<div class="stats"><span>Your accuracy and best run will show here.</span></div>')


def opt(widget, label, key, *args, then=None, **kw):
    """A widget whose value lives in SS.opts, so it survives page changes and restarts."""
    w = "w_" + key
    if w not in SS:
        SS[w] = SS.opts[key]

    def changed():
        SS.opts[key] = SS[w]
        if then:
            then()
    widget(label, *args, key=w, on_change=changed, **kw)
    return SS.opts[key]


def action_buttons(can, handler, key):
    cols = st.columns(5)
    for col, a in zip(cols, "HSDPR"):
        col.button(E.NAME[a], key=f"{key}_{a}", on_click=handler, args=(a,), disabled=a not in can, **WIDE)


def number_form(label, key, handler):
    """Ask for a whole number. A fresh key each time starts it back at zero."""
    with st.form(key, border=False):
        g = st.number_input(label, value=0, step=1, key=key + "_n")
        if st.form_submit_button("Check", type="primary"):
            handler(int(g))
            st.rerun()


LETTER = {"Ds": "D", "Rh": "R"}


def row_name(kind, n):
    return ("A,A" if n == 1 else f"{n},{n}") if kind == "p" else f"A,{n - 11}" if kind == "s" else str(n)


def chart(kind, rows, now=None, names=None):
    head = "".join(f"<th>{'A' if u == 1 else u}</th>" for u in E.UPS)
    body = ""
    for n in rows:
        body += f"<tr><th>{(names or {}).get(n, row_name(kind, n))}</th>"
        for u in E.UPS:
            a = LETTER.get(code := E.code_for(kind, n, u), code)
            mark = "now" if now == u else "miss" if now is None and f"{kind}{n}v{u}" in SS.debt else ""
            body += f'<td class="{a} {mark}">{a}</td>'
        body += "</tr>"
    return f'<table class="grid"><thead><tr><th></th>{head}</tr></thead><tbody>{body}</tbody></table>'


def ev_bars(ev, right):
    top = max(abs(e) for e in ev.values())
    rows = ""
    for a, e in sorted(ev.items(), key=lambda x: -x[1]):
        side, cents = ("right" if e < 0 else "left"), round(abs(e) * 100)
        rows += (f'<span class="{"top" if a == right else ""}">{E.NAME[a]}</span><div><i style="width:{abs(e) / top * 50:.1f}%;{side}:50%"></i></div>'
                 f'<span>{"−" if e < 0 else "+"}{cents}¢</span>')
    return f'<h3>Average result per $1 bet</h3><div class="ev">{rows}</div>'


# ---------- Strategy drill ----------
DRILL = {"h": range(5, 19), "s": range(13, 21), "p": range(1, 11)}


def make_hand(kind, n, three=False):
    if kind == "p":
        a, b = suited(n), suited(n)
        return [a, b if a != b else (b[0], (b[1] + 1) % 4)]
    if kind == "s":
        vals = [1, n - 11]
    elif three:
        vals = random.choice([(a, b, n - a - b) for a in range(2, 11) for b in range(a, 11) if b <= n - a - b <= 10])
    else:
        vals = random.choice([(a, n - a) for a in range(2, 11) if a < n - a <= 10])
    cards = [suited(v) for v in vals]
    random.shuffle(cards)
    return cards


def next_q():
    f, cells, weights = SS.opts["filter"], [], []
    for kind, rows in DRILL.items():
        if f not in ("all", "missed", kind):
            continue
        for n in rows:
            for u in E.UPS:
                debt = SS.debt.get(f"{kind}{n}v{u}", 0)
                if f == "missed" and not debt:
                    continue
                easy = (kind == "h" and (n <= 7 or n == 18)) or (kind == "s" and n == 20)
                cells.append((kind, n, u))
                weights.append((.3 if easy else 1) + debt * 4)
    if not cells:
        SS.q = None
        return
    kind, n, u = random.choices(cells, weights)[0]
    three = kind == "h" and 12 <= n <= 17 and f != "missed" and random.random() < 1 / 6
    can = "HS" if three else "HSDPR" if kind == "p" else "HSDR"
    cards = make_hand(kind, n, three)
    SS.q = dict(kind=kind, n=n, u=u, up=suited(u), cards=cards, can=can, three=three, ans=None, right=E.basic(cards, u, can))


def answer_q(a):
    q = SS.q
    if not q or q["ans"]:
        return
    q["ans"], ok, key = a, a == q["right"], f"{q['kind']}{q['n']}v{q['u']}"
    debt = SS.debt.get(key, 0)
    debt = debt - 1 if ok else min(debt + 2, 4)
    if debt > 0:
        SS.debt[key] = debt
    else:
        SS.debt.pop(key, None)
    score("strat", ok)


def strategy_page():
    a, b = st.columns([3, 1.2])
    with a:
        opt(st.radio, "Hands to practice", "filter", ["all", "h", "s", "p", "missed"], then=next_q, horizontal=True,
            format_func={"all": "All", "h": "Hard", "s": "Soft", "p": "Pairs", "missed": "Missed"}.get)
    with b:
        auto = opt(st.checkbox, "Deal on when right", "auto")
    if not SS.get("q"):
        next_q()
    q = SS.q
    if not q:
        felt('<p class="pull">No missed hands right now</p><p>Hands you get wrong collect here until you answer them correctly.</p>')
        return stat_line("strat", "hand", "hands")
    felt(hand([q["up"], q["up"]], hide=True) + f'<p>Dealer shows {up_name(q["u"])}</p>{ARC}' + hand(q["cards"])
         + f'<p>You have {hand_name(q["cards"], q["can"])}</p>')
    if not q["ans"]:
        action_buttons(q["can"], answer_q, "q")
        n = len(SS.debt)
        st.caption(f"Hands you miss come back more often until you get them right.{f' {n} to clear.' if n else ''}")
        return stat_line("strat", "hand", "hands")

    ok = q["ans"] == q["right"]
    st.button("Next hand", type="primary", on_click=next_q, **WIDE)
    verdict(ok, f"Right: {E.NAME[q['right']].lower()}." if ok else f"{E.NAME[q['right']]}, not {E.NAME[q['ans']].lower()}.")
    st.write(E.tip(q["kind"], q["n"]) + (" With three cards you can’t double or surrender." if q["three"] else ""))
    html(chart(q["kind"], [q["n"]], now=q["u"]))
    ev = E.evs(q["cards"], q["u"], q["can"], decks=SS.opts["decks"])
    if max(ev, key=ev.get) == q["right"]:       # skip the few near ties the estimate can't separate
        html(ev_bars(ev, q["right"]))
    stat_line("strat", "hand", "hands")
    if ok and auto:
        time.sleep(1.2)
        next_q()
        st.rerun()


# ---------- Counting: card values ----------
VALUES = '<div class="values"><div><b>+1</b>2, 3, 4, 5, 6</div><div><b>0</b>7, 8, 9</div><div><b>−1</b>10, J, Q, K, A</div></div>'


def next_g():
    old = SS.get("g") or dict(card=(0, 0), times=[], last=None)
    r = random.choice([r for r in range(1, 14) if r != old["card"][0]])
    SS.g = dict(card=(r, random.randrange(4)), times=old["times"], last=old["last"], t0=time.time())


def answer_g(v):
    g = SS.g
    right = E.tag(g["card"])
    if v == right:
        g["times"] = (g["times"] + [time.time() - g["t0"]])[-20:]
    g["last"] = (g["card"], right, v == right)
    score("values", v == right)
    next_g()


def values_page():
    if "g" not in SS:
        next_g()
    g = SS.g
    felt(f'<div class="group">{card(g["card"])}</div><p>What is this card worth in the count?</p>')
    for col, v in zip(st.columns(3), (1, 0, -1)):
        col.button(sign(v), key=f"v{v}", on_click=answer_g, args=(v,), **WIDE)
    if g["last"]:
        c, right, ok = g["last"]
        verdict(ok, f"{'Right' if ok else 'No'}: {RANK[c[0]]} is {sign(right)}.")
    html(VALUES)
    st.write("This is Hi-Lo, the most widely used count. Low cards leaving the shoe help you, so they add one. "
             "Tens and aces leaving hurt you, so they take one away.")
    if g["times"]:
        n = len(g["times"])
        st.write(f"Your last {f'{n} right answers' if n > 1 else 'right answer'} averaged **{sum(g['times']) / len(g['times']):.1f} seconds**. Aim for under one.")
    stat_line("values", "card", "cards")


# ---------- Counting: running count ----------
def start_k():
    n, shoe = SS.opts["size"], E.new_shoe(1)
    SS.k = dict(phase="run", cards=shoe[:n], hidden=shoe[51] if n == 51 else None, i=0, t0=time.time(), id=random.random())


def stop_k():
    SS.k = dict(phase="setup")


def step_k():
    k = SS.k
    k["i"] += SS.opts["at"]
    if k["i"] >= len(k["cards"]):
        k["phase"], k["secs"] = "ask", time.time() - k["t0"]


def check_k(g):
    k = SS.k
    k.update(sum=sum(map(E.tag, k["cards"])), guess=g, phase="done")
    score("running", g == k["sum"])


def running_page():
    k = SS.setdefault("k", dict(phase="setup"))
    o = SS.opts
    if k["phase"] == "run":
        spot = st.empty()

        def show():
            shown = k["cards"][k["i"]:k["i"] + o["at"]]
            spot.markdown(f'<div class="felt"><div class="group">{"".join(map(card, shown))}</div>'
                          f'<p>{min(k["i"] + o["at"], len(k["cards"]))} of {len(k["cards"])} cards</p></div>', unsafe_allow_html=True)
        show()
        if not o["pace"]:
            a, b = st.columns([3, 1])
            a.button("Next", type="primary", on_click=step_k, **WIDE)
            b.button("Stop", on_click=stop_k, **WIDE)
        else:
            st.button("Stop", on_click=stop_k, **WIDE)
        st.caption("Keep the total in your head. When two or three cards show, cancel a +1 against a −1 before you add.")
        if o["pace"]:
            while k["phase"] == "run":
                time.sleep(o["pace"] * o["at"])
                step_k()
                if k["phase"] == "run":
                    show()
            st.rerun()
        return
    if k["phase"] == "ask":
        felt('<p class="pull">What’s the running count?</p>')
        return number_form("Running count", f"kform{k['id']}", check_k)

    if k["phase"] == "done":
        felt(f'<p class="big">{sign(k["sum"])}</p><p>was the running count</p>')
    else:
        felt('<p class="pull">Keep a running count</p><p>Start at zero and add each card’s value as it appears.</p>')
    st.button("Go again" if k["phase"] == "done" else "Start", type="primary", on_click=start_k, **WIDE)
    if k["phase"] == "done":
        ok = k["guess"] == k["sum"]
        verdict(ok, f"{'Right' if ok else 'You said ' + sign(k['guess'])}, in {k['secs']:.1f} seconds.")
        if k["hidden"]:
            r, s = k["hidden"]
            st.write(f"A full deck adds up to zero, so a count of {sign(k['sum'])} means the missing card is worth {sign(-k['sum'])}. It was the {RANK[r]}{SUIT[s]}.")
        run, strip = 0, ""
        for c in k["cards"]:
            run += E.tag(c)
            strip += f'<span class="{"redtext" if c[1] in (1, 2) else ""}">{RANK[c[0]]}{SUIT[c[1]]}<small>{sign(run)}</small></span>'
        html(f'<h3>The count after each card</h3><div class="strip">{strip}</div>')
    else:
        html(VALUES)
    opt(st.radio, "Cards", "size", [10, 20, 51], horizontal=True, format_func=lambda x: "Full deck, one hidden" if x == 51 else str(x))
    opt(st.radio, "Shown at a time", "at", [1, 2, 3], horizontal=True)
    opt(st.radio, "Pace per card", "pace", [0.0, 1.5, 1.0, 0.6], horizontal=True, format_func=lambda x: f"{x:g} s" if x else "I click")
    st.caption("A common goal before playing for real is a full deck in under 30 seconds, right every time.")
    stat_line("running", "count", "counts")


# ---------- Counting: true count ----------
def tray(decks, dealt, marks, width):
    y = lambda d: 210 - d / decks * 200
    s = (f'<svg viewBox="0 0 {130 if marks else 96} 222" width="{width}"><path d="M6 6V214H90V6" fill="#ffffff1c" stroke="#fff" stroke-width="3"></path>')
    if dealt:
        s += f'<rect x="12" y="{y(dealt):.1f}" width="72" height="{210 - y(dealt):.1f}" fill="#fff"></rect>'
        s += "".join(f'<path d="M12 {q}h72" stroke="#b9a5aa"></path>' for q in range(206, int(y(dealt)) + 1, -4))
    if marks:
        s += "".join(f'<path d="M90 {y(d):.1f}h8" stroke="#fff" stroke-width="2"></path><text x="103" y="{y(d) + 5:.1f}" fill="#fff" font-size="13">{d}</text>'
                     for d in range(1, decks + 1))
    return s + "</svg>"


def next_x():
    decks = SS.opts["decks"]
    dealt = random.randint(1, (decks - 1) * 2) / 2
    rc = 0
    while not rc:
        rc = round((random.random() * 11 - 4.5) * (decks - dealt))
    SS.x = dict(decks=decks, dealt=dealt, left=decks - dealt, rc=rc, guess=None, id=random.random())


def check_x(g):
    x = SS.x
    x["tc"], x["guess"] = x["rc"] / x["left"], g
    x["ok"] = g in (math.floor(x["tc"]), math.trunc(x["tc"]))
    score("true", x["ok"])


def true_page():
    if "x" not in SS or SS.x["decks"] != SS.opts["decks"]:
        next_x()
    x = SS.x
    felt(f'<div class="duo"><div>{tray(x["decks"], x["dealt"], SS.opts["marks"], 150)}</div><div><p class="big">{sign(x["rc"])}</p><p>running count</p>'
         f'<p>{x["decks"]}-deck shoe. The tray holds<br>the cards already dealt.</p></div></div>')
    if x["guess"] is None:
        number_form("True count, rounded down", f"xform{x['id']}", check_x)
        st.write(f"Read the tray to see how many decks are gone and take that from {x['decks']}. Then divide the running count by the decks left. "
                 "+6 with one deck left is a huge edge, while +6 with five left is barely anything, which is why you divide.")
        opt(st.checkbox, "Show deck marks on the tray", "marks")
    else:
        st.button("Next one", type="primary", on_click=next_x, **WIDE)
        tc, down = x["tc"], math.floor(x["tc"])
        verdict(x["ok"], f"{'Right' if x['ok'] else 'You said ' + sign(x['guess'])}. The true count is {sign(down)}.")
        text = f"{x['decks']} decks less {x['dealt']:g} dealt leaves {x['left']:g}. {sign(x['rc'])} ÷ {x['left']:g} = {sign(round(tc, 1))}"
        text += "." if tc == down else f", which rounds down to {sign(down)}."
        if tc < 0 and tc != down:
            text += f" Dropping the fraction to get {sign(math.trunc(tc))} also counts as right."
        st.write(text)
    stat_line("true", "count", "counts")


# ---------- Counting: plays that change ----------
def lower_first(s):
    return s[0].lower() + s[1:]


def dev_text(d):
    text = f"at {sign(d[2])} or higher. Below that, {E.NAME[d[4]].lower()}."
    if d[3] == "S" and d[0] >= 15:           # hands you would otherwise give up
        return f"If you can’t surrender, stand {text}"
    return f"{E.NAME[d[3]]} {text}"


def next_v():
    if random.random() < 1 / 7:
        tc = E.INSURANCE_AT + random.randint(-3, 3)
        SS.v = dict(ins=True, u=1, up=suited(1), cards=make_hand("h", random.randint(12, 18)), tc=tc, right="Y" if tc >= E.INSURANCE_AT else "N", ans=None)
        return
    d = random.choice(E.DEVIATIONS)
    three, pair = d[3] == "S" and d[0] >= 15, d[3] == "P"      # three cards, so surrender is off
    cards = make_hand("p", 10) if pair else make_hand("h", d[0], three)
    can, tc = "HS" if three else "HSDPR" if pair else "HSDR", d[2] + random.randint(-3, 2)
    SS.v = dict(ins=False, d=d, u=d[1], up=suited(d[1]), cards=cards, can=can, tc=tc, right=E.by_count(cards, d[1], can, tc)[0], ans=None)


def answer_v(a):
    if SS.v["ans"] is None:
        SS.v["ans"] = a
        score("dev", a == SS.v["right"])


def plays_page():
    if "v" not in SS:
        next_v()
    v = SS.v
    felt(f'<div class="duo"><div>{hand([v["up"], v["up"]], hide=True)}<p>Dealer shows {up_name(v["u"])}</p></div>'
         f'<div><p class="big">{sign(v["tc"])}</p><p>true count</p></div><div>{hand(v["cards"])}<p>You have {total_text(v["cards"]).lower()}</p></div></div>')
    if v["ans"] is None:
        if v["ins"]:
            a, b = st.columns(2)
            a.button("Take insurance", on_click=answer_v, args=("Y",), **WIDE)
            b.button("No insurance", on_click=answer_v, args=("N",), **WIDE)
        else:
            action_buttons(v["can"], answer_v, "v")
        st.write("A few close hands flip when the shoe is rich or poor in tens. Learn these after basic strategy is automatic, "
                 "because most of a counter’s edge comes from betting more at high counts. The full list is under Charts.")
    else:
        ok = v["ans"] == v["right"]
        st.button("Next hand", type="primary", on_click=next_v, **WIDE)
        if v["ins"]:
            verdict(ok, "Right." if ok else "Take it this time." if v["right"] == "Y" else "Turn it down this time.")
            st.write("Insurance only pays at a true count of +3 or higher. Basic strategy never takes it.")
        else:
            verdict(ok, "Right." if ok else f"{E.NAME[v['right']]}, not {E.NAME[v['ans']].lower()}.")
            name = "A pair of tens" if v["d"][3] == "P" else str(v["d"][0])
            st.write(f"{name} against {up_name(v['u'])}: {lower_first(dev_text(v['d']))}")
    stat_line("dev", "hand", "hands")


# ---------- Table ----------
def new_table():
    o = SS.opts
    SS.t = E.Table(o["decks"], o["max_hands"], o["rsa"], bank=SS.bank)
    SS.notes, SS.quiz = [], None


def after_move():
    t = SS.t
    SS.bank = t.bank if t.phase == "bet" else SS.bank      # an unfinished hand is not saved
    if t.phase == "bet" and SS.opts["quiz"] and t.rounds % SS.opts["quiz"] == 0:
        SS.quiz = f"tform{random.random()}"


def table_deal():
    if SS.t.phase == "bet" and not SS.quiz:
        SS.notes = []
        SS.t.deal(SS.opts["bet"])
        after_move()


def table_insure(yes):
    t = SS.t
    if t.phase != "ins":
        return
    right = SS.opts["dev"] and t.true >= E.INSURANCE_AT
    ok = yes == right
    if ok:
        text = "Insurance was right at this count." if yes else "Right to turn down insurance."
    elif yes:
        text = "Insurance needs a true count of +3." if SS.opts["dev"] else "Never take insurance with basic strategy."
    else:
        text = "The count was high enough for insurance."
    SS.notes.append((ok, text))
    score("table", ok)
    t.insure(yes)
    after_move()


def table_act(a):
    t = SS.t
    if t.phase != "play" or a not in t.options():
        return
    can, cards, u = t.options(), t.hands[t.cur]["cards"], E.val(t.dealer[0])
    best, rule = t.advice(SS.opts["dev"])
    ok, name = a == best, hand_name(cards, can)
    text = f"{name[0].upper() + name[1:]} against {up_name(u)}: "
    text += f"right to {E.NAME[a].lower()}." if ok else \
        f"{E.NAME[best].lower()}, not {E.NAME[a].lower()}. {dev_text(rule) if rule else E.tip(*E.row_of(cards, can))}"
    SS.notes.append((ok, text))
    score("table", ok)
    t.act(a)
    after_move()


def table_check(g):
    ok = g == SS.t.running
    score("running", ok)
    SS.quiz = None
    SS.notes.append((ok, f"Your count is right: {sign(g)}." if ok else f"The running count is {sign(SS.t.running)}, not {sign(g)}."))


def rebuy():
    SS.bank = SS.t.bank = 1000


def table_page():
    if "t" not in SS:
        new_table()
    t, o = SS.t, SS.opts
    betting = t.phase == "bet"
    if t.dealer:
        dealer = hand(t.dealer, hide=t.hidden) + f'<p>Dealer {"shows " + up_name(E.val(t.dealer[0])) if t.hidden else "has " + total_text(t.dealer).lower()}</p>'
        spots = "".join(
            f'<div class="spot {"on" if t.phase == "play" and i == t.cur and len(t.hands) > 1 else ""}">{hand(h["cards"])}<p>{total_text(h["cards"])}, {money(h["bet"])}'
            f'{"<br><b>" + h["res"] + "</b>" if h["res"] else ""}</p></div>' for i, h in enumerate(t.hands))
    else:
        dealer = f'<div class="hand">{BACK}{BACK}</div><p>Choose a bet and deal</p>'
        spots = f'<div class="spot"><div class="hand">{BACK}{BACK}</div></div>'
    if t.shuffle_due and betting:
        status = "Shoe finished, shuffling next"
    elif t.rounds == 0 or getattr(t, "fresh", False):
        status = "New shoe, count from zero"
    else:
        status = f"Hand {t.rounds + (not betting)}"
    felt(f'<div class="top"><b>{money(t.bank)} in practice chips</b><span>{status}</span></div>'
         f'<div class="corner">{tray(t.decks, round(t.pos / 26) / 2, False, "100%")}</div>'
         f'<div class="{"many" if len(t.hands) > 1 else ""}">{dealer}{ARC}<div class="hands">{spots}</div></div>')

    if t.phase == "ins":
        natural = E.is_blackjack(t.hands[0]["cards"])
        a, b = st.columns(2)
        a.button("Take even money" if natural else "Take insurance", on_click=table_insure, args=(True,), **WIDE)
        b.button("No thanks" if natural else "No insurance", on_click=table_insure, args=(False,), **WIDE)
    elif t.phase == "play":
        action_buttons(t.options(), table_act, "t")
    elif SS.quiz:
        number_form("What’s the running count?", SS.quiz, table_check)
    else:
        a, b = st.columns([2, 1])
        with a:
            opt(st.radio, "Bet", "bet", [10, 20, 40, 60, 80], horizontal=True, format_func=lambda x: f"${x}")
        if t.bank < 10:
            b.button("Start over with $1,000", type="primary", on_click=rebuy, **WIDE)
        else:
            b.button("Shuffle and deal" if t.shuffle_due else "Deal", type="primary", on_click=table_deal,
                     disabled=t.bank < o["bet"], **WIDE)
    if betting and t.result is not None:
        html(f'<p class="verdict">{"You won " + money(t.result) if t.result > 0 else "You lost " + money(-t.result) if t.result < 0 else "You broke even"}.</p>')
    a, b = st.columns(2, gap="large")
    with a:
        html("<h3>Coach</h3>" + ("".join(f'<p class="{"good" if ok else "bad"}">{text}</p>' for ok, text in SS.notes)
                                 or "<p>Every decision you make gets checked here.</p>"))
    with b:
        html("<h3>The count</h3>")
        if SS.quiz:
            st.caption("Hidden until you answer.")
        elif o["peek"]:
            html(f'<div class="count"><div><b>{sign(t.running)}</b>running</div><div><b>{E.decks_left(t.left):g}</b>decks left</div>'
                 f'<div><b>{sign(round(t.true, 1))}</b>true</div><div><b>${E.bet_units(t.true) * 10}</b>suggested bet</div></div>')
        opt(st.checkbox, "Show the count", "peek")
        opt(st.checkbox, "Coach me by the count", "dev", help="Off: every play is judged by basic strategy. On: by the true count.")
        opt(st.selectbox, "Ask me the count", "quiz", [0, 1, 3, 6], format_func={0: "Never", 1: "Every hand", 3: "Every 3 hands", 6: "Every 6 hands"}.get)
    stat_line("table", "decision", "decisions")


# ---------- Charts ----------
def charts_page():
    st.subheader("Basic strategy for Pennsylvania")
    st.write("Your hand is on the left and the dealer’s card is along the top. The same chart is right for 6 and 8 decks.")
    html('<ul class="key">' + "".join(f'<li><b class="{a}">{a}</b>{n}</li>' for a, n in E.NAME.items()) + "</ul>")
    a, b = st.columns(2, gap="medium")
    with a:
        html("<h3>Hard totals</h3>" + chart("h", range(8, 18), names={8: "5–8", 17: "17+"}))
        html("<h3>Pairs</h3>" + chart("p", range(1, 11)))
    with b:
        html("<h3>Soft totals</h3>" + chart("s", range(13, 21)))
        st.caption("If you can’t double, hit, except stand with A,7. If you can’t surrender, hit. Outlined squares are hands you’ve missed lately.")
        html("<h3>How much to bet when counting</h3>" + '<table class="list"><tr><th>True count</th><th>Bet</th></tr>' + "".join(
            f"<tr><td>{c}</td><td>{x}</td></tr>" for c, x in [("+1 or lower", "Your minimum"), ("+2", "2 times"), ("+3", "4 times"), ("+4", "6 times"), ("+5 or higher", "8 times")]) + "</table>")
        st.caption("One common spread. The house has the edge at low counts, and even a perfect counter’s edge is around 1%, with long losing stretches.")
    st.subheader("Plays that change with the count")
    rows = [(f"{'10,10' if d[3] == 'P' else d[0]} against {'A' if d[1] == 1 else d[1]}", dev_text(d)) for d in sorted(E.DEVIATIONS, key=lambda d: d[2])]
    rows.append(("Insurance", "Take it at +3 or higher."))
    for col, part in zip(st.columns(2, gap="medium"), (rows[:11], rows[11:])):
        with col:
            html('<table class="list">' + "".join(f"<tr><td>{x}</td><td>{y}</td></tr>" for x, y in part) + "</table>")
    st.caption("Counting in your head is generally legal, but casinos can ask you to stop playing or leave.")


CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Rokkitt:wght@700&display=swap');
.block-container{max-width:900px;padding-top:3.2rem}
.felt{background:#a81c35;margin-bottom:1rem;color:#fff;border-radius:14px;padding:14px 16px;min-height:270px;position:relative;text-align:center;--w:clamp(58px,11vw,82px);
  display:grid;align-content:center;justify-items:center;gap:4px}
.felt>*{max-width:100%}.felt>div:not(.corner){width:100%}
button[kind^="primary"]{background:#ffd23f;border-color:#ffd23f;color:#26070f}button[kind^="primary"]:hover{background:#ffe07a;border-color:#ffe07a;color:#26070f}
.felt p{margin:0;font-weight:600}
.pull,.big,.verdict,.felt .pull,.felt .big{font-family:Rokkitt,Rockwell,Georgia,serif;font-weight:700;line-height:1.1}
.felt .pull{font-size:34px}.felt .big{font-size:84px}
.verdict{font-size:27px;margin:0}.good{color:#11663f}.bad{color:#b3152f}
.arc{width:min(520px,100%);display:block;margin:auto}.arc text{font-family:Rokkitt,Rockwell,Georgia,serif;fill:#ffd23f;text-anchor:middle}
.hand{display:flex;justify-content:center;padding-left:calc(var(--w)*.5)}.hand .card{margin-left:calc(var(--w)*-.5)}
.card{width:var(--w);height:calc(var(--w)*1.4);flex:none;box-sizing:border-box;background:#fff;color:#1a1114;border-radius:7px;box-shadow:0 2px 0 #0003,0 4px 10px #0004;position:relative;font-family:Rokkitt,Rockwell,Georgia,serif}
.card.red{color:#c4122f}
.card b{position:absolute;left:8%;top:4%;font-size:calc(var(--w)*.31);line-height:1;text-align:center}
.card b i{display:block;font-style:normal;font-size:.72em;line-height:.95}
.card>i{position:absolute;right:9%;bottom:5%;font-style:normal;font-size:calc(var(--w)*.62);line-height:1}
.card.face::after{content:"";position:absolute;right:7%;bottom:5%;width:50%;height:62%;border:1.5px solid currentColor;border-radius:4px;opacity:.55}
.card.face>i{right:13%;bottom:18%;font-size:calc(var(--w)*.44)}
.card.back{background:repeating-linear-gradient(45deg,#1b5fae 0 5px,#4d8cd3 5px 10px);border:5px solid #fff}
.group{display:flex;gap:12px;justify-content:center;--w:clamp(84px,20vw,130px)}
.duo{display:flex;flex-wrap:wrap;gap:14px 48px;align-items:center;justify-content:center}
.hands{display:flex;flex-wrap:wrap;justify-content:center;gap:6px 20px}.many{--w:clamp(46px,8vw,66px)}
.spot{padding:6px 12px;border-radius:12px;border:2px solid transparent}.spot.on{border-color:#ffd23f}
.top{display:flex;flex-wrap:wrap;justify-content:space-between;gap:0 20px;width:100%}
.corner{position:absolute;left:16px;top:52px;width:50px}
.values{display:grid;grid-template-columns:repeat(3,1fr);gap:2px;text-align:center}.values div{background:#fbf1f3;color:#26070f;padding:10px 4px}
.values b{display:block;font:700 32px/1 Rokkitt,Georgia,serif}
.stats{display:flex;flex-wrap:wrap;gap:2px 26px;border-top:1px solid #8884;padding-top:10px;opacity:.85}
.ev{display:grid;grid-template-columns:78px minmax(0,1fr) 56px;gap:4px 10px;align-items:center}
.ev div{height:16px;position:relative;background:linear-gradient(#8886,#8886) center/1px 100% no-repeat}
.ev div i{position:absolute;top:0;bottom:0;background:#8d6b74}.ev .top{display:inline;font-weight:700}.ev .top+div i{background:#11663f}
.strip{display:flex;flex-wrap:wrap;gap:4px}.strip span{width:44px;text-align:center;background:#fbf1f3;color:#26070f;border-radius:4px;padding:3px 0;font-weight:600;line-height:1.25}
.strip small{display:block;color:#6d4650}.strip .redtext{color:#b3152f}
.count{display:flex;flex-wrap:wrap;gap:6px 28px;margin-bottom:8px}.count div{line-height:1.2}.count b{display:block;font:700 30px/1.1 Rokkitt,Georgia,serif}
table.grid{border-collapse:separate!important;border-spacing:2px;width:100%;table-layout:fixed;margin-bottom:10px}
.grid th,.grid td{border:0!important;padding:0!important;text-align:center!important;height:30px;font-size:14px;font-weight:700}
.grid td{border-radius:4px}.grid tr>:first-child{width:46px;text-align:left!important}
.H{background:#f3e3e7;color:#26070f}.S{background:#a81c35;color:#fff}.D{background:#ffd23f;color:#26070f}.P{background:#1b5fae;color:#fff}.R{background:#5b5157;color:#fff}
.grid .now,.grid .miss{outline:3px solid #26070f;outline-offset:0}
ul.key{display:flex;flex-wrap:wrap;gap:6px 16px;list-style:none;margin:0;padding:0}.key li{margin:0!important}
.key b{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:4px;margin-right:6px}
table.list{width:100%}.list td,.list th{text-align:left!important;border-width:0 0 1px!important;padding:7px 4px!important}.list td:first-child{width:38%}
[data-testid="stElementContainer"]:has(iframe[title*="browser_storage"]),.element-container:has(iframe[title*="browser_storage"]){position:absolute;height:0;overflow:hidden}
.stButton button{min-height:48px;font-weight:600}
@media(max-width:640px){.corner{top:auto;bottom:12px;width:38px}
  [data-testid="stHorizontalBlock"]:has(.stButton){flex-wrap:wrap;gap:8px}[data-testid="stHorizontalBlock"]:has(.stButton)>div{min-width:29%!important;flex:1 1 29%!important}}
</style>"""

PAGES = {
    "Strategy": strategy_page, "Card values": values_page, "Running count": running_page, "True count": true_page,
    "Playing the count": plays_page, "Table": table_page, "Charts": charts_page,
}
ABOUT = {
    "Strategy": "Learn the right play for every hand", "Card values": "Counting, step 1", "Running count": "Counting, step 2",
    "True count": "Counting, step 3", "Playing the count": "Counting, step 4", "Table": "Put it all together", "Charts": "Look anything up",
}


def leave_page():
    if SS.get("k", {}).get("phase") == "run":
        stop_k()


def main():
    st.set_page_config(page_title="Blackjack trainer", page_icon="♠️", layout="centered")
    html(CSS)
    if "opts" not in SS:
        load()
    sync()
    with st.sidebar:
        st.title("Blackjack trainer")
        page = st.radio("Practice", list(PAGES), captions=list(ABOUT.values()), key="page", on_change=leave_page)
        with st.expander("Pennsylvania rules"):
            st.markdown("- Dealer stands on soft 17\n- Double any first two cards\n- Double after a split\n- Surrender your first two cards, if the dealer has no blackjack\n"
                        "- Blackjack pays 3 to 2\n- Insurance pays 2 to 1\n\nThese are set by state regulation (58 Pa. Code Chapter 633a) for standard blackjack.")
        with st.expander("What your casino chooses"):
            opt(st.radio, "Decks in the shoe", "decks", [6, 8], then=new_table, horizontal=True)
            opt(st.radio, "Most hands from splitting", "max_hands", [2, 3, 4], then=new_table, horizontal=True)
            opt(st.checkbox, "Aces can be split again", "rsa", then=new_table)
            st.caption("Check the table sign. None of these change the chart. Changing one starts a new shoe.")
    PAGES[page]()


main()
