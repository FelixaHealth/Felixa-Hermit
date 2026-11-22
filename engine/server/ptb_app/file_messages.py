"""Every word the page can show about a file that is not a readable chat. Plain, short English. They never hold a word of the file, and never any bytes.
`web/tests/language.mjs` and `tests/test_file_types.py` check this file for jargon and long sentences."""
from __future__ import annotations

NOT_A_CHAT = "This does not look like a chat. Try a WhatsApp export, lines like \"Name: message\", a CSV, a JSON file, a mail, a web page or a message database."
EMPTY = "The file is empty."

# a file of "Label: text" lines that is a document (a recipe, notes, a list), a chat with dates this reader does not know, a table without the columns for who wrote it and the text
NOT_A_CHAT_HEADINGS = "This does not look like a chat. The names look like headings, not people. Try a WhatsApp export, or lines like \"Name: message\"."
MAYBE_HEADINGS = "Some names may be headings, not people. Check the people listed here. If this is not a chat, use a different file."
DATES_NOT_READ = "We could not read the dates in this file. Use lines like \"12/03/2024, 14:05 - Name: message\" or \"2024-03-12 14:05 - Name: message\"."
LAYOUT_NOT_KNOWN = "We found dates and times, but not in a layout we can read. Save the chat as a WhatsApp export, a CSV or a JSON file, or copy it as lines like \"Name: message\"."
NO_NAMES = "We could not find who wrote the messages. Fill in the sender column and try again."
NO_COLUMNS = "This looks like a table, but we could not find the columns for who wrote it and for the text. Use the titles Sender and Message in the first row."

# said next to a chat that was read
NO_TIMES = "We found no times we can use, so the time frame cannot be used and patterns about timing cannot be checked."
RELATIVE_NOTE = "This file has no dates, only the seconds since the first message. The gaps between messages are right. The dates are not real."
ZONE_NOTE = "Some times had a time zone. We read the time as written and left the zone out."
CALENDAR_NOTE = "The years in this file look like another calendar (Persian or Islamic). We read the dates as written. The gaps between messages are right, but the dates shown are not the usual years."
BUDDHIST_NOTE = "The years in this file were in the Buddhist calendar. We changed them to the usual years."
ZONES_CHANGED_NOTE = "The times in this file had different time zones. We changed them all to one time zone, so the gaps between messages are right."
ZONES_MIXED_NOTE = "The times in this file had different time zones. We read them as written, so the gaps between messages may be wrong."
NEWEST_FIRST = "This file lists the newest message first, so we turned it around."

# a text file whose letters we cannot read (saved in an old way that is not the common one for Windows or Mac)
LETTERS_NOT_READ = "We could not read the letters in this file. Open it in a text editor, save it again as a plain text file, or copy and paste the text."

# the file is a picture, a program or some other file that has no text
DOCUMENT_NOTE = "This file is not a chat. Felixa read it as a comments section: each paragraph or line is one comment from a different person. People may be reacting to what they see, not talking to each other."
SALVAGED_NOTE = "Felixa could not open this kind of file, so it took out the words it could find. Some words may be missing or out of order."
NO_WORDS_FOUND = "Felixa took this file in, but found no words in it that it could read. Try a file with text in it, or paste the text."
NOT_A_TEXT_FILE = "This looks like a program or picture file, not a chat. Use a text, WhatsApp export, CSV, JSON, Word or PDF file with text. Archives, mail, web pages, slides and message databases are read too."
LOOKS_LOCKED = "This file looks locked or packed, so Felixa cannot read it. If it is a locked backup (for example from WhatsApp or Signal), unlock it in that app first, then export the chat."

# a picture: Felixa can read the words in it on a Mac (the page is told with `offer: "ocr"`, see ocr_routes.py)
IS_A_PICTURE = "This is a picture. Felixa can read the words in pictures on a Mac. It does not judge faces or photos."
OFFER_PDF = "This PDF is made of pictures of pages. Felixa can read the words in them on this computer."
OFFER_PDF_GARBLED = "The text inside this PDF could not be read properly. Felixa can read the words on its pages as pictures, on this computer."

# a file that can hold text, but holds none
NO_TEXT_PDF = "This PDF is made of pictures of pages, so there is no text for Felixa to read. Save the chat as a text file, or copy and paste the text."
NO_TEXT_PDF_GARBLED = "The text inside this PDF could not be read properly, so there is no text for Felixa to read. Save the chat as a text file, or copy and paste the text."
NO_TEXT_WORD = "This Word file has no text in it. It may hold only pictures. Save the chat as a text file, or copy and paste the text."
NO_TEXT_SHEET = "This spreadsheet has no text in it. Save the chat as a text file, or copy and paste the text."

# a file that cannot be opened
NO_PDF_READER = "Reading PDF files needs the pypdf package. Install it with: pip install pypdf"
PDF_LOCKED = "This PDF is locked with a password. Save an unlocked copy, or copy and paste the text."
PDF_BROKEN = "We could not open that PDF. Save the chat as a text file, or copy and paste the text."
WORD_BROKEN = "We could not open that Word file. Save it again as .docx or as a text file, or copy and paste the text."
SHEET_BROKEN = "We could not open that spreadsheet. Save it again as .xlsx or .csv, or copy and paste the text."
TOO_COMPLEX = "That file holds more than Felixa can read. Cut the chat down, or save a shorter part of it."
HAS_DTD = "That file has a part that Felixa will not open, for safety. Save the chat as a text file, or copy and paste the text."      # a DOCTYPE or an ENTITY in an XML part (an entity trick can make a small file huge)

# a file that is too big for the memory of this computer (limits.py). There is no other size limit, so no megabyte figure is named here, unless the owner set one with PTB_MAX_UPLOAD_MB (`over_set_limit`)
TOO_BIG_MEMORY = "This file is too big for the memory of this computer. Felixa reads files in memory only and writes nothing to disk. Cut the chat into smaller parts, or use a computer with more memory."
UNPACKS_TOO_BIG = "This file unpacks into more than the memory of this computer can hold, so Felixa stopped. Unpack it yourself and choose just the chat file."
OUT_OF_MEMORY = "This computer ran out of memory while reading that file, so Felixa stopped. Nothing was saved. Cut the chat into smaller parts and try again."
READING_STOPPED = "Reading was stopped."


def over_set_limit(mb: float) -> str:
    """Said when a size limit was set on purpose (PTB_MAX_UPLOAD_MB) and the file is over it."""
    return f"This file is over the size limit set for this app, {mb:g} MB. Choose a smaller file, or ask whoever set up Felixa to raise the limit."


# archives (archives.py): zip, gzip, bzip2, xz and tar files are opened, and the chat inside is read
ARCHIVE_EMPTY = "This archive is empty. Choose the file that holds the chat."
ARCHIVE_LOCKED = "This archive is locked with a password. Felixa cannot open it. Unlock it and choose the chat file inside."
ARCHIVE_BROKEN = "We could not open that archive. It may be damaged. Unpack it yourself and choose the chat file inside."
ARCHIVE_NO_CHAT = "Felixa opened this archive, but found no file that holds a chat. Unpack it and choose the chat file yourself."
ARCHIVE_ONLY_MEDIA = "This archive holds no file with a chat in it: only pictures, sounds, videos or other files that are not text. Unpack it and choose the chat file, the pictures, or a voice file to turn into text."
ARCHIVE_CUT_OFF = "The archive is damaged or cut off. Felixa read the files that come before the damage, so some of the chat may be missing."
ARCHIVE_TOO_DEEP = "This archive holds archives inside archives, more levels than Felixa opens. Unpack it yourself and choose the chat file."
ARCHIVE_UNSUPPORTED = "This archive is packed in a way Felixa cannot open. Unpack it yourself and choose the chat file inside."
ARCHIVE_SEVERAL = "More than one file in the archive looks like a chat. Felixa read the one with the most messages. To read another one, unpack the archive and choose that file."


def archive_used(name: str, others: int) -> str:
    """Said next to a chat that was read from a file inside an archive: which file, and how many others were set aside."""
    base = f"Felixa opened the archive and read the file \"{name}\"."
    if others <= 0: return base
    return base + (" It set aside 1 other file." if others == 1 else f" It set aside {others:,} other files.")


def archive_outer_note(n: int) -> str:
    """Said when the file that was read is itself an archive inside an archive: the inner one says which file it read, and this says what the outer one held besides."""
    return "The archive also held 1 other file. Felixa set it aside." if n == 1 else f"The archive also held {n:,} other files. Felixa set them aside."


def archive_locked_note(n: int) -> str:
    return "1 file in the archive is locked with a password, so Felixa did not read it." if n == 1 else f"{n:,} files in the archive are locked with a password, so Felixa did not read them."


def archive_too_big_note(n: int) -> str:
    return "1 file in the archive is too big for the memory of this computer, so Felixa did not read it." if n == 1 else f"{n:,} files in the archive are too big for the memory of this computer, so Felixa did not read them."


def archive_unreadable_note(n: int) -> str:
    return "1 file in the archive could not be opened, so Felixa did not read it." if n == 1 else f"{n:,} files in the archive could not be opened, so Felixa did not read them."


def kind_not_open(kind: str) -> str:
    """A kind of archive that Felixa cannot open (zstd; 7z and rar when the helper programs are switched off): what it is, and what to do."""
    return f"This is a {kind} archive. Felixa cannot open that kind. Unpack it and choose the chat file inside."


# other files that hold no chat Felixa can read
OLD_OFFICE = "This is an old Word, Excel or PowerPoint file. Felixa cannot open that kind. Save it again as .docx or .xlsx, or as a text file, and choose that."
OFFICE_LOCKED = "This Word or Excel file is locked with a password. Felixa cannot open it. Save an unlocked copy, and choose that."
OLD_EXCEL = "This is an old Excel file. Felixa cannot open that kind. Save it again as .xlsx or .csv, and choose that."
OLD_POWERPOINT = "This is an old PowerPoint file. Felixa reads chats, not slides. Copy the words into a text file, or paste them."
IS_OUTLOOK = "This is an Outlook message file. Felixa cannot open that kind. Save the mail as .eml or as a text file, and choose that."
IS_SOUND = "This is a sound file. Felixa can turn speech into text on the Transcribe tab. Use that, then check the text."
IS_VIDEO = "This is a video. Felixa cannot read video. If people talk in it, try the Transcribe tab."
IS_PROGRAM = "This is a program, not a chat. Felixa cannot read it."
IS_DATABASE = "This database file could not be read as a chat. It may be damaged or locked, or hold no chat. Export the chat from the app as text, CSV or JSON, and choose that."
DB_CUT_OFF = "The database is damaged. Felixa read the messages that come before the damage, so some of the chat may be missing."
DB_WAL_NOTE = "The app that made this database keeps its newest messages in a second file that was not sent. The last few messages may be missing."
DB_TIME_NOTE = "The times in this database are exact moments. Felixa shows them in this computer's time zone."


def database_used(n: int) -> str:
    """Said next to a chat that was read from a database that holds more than one conversation: how many there were. The one that was read is never named."""
    return f"This database holds {n:,} conversations. Felixa read the one with the most messages and set aside " + ("1 other." if n == 2 else f"{n - 1:,} others.")

IS_SLIDES = "This is a presentation with slides. Felixa reads chats, not slides. Copy the words into a text file, or paste them."
ODF_BROKEN = "We could not open that LibreOffice file. Save it again as .docx or as a text file, or copy and paste the text."
ODF_LOCKED = "This LibreOffice file is locked with a password. Save an unlocked copy, or copy and paste the text."
NO_TEXT_OPEN_DOC = "This LibreOffice file has no text in it. It may hold only pictures. Save the chat as a text file, or copy and paste the text."
PPTX_BROKEN = "We could not open that PowerPoint file. Save it again as .pptx, or copy and paste the words into a text file."
IS_IWORK = "This is an Apple Pages, Numbers or Keynote file. Felixa cannot open that kind. In that app choose File, Export To, then Word, Excel or PDF, and choose the new file."
IS_BOOK = "This is an ebook, not a chat. Felixa does not read books."
SUBTITLES_ONE_VOICE = "These subtitles do not say who spoke, so Felixa read every line as one speaker called Speaker. Patterns between people cannot be found in it."
NO_TEXT_BOOK = "This ebook has no text in it. Save the chat as a text file, or copy and paste the text."
IS_SUBTITLES = "This looks like subtitles. They do not say who spoke, so there is no conversation to read. Use a transcript that names the speakers."
NO_TEXT_WEBARCHIVE = "This saved web page has no text in it. Save the chat as a text file, or copy and paste the text."
NO_TEXT_RTF = "This document has no text in it. Save the chat as a text file, or copy and paste the text."
NO_TEXT_HTML = "This web page has no text in it. Save the chat as a text file, or copy and paste the text."
NO_TEXT_MAIL = "This mail has no text in it. Save the chat as a text file, or copy and paste the text."


def pictures_in_pdf_note(pictures: int, pages: int) -> str:
    """Said next to a chat that was read from a PDF that also has pages without text."""
    if pictures == 1: return f"1 of the {pages:,} pages in this PDF is a picture. Felixa cannot read pictures, so messages on that page are missing."
    return f"{pictures:,} of the {pages:,} pages in this PDF are pictures. Felixa cannot read pictures, so messages on those pages are missing."


def pictures_in_pdf_why(pictures: int, pages: int) -> str:
    """Added to the 'does not look like a chat' message when the pages that do have text are not a chat."""
    if pictures == 1: return f"1 of the {pages:,} pages in this PDF is a picture, and Felixa cannot read pictures."
    return f"{pictures:,} of the {pages:,} pages in this PDF are pictures, and Felixa cannot read pictures."


def pictures_in_pdf_offer(pictures: int, pages: int) -> str:
    """Added to the 'does not look like a chat' message when some pages are pictures and this computer can read them."""
    if pictures == 1: return f"1 of the {pages:,} pages in this PDF is a picture. Felixa can read the words in it on this computer."
    return f"{pictures:,} of the {pages:,} pages in this PDF are pictures. Felixa can read the words in them on this computer."


def pictures_in_word_note(pictures: int) -> str:
    if pictures == 1: return "This Word file has 1 picture. Felixa cannot read pictures, so anything that is only in a picture is missing."
    return f"This Word file has {pictures:,} pictures. Felixa cannot read pictures, so anything that is only in a picture is missing."


def pdf_cut_note(read: int, pages: int) -> str:
    return f"This PDF is long. Felixa read the first {read:,} of its {pages:,} pages."


def sheet_note(sheets: int) -> str:
    return f"This spreadsheet has {sheets:,} sheets. Felixa read only the first one."


def cut_note() -> str:
    return "This file is very long. Felixa read the first part of it."


def latest_part_note() -> str:
    """A text file with more lines (or a table with more rows) than the reader takes is read from its end, so the latest messages are the ones that count."""
    return "This file is very long. Felixa read only the latest part of it."


def folded_lines_note(n: int) -> str:
    """Lines of a file of "Name: text" lines that start like a name, but that were kept inside the message before them (the name is a word like "Note", or does not look like a person). They are counted, never shown."""
    if n == 1: return "1 line starts like a name, but we kept it inside the message before it. If it is a person, check the people listed here."
    return f"{n:,} lines start like a name, but we kept them inside the messages before them. If they are people, check the people listed here."


def pdf_big_pages_note(n: int) -> str:
    """Pages of a PDF whose drawing instructions are far bigger than a page of text can need; they are skipped (a few KB of PDF can unpack to gigabytes)."""
    if n == 1: return "1 page of this PDF is too complex to read, so Felixa skipped it."
    return f"{n:,} pages of this PDF are too complex to read, so Felixa skipped them."


def nameless_note(n: int) -> str:
    """Rows of a table or JSON file that have text but no name we can read. They are left out, and counted here."""
    return "1 message was left out: we could not read who wrote it." if n == 1 else f"{n:,} messages were left out: we could not read who wrote them."


def name_left_out_note(label: str | None, lines: int) -> str:
    """Lines of a dated chat whose name could not be read as a name. `label` is the name as written (None when it is not fit to be shown)."""
    what = "1 line" if lines == 1 else f"{lines:,} lines"
    if label is None: return f"{what} with a name we could not read {'was' if lines == 1 else 'were'} left out."
    return f"{what} from \"{label}\" {'was' if lines == 1 else 'were'} left out. We could not read that as a name."


def more_names_left_out_note(lines: int) -> str:
    if lines == 1: return "1 more line with another name we could not read was left out."
    return f"{lines:,} more lines with other names we could not read were left out."
