#!/usr/bin/env python3
"""Leak check for the name replacement: python3 names_check.py CHAT_FILE [--roster FILE] [--words]
Reads a chat like the Teach upload does (the engine must be running), replaces the names, and prints COUNTS ONLY: how many names were replaced and how many capitalised words that look like names are left, in frequency bands.
Message text and sentences are never printed. --words also prints each left-over word with its count (the word alone), so you can add it to the roster (see README: Names inside messages).
A file that is a JSON list of {"who", "text"} is read directly, and the engine is not needed."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import namepseudo as NP


def messages_of(path: str) -> list[dict]:
    with open(path, "rb") as f:
        data = f.read()
    try:
        raw = json.loads(data.decode("utf-8"))
        if isinstance(raw, list) and all(isinstance(m, dict) and "text" in m for m in raw):
            return raw
    except (ValueError, UnicodeDecodeError):
        pass
    import teach_ingest as I
    return I.read_file(os.path.basename(path), data)["messages"]


def main(argv) -> int:
    args = list(argv); roster = None; words = False; path = None
    while args:
        a = args.pop(0)
        if a == "--roster" and args: roster = args.pop(0)
        elif a == "--words": words = True
        elif path is None: path = a
        else: print("unknown argument"); return 2
    if not path:
        print(__doc__); return 2
    r = NP.load_roster(roster) if roster else __import__("teach_store").roster()
    summary, c = NP.check_messages(messages_of(path), r)
    print(json.dumps(summary, indent=1))
    if words:
        for w, n in sorted(c.items(), key=lambda kv: (-kv[1], kv[0])):
            print(f"{n}\t{w}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
