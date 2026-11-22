// The kinds of file the Upload step names, and what it says about a folder and about a sound that reached the server (2026-11-03: "allow to upload all kind of files").
// The server decides what a file is by its content (server/ptb_app/filetypes.py); these words only tell the person what can be chosen. Plain words, up to 26 words in a sentence.
export const MORE_KINDS = ['Messages or WhatsApp database', '7z or rar', 'LibreOffice', 'PowerPoint', 'JSON Lines', 'Subtitles', 'Old Excel and PowerPoint', 'Outlook message', 'Ebook', 'Pages, Numbers, Keynote'];          // after the kinds that were there before (steps.js keeps those)
// Every kind that can be added, in the order the page names them (shown in "How to read this", not on the Upload page).
export const BASE_KINDS = ['WhatsApp export (.txt or zip)', 'Slack or Teams lines', '"Name: text" lines', 'CSV', 'JSON', 'Email', 'PDF', 'Word', 'Excel', 'Web page', 'RTF', 'Zip, gzip or tar'];
export const ALL_KINDS = [...BASE_KINDS, ...MORE_KINDS, 'Pictures of a chat'];
export const DB_HELP = 'A Messages or WhatsApp database holds many chats. Felixa reads the biggest one.';
export const IS_FOLDER = 'This is a folder, and Felixa reads files. Compress the folder into one archive (right-click, then Compress), and choose that.';
export const VOICE_OFFER = 'Turn the speech into text';
export const VOICE_TITLE = 'This file has sound in it';

// True when something dropped is a folder. Must be asked INSIDE the drop event: the browser lets go of the list of dropped things when the event ends.
// A browser that cannot tell (no webkitGetAsEntry) says no, and a folder then arrives as a file that cannot be read, which the server answers in its own words.
export function droppedFolder(dt) {
  try {
    const items = dt && dt.items ? Array.from(dt.items) : [];
    return items.some((it) => it && it.kind === 'file' && typeof it.webkitGetAsEntry === 'function' && !!(it.webkitGetAsEntry() || {}).isDirectory);
  } catch { return false; }
}
