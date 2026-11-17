"""Operation counters shared by every module.

Each algorithm takes an optional Ops object and adds to named counters.
The names follow the families of Section 7.3 of the project statement,
so results.csv can report one meaningful number per family.
"""


class Ops:
    __slots__ = ("c",)

    def __init__(self):
        self.c = {}

    def add(self, name, k=1):
        self.c[name] = self.c.get(name, 0) + k

    def get(self, name):
        return self.c.get(name, 0)

    def total(self, *names):
        if not names:
            return sum(self.c.values())
        return sum(self.c.get(n, 0) for n in names)

    def __repr__(self):
        return "Ops(" + ", ".join(f"{k}={v}" for k, v in sorted(self.c.items())) + ")"


class NoOps(Ops):
    """Drop-in that ignores everything (used when nobody is measuring)."""

    def add(self, name, k=1):
        pass


def ensure(ops):
    return ops if ops is not None else NoOps()
