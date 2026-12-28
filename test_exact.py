"""The closest square on the chart, ace-2 against a 5, worked out exactly.

Every card dealt is removed from the shoe before the next one is drawn.
"""
from functools import lru_cache

import pytest


def add(t,s,v):
    t+=v
    if v==1 and t+10<=21: t,s=t+10,True
    if t>21 and s: t,s=t-10,False
    return t,s
def solve(decks,u=5):
    n=[0]+[4*decks]*9+[16*decks]
    for v in (1,2,u): n[v]-=1
    @lru_cache(None)
    def dealer(comp,t,s):          # comp = cards left
        if t>21: return (0,0,0,0,0,1.0)
        if t>=17: return tuple(1.0 if i==t-17 else 0 for i in range(5))+(0,)
        tot=sum(comp); out=[0]*6
        for v in range(1,11):
            if comp[v]:
                c=list(comp); c[v]-=1
                for i,q in enumerate(dealer(tuple(c),*add(t,s,v))): out[i]+=comp[v]/tot*q
        return tuple(out)
    @lru_cache(None)
    def stand(comp,t):
        if t>21: return -1.0
        d=dealer(comp,u,False)
        return d[5]+sum(q*((17+i<t)-(17+i>t)) for i,q in enumerate(d[:5]))
    @lru_cache(None)
    def hit(comp,t,s):
        tot=sum(comp); e=0
        for v in range(1,11):
            if comp[v]:
                c=list(comp); c[v]-=1; c=tuple(c); a,b=add(t,s,v)
                if a>21: e-=comp[v]/tot
                else:
                    x=stand(c,a)
                    if a<=11 or (b and a<=18) or (not b and a<=12): x=max(x,hit(c,a,b))   # vs 5 nothing higher is hit
                    e+=comp[v]/tot*x
        return e
    comp=tuple(n); tot=sum(n); dbl=0
    for v in range(1,11):
        c=list(comp); c[v]-=1
        dbl+=2*comp[v]/tot*stand(tuple(c),add(13,True,v)[0])
    return hit(comp,13,True),dbl


@pytest.mark.parametrize("decks", [6, 8])
def test_doubling_ace_2_against_5_is_right(decks):
    hit, double = solve(decks)
    assert double > hit
