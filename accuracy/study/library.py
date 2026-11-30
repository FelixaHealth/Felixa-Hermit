"""The pattern library as the study sees it: keys, names, one-line definitions, steps, the six effect groups and (when asked) a second, coarser level.
Source of truth is the engine (engine/server/ptb_app/patterns.py). The six groups are the EFFECTS list of hermit-app/embed_pattern_library.py, read as text
(that script writes a file when imported, so it is never imported). If the engine cannot be imported, owner-dashboard/pattern_library.json (a copy) is used."""
import ast, json, os
from . import REPO


class Library:
    """keys: ordered list. name_of, definition_of, steps_of: dicts. group_of: key -> group name (one group per pattern). family_of: key -> family name (optional, may be empty)."""

    def __init__(self, keys, name_of=None, definition_of=None, steps_of=None, group_of=None, family_of=None):
        self.keys = list(keys)
        self.name_of = dict(name_of or {k: k for k in self.keys})
        self.definition_of = dict(definition_of or {k: "" for k in self.keys})
        self.steps_of = dict(steps_of or {k: [] for k in self.keys})
        self.group_of = dict(group_of or {})
        self.family_of = dict(family_of or {})
        if len(set(self.keys)) != len(self.keys):
            raise ValueError("duplicate pattern keys")
        for m in (self.group_of, self.family_of):
            bad = set(m) - set(self.keys)
            if bad:
                raise ValueError(f"mapping names unknown patterns: {sorted(bad)}")

    @staticmethod
    def make(group_of: dict, family_of: dict | None = None) -> "Library":
        """Tiny library for tests: keys are the keys of group_of."""
        return Library(list(group_of), group_of=group_of, family_of=family_of)

    @property
    def groups(self) -> list:
        return list(dict.fromkeys(self.group_of[k] for k in self.keys if k in self.group_of))

    @property
    def families(self) -> list:
        return list(dict.fromkeys(self.family_of[k] for k in self.keys if k in self.family_of))

    def levels(self) -> dict:
        """level name -> {key: label}; only levels that have a mapping for every pattern."""
        out = {"pattern": {k: k for k in self.keys}}
        if self.group_of and set(self.group_of) == set(self.keys):
            out["group"] = dict(self.group_of)
        if self.family_of and set(self.family_of) == set(self.keys):
            out["family"] = dict(self.family_of)
        return out

    def labels(self, level: str) -> list:
        return {"pattern": self.keys, "group": self.groups, "family": self.families}[level]

    def collapse(self, labels, level: str) -> frozenset:
        m = self.levels()[level]
        return frozenset(m[k] for k in labels)


def _effects_from_embed_script() -> list | None:
    path = os.path.join(REPO, "hermit-app", "embed_pattern_library.py")
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except OSError:
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "EFFECTS" for t in node.targets):
            return ast.literal_eval(node.value)
    return None


def load_engine_library(with_families: bool = True) -> Library:
    """The 39 patterns from the engine. family_of is the PRIMARY one of the 12 Focus categories of each pattern (the first listed); it is a coarse level for a secondary analysis only.
    (The 14 behaviour families of the catalogue are not stored per pattern; see README.)"""
    effects = _effects_from_embed_script() or []
    group_of = {k: name for name, ks in effects for k in ks}
    try:
        from ptb_app import patterns as P
        keys = [p["key"] for p in P.LIBRARY]
        names = {p["key"]: p["name"] for p in P.LIBRARY}
        defs = {p["key"]: p["definition"] for p in P.LIBRARY}
        steps = {p["key"]: [s["label"] for s in p["step_defs"]] for p in P.LIBRARY}
        fam = {p["key"]: p["categories"][0] for p in P.LIBRARY if p.get("categories")} if with_families else {}
    except Exception:                                  # engine not importable: use the copy the dashboard ships
        data = json.load(open(os.path.join(REPO, "owner-dashboard", "pattern_library.json"), encoding="utf-8"))
        keys = [p["key"] for p in data]
        names = {p["key"]: p["name"] for p in data}
        defs = {p["key"]: p["definition"] for p in data}
        steps = {p["key"]: list(p.get("steps") or []) for p in data}
        fam = {}
    return Library(keys, names, defs, steps, group_of if set(group_of) == set(keys) else {}, fam)
