#!/usr/bin/env python3
"""
Tournament Agent: Ice Queen
Student: Emma Simon
Generated: 2026-12-11 19:30:15

Evolution Details:
- Generations: 80
- Final Fitness: 245.04
- Trained against 32 opponents: Pavlov, Prober, Random (0.1), Random (0.7), Random (0.5)...

Strategy: Tit-for-Tat with an endgame twist: opens cooperatively, reciprocates cooperation, retaliates immediately against defection, and undercuts in the final 2 rounds.

STANDALONE: this file runs on its own. If the course's agents.py is available
it uses it; otherwise it uses a built-in copy of the Agent base class.
Run `python emmasimon_tournament_agent.py` to self-test.
"""

import random

try:
    # Normal case: running inside the course project / tournament folder
    from agents import Agent, INVEST, UNDERCUT
except ImportError:
    # Standalone fallback: identical interface to the course's agents.Agent
    from abc import ABC, abstractmethod

    INVEST = True
    UNDERCUT = False

    class Agent(ABC):
        """Minimal copy of the course Agent base class (used only if agents.py is missing)."""

        def __init__(self, name, description="", noise=0.0):
            self.name = name
            self.description = description
            self.noise = noise
            self.reset()

        def reset(self):
            self.history = []
            self.my_history = []
            self.round_num = 0

        @abstractmethod
        def choose_action(self):
            pass

        def _apply_noise(self, intended_action):
            if self.noise > 0 and random.random() < self.noise:
                return not intended_action
            return intended_action

        def update_history(self, my_action, opponent_action):
            self.my_history.append(my_action)
            self.history.append(opponent_action)
            self.round_num += 1

        def __str__(self):
            return self.name


class EmmaSimonAgent(Agent):
    """
    Ice Queen

    Tit-for-Tat with an endgame twist: opens cooperatively, reciprocates cooperation, retaliates immediately against defection, and undercuts in the final 2 rounds.

    Evolved Genes (10): [1.000000, 1.000000, 1.000000, 0.000000, 0.540812, 0.542644, 0.000000, 0.027075, 0.556539, 0.041044]
    """

    def __init__(self):
        # These genes were evolved through 80 generations
        self.genes = [1.000000, 1.000000, 1.000000, 0.000000, 0.540812, 0.542644, 0.000000, 0.027075, 0.556539, 0.041044]

        # Required for tournament compatibility
        self.student_name = "Emma Simon"

        super().__init__(
            name="Ice Queen",
            description="Tit-for-Tat with an endgame twist: opens cooperatively, reciprocates cooperation, retaliates immediately against defection, and undercuts in the final 2 rounds."
        )

    def choose_action(self) -> bool:
        g = self.genes
        opp = self.history        # opponent's past actions (True = invest)
        me = self.my_history      # our past actions
        r = self.round_num
        MATCH_LENGTH = 100        # tournament matches are 100 rounds

        # 1) ENDGAME: the opponent can't punish a defection in the last round(s)
        if r >= MATCH_LENGTH - int(g[8] * 4):
            return UNDERCUT

        # 2) OPENING MOVE
        if r == 0:
            return random.random() < g[0]

        # 3) EXPLOIT PUSHOVERS: after we undercut, did they ever punish us?
        tests = [i for i in range(len(me) - 1) if me[i] == UNDERCUT]
        punished = any(opp[i + 1] == UNDERCUT for i in tests)
        if len(tests) >= 1 and not punished and sum(opp) / len(opp) > 0.9:
            if random.random() < g[6]:
                return UNDERCUT

        # 4) PROBE: one test undercut on round 5 against an all-cooperative opponent
        if g[7] > 0.5 and r == 4 and all(opp):
            return UNDERCUT

        # 5) CONTRITION: their undercut was payback for ours, so don't escalate
        if (len(opp) >= 2 and opp[-1] == UNDERCUT and me[-2] == UNDERCUT
                and opp[-2] == INVEST and random.random() < g[9]):
            return INVEST

        # 6) HOSTILE OPPONENT: defects too often in the recent window
        window = opp[-(1 + int(g[4] * 9)):]
        defection_rate = 1 - sum(window) / len(window)
        if defection_rate > g[5]:
            return INVEST if random.random() < g[3] * 0.5 else UNDERCUT

        # 7) RECIPROCITY: respond to the opponent's last move
        if opp[-1] == INVEST:
            return random.random() < g[1]
        return UNDERCUT if random.random() < g[2] else INVEST


# Convenience function for tournament loading
def get_agent():
    """Return an instance of this agent for tournament use"""
    return EmmaSimonAgent()


def _self_test(rounds=100):
    """Play short games against built-in reference opponents (no other files needed)."""
    PAYOFF = {(True, True): (3, 3), (True, False): (0, 5), (False, True): (5, 0), (False, False): (1, 1)}

    class _Fixed(Agent):
        def __init__(self, name, rule):
            self.rule = rule
            super().__init__(name)

        def choose_action(self):
            return self.rule(self)

    opponents = [
        _Fixed("Always Invest", lambda s: INVEST),
        _Fixed("Always Undercut", lambda s: UNDERCUT),
        _Fixed("Tit-for-Tat", lambda s: s.history[-1] if s.history else INVEST),
        _Fixed("Random 50%", lambda s: random.random() < 0.5),
    ]
    me = get_agent()
    for opp in opponents:
        me.reset(); opp.reset()
        s1 = s2 = 0
        for _ in range(rounds):
            a1, a2 = me.choose_action(), opp.choose_action()
            p1, p2 = PAYOFF[(a1, a2)]
            s1 += p1; s2 += p2
            me.update_history(a1, a2); opp.update_history(a2, a1)
        print(f"   vs {opp.name:16s} {s1:3d} - {s2:3d}")


if __name__ == "__main__":
    agent = get_agent()
    print(f"✅ Agent loaded successfully: {agent.name}")
    print(f"   Genes: {agent.genes}")
    print(f"   Description: {agent.description}")
    print("   Self-test (100-round games):")
    _self_test()
