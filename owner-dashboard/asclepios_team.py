"""Collaborators: other researchers on one study, with full access to it or a view of it (the eye).

Each has notes of their own inside the study, which the owner always reads. The owner's notes reach them only where the owner shares one. A collaborator
never rates that study (they see its results), and never reaches another study, real people's chats, the signal library's wording or anyone's sign-in."""
from __future__ import annotations
import time
import asclepios_store as A

ROLES = ("full", "view")
MAX_NOTE = 2000


def roles(email: str) -> dict:
    """{study: "full" | "view"} for one person."""
    with A.db() as c:
        return {r["project"]: r["role"] for r in c.execute("SELECT project, role FROM collab WHERE email=?", (str(email).lower(),))}


def members(pid: int) -> list:
    with A.db() as c:
        return [dict(r) for r in c.execute("SELECT email, role, name FROM collab WHERE project=? ORDER BY name, email", (pid,))]


def add(pid: int, email: str, role: str, name: str = "") -> None:
    p = A.space(pid)
    if role not in ROLES:
        raise ValueError("Choose full access or view")
    if p["kind"] == "finetune":
        raise ValueError("Collaborators join research projects only")
    if email.lower() in p["raters"]:
        raise ValueError("A rater of this project cannot also see its results")
    with A.db() as c:
        c.execute("INSERT OR REPLACE INTO collab VALUES(?,?,?,?)", (pid, email.lower(), role, " ".join(str(name or "").split())[:60]))


def set_role(pid: int, email: str, role: str) -> None:
    if role not in ROLES:
        raise ValueError("Choose full access or view")
    with A.db() as c:
        if not c.execute("UPDATE collab SET role=? WHERE project=? AND email=?", (role, pid, email.lower())).rowcount:
            raise LookupError("no such collaborator")


def remove(pid: int, email: str) -> None:
    with A.db() as c:
        c.execute("DELETE FROM collab WHERE project=? AND email=?", (pid, email.lower()))


def notes(pid: int, email: str, owner: bool) -> list:
    """The notes this person reads: the owner reads all; a collaborator reads their own and those the owner shared."""
    names = {m["email"]: m["name"] or m["email"] for m in members(pid)}
    with A.db() as c:
        rows = c.execute("SELECT id, author, text, shared, ts FROM notes WHERE project=? ORDER BY ts DESC, id DESC", (pid,)).fetchall()
    out = []
    for r in rows:
        mine = r["author"] == ("" if owner else email.lower())
        if owner or mine or (r["author"] == "" and r["shared"]):
            out.append({"id": r["id"], "text": r["text"], "shared": bool(r["shared"]), "ts": r["ts"], "mine": mine,
                        "by": "Me" if mine else "Owner" if r["author"] == "" else names.get(r["author"], r["author"])})
    return out


def add_note(pid: int, email: str, owner: bool, text: str) -> None:
    text = str(text or "").strip()[:MAX_NOTE]
    if not text:
        raise ValueError("Write the note first")
    A.space(pid)
    with A.db() as c:
        c.execute("INSERT INTO notes(project, author, text, shared, ts) VALUES(?,?,?,0,?)", (pid, "" if owner else email.lower(), text, int(time.time())))


def _note(c, nid: int, pid: int):
    r = c.execute("SELECT * FROM notes WHERE id=? AND project=?", (nid, pid)).fetchone()
    if not r:
        raise LookupError("no such note")
    return r


def share(pid: int, nid: int, on: bool) -> None:
    """The owner shows or hides one of their own notes."""
    with A.db() as c:
        if _note(c, nid, pid)["author"]:
            raise ValueError("Only your own notes are shared")
        c.execute("UPDATE notes SET shared=? WHERE id=?", (int(bool(on)), nid))


def delete_note(pid: int, nid: int, email: str, owner: bool) -> None:
    with A.db() as c:
        if not owner and _note(c, nid, pid)["author"] != email.lower():
            raise LookupError("no such note")
        _note(c, nid, pid)
        c.execute("DELETE FROM notes WHERE id=?", (nid,))
