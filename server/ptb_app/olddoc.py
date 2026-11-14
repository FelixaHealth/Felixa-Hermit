"""Old Word files (.doc, Word 97 to 2003), and the right words for the other files that look like them. Never a word of the file in a message or a log.

Every old Word, Excel and PowerPoint file, every Outlook .msg and every password-locked Office file is a "compound file" with the same first bytes. `compound.classify` tells them apart by the NAMES of their parts, and
each gets its own plain words:

  locked (.docx, .xlsx ... with a password)        OFFICE_LOCKED        old Word with the "locked" flag        OFFICE_LOCKED
  old Excel (.xls)                                  OLD_EXCEL            old PowerPoint (.ppt)                  OLD_POWERPOINT
  Outlook message (.msg)                            IS_OUTLOOK           anything else                          OLD_OFFICE (the words every one of them had before)

Old Excel, old PowerPoint and Outlook messages are read by oldoffice.py (no program; when that fails the words above are the answer). Old WORD is read by the Apple program `/usr/bin/textutil` (helpers.py: started with the file on its standard input, in a sandbox that may not write a file or reach the network, with an empty
environment, and killed on Stop or after a time). It prints the text. Because it exits with 0 even when it fails, and without being told the format turns damaged bytes into garbage text, it is told `-format doc`
and its answer is accepted only when it printed letters and said nothing on its error output, and the text passes the same checks of "is this text?" as any text file. When the program is not there, not a Mac, or
switched off (config.helper_programs), the plain OLD_OFFICE words are the answer, as before.
"""
from __future__ import annotations

from . import compound, file_messages as M, filetypes, helpers, limits, reading

TEXTUTIL_ARGS = ["-format", "doc", "-convert", "txt", "-encoding", "UTF-8", "-stdin", "-stdout"]
TIMEOUT = 300.0                        # seconds: a document of thousands of pages. (There is no time limit on anything else; this one is for a program that is stuck. Stop works at any time.)


def _read_other(raw: bytes, kind: str) -> filetypes.Extracted:
    """Old Excel, old PowerPoint and Outlook messages are read by oldoffice.py (standard library only). A file that cannot be read that way (damaged, locked, older than Excel 97, no words) gets the plain words that every one of them had before."""
    from . import oldoffice
    read, words = {"excel": (oldoffice.read_xls, M.OLD_EXCEL), "powerpoint": (oldoffice.read_ppt, M.OLD_POWERPOINT), "outlook": (oldoffice.read_msg, M.IS_OUTLOOK)}[kind]
    reading.report({"excel": "Reading the spreadsheet.", "powerpoint": "Reading the slides.", "outlook": "Reading the message."}[kind])
    try: return read(raw)
    except (filetypes.TooBig, reading.Cancelled, filetypes.NoTextInFile): raise
    except filetypes.NotATextFile as e:
        if str(e) in (M.OFFICE_LOCKED, M.IS_SLIDES): raise
        raise filetypes.NotATextFile(words) from None
    except Exception: raise filetypes.NotATextFile(words) from None


def read_ole(raw: bytes) -> filetypes.Extracted:
    """The text of an old Word file, or raises NotATextFile with the words for the kind of file it is."""
    kind = compound.classify(raw)
    if kind in ("locked", "word_locked"): raise filetypes.NotATextFile(M.OFFICE_LOCKED)
    if kind in ("excel", "powerpoint", "outlook"): return _read_other(raw, kind)
    if kind != "word" or not helpers.available(helpers.TEXTUTIL): raise filetypes.NotATextFile(M.OLD_OFFICE)
    reading.report("Reading the Word file.")
    cap = filetypes.chars_cap() * 4 + (1 << 20)                              # bytes of text (UTF-8 takes up to 4 for a character)
    try: code, out, err, why = helpers.run_to_end(helpers.TEXTUTIL, TEXTUTIL_ARGS, raw, cap, TIMEOUT)
    except helpers.TooMuch: raise filetypes.TooBig(M.UNPACKS_TOO_BIG) from None
    except OSError: raise filetypes.NotATextFile(M.OLD_OFFICE) from None
    if why == "timeout": raise filetypes.Unreadable(M.WORD_BROKEN)
    text = out.decode("utf-8", "replace")
    if code != 0 or err.strip() or not any(c.isalpha() for c in text) or filetypes.junk_share(text) > filetypes.JUNK_MAX or filetypes.letter_share(text) < 0.3:
        raise filetypes.Unreadable(M.WORD_BROKEN)                            # (textutil says "ok" when it is not: only a text that looks like text is taken)
    return filetypes.Extracted(text, "doc")
