"""Removes the recordings and added files saved on this server's disk. Off unless HERMIT_PURGE_KEPT=1, and it refuses while the server is set to keep them.
start.sh runs it before the engine and the dashboard start. It removes nothing else: no account, licence, review or shared chat."""
import os, shutil, sys
from pathlib import Path


def purge(env=None):
    """(recording files, added files) removed, or None when the switch is off or the server keeps them."""
    env = os.environ if env is None else env
    if env.get("HERMIT_PURGE_KEPT", "").strip() != "1": return None
    if env.get("HERMIT_KEEP_RECORDINGS", "").strip() == "1" or env.get("PTB_KEEP_UPLOADS", "").strip() == "1": return None
    data, engine = env.get("HERMIT_DATA", "").strip(), env.get("PTB_DATA_DIR", "").strip()
    recordings = added = 0
    folder = Path(data) / "recordings" if data else None
    if folder and folder.is_dir():
        recordings = sum(1 for p in folder.rglob("*") if p.is_file())
        shutil.rmtree(folder)
    if engine:
        for p in (Path(engine) / "added").glob("up_*"):
            p.unlink(); added += 1
    if data: (Path(data) / "added.db").unlink(missing_ok=True)       # whose each added file was
    return recordings, added


if __name__ == "__main__":
    got = purge()
    if got: print(f"purge: removed {got[0]} recording files and {got[1]} added files", file=sys.stderr)
    elif os.environ.get("HERMIT_PURGE_KEPT"): print("purge: nothing done (the switch is not 1, or this server keeps files)", file=sys.stderr)
