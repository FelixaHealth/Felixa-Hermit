import { ocrError } from './ocr_core.js';

const NOT_A_CHAT = 'This does not look like a chat. Try a WhatsApp export, lines like "Name: message", a CSV, a JSON file, a mail, a web page or a message database.';      // the server's own sentence for a file it cannot read as a chat (file_messages.py)

// Turns API error codes into plain, kind messages. Unknown codes fall back to the server's own message.
export function describeError(err, ctx = {}) {
  const pic = ocrError(err, ctx);               // the picture reader has its own codes (and an offer to read the pictures)
  if (pic) return pic;
  const code = String(err?.code || '').toLowerCase();
  const server = err?.message && err.message !== err.code ? err.message : '';
  const has = (...s) => s.some((x) => code.includes(x));

  if (has('network')) return { title: 'We could not reach PTB', text: 'The PTB server on this computer did not answer. Check that it is still running, then try again.', action: 'retry' };
  // The server's own words say what to try (file_messages.py). The page adds nothing: "paste the text instead" is wrong for a file that is refused for what is in it, because the same text pasted is refused the same way.
  if (has('unreadable')) return { title: 'We could not read that file', text: server || NOT_A_CHAT, action: 'upload' };
  // There is no fixed size limit: the server's own words name the memory of this computer (or the limit that was set on purpose). A number is shown only when the page knows one.
  if (has('too_large', 'toolarge', 'payload', 'http_413')) return { title: 'That file is too big', text: server || (ctx.maxMb ? `Files can be up to ${ctx.maxMb} MB. Cut the chat down, or export a shorter time, and try again.` : 'This file is too big for the memory of this computer. Cut the chat into smaller parts, and try again.'), action: 'upload' };
  // A file that is not a chat Felixa can read (a sound, a program, an archive of another kind, a PDF of pictures, a page with no words): the server says what it is and what to do.
  if (has('not_a_text_file', 'no_text_in_file')) return { title: 'We could not read that file', text: server || NOT_A_CHAT, action: 'upload' };
  if (has('cancelled')) return { title: 'Stopped', text: server || 'Reading was stopped.', action: 'upload' };
  if (has('empty', 'no_messages')) return { title: 'There are no messages to read', text: server || 'The file looks empty. Please check it and try again.', action: 'upload' };
  if (has('upload_not_found', 'expired', 'unknown_upload', 'upload_gone')) return { title: 'Your upload is gone', text: 'PTB forgets a chat after 60 minutes, when you delete it, and when PTB is started again. Please add the chat again.', action: 'upload' };
  if (has('job_not_found', 'unknown_job')) return { title: 'That run is gone', text: 'Please run it again.', action: 'review' };
  if (has('cli_missing')) return { title: 'The Claude command was not found', text: 'Claude needs the Claude command on this computer, and it is not installed. Pick Word rules (no AI) or the Felixa PTB engine instead.', action: 'engine' };
  if (has('cli_login')) return { title: 'Claude is not signed in', text: 'Open a terminal, run claude once and sign in, then try again. Or pick Word rules (no AI) or Ollama.', action: 'engine' };
  if (has('consent')) return { title: 'One more tick needed', text: 'To use a cloud engine, tick the box that says your chat text is sent to Anthropic.', action: 'engine' };
  // The page has no place to type a key. A key comes from ANTHROPIC_API_KEY in the shell or in the .env file next to run.sh, and PTB reads it when it starts.
  if (has('key_invalid', 'invalid_key', 'auth', 'http_401', 'http_403')) return { title: 'Your Anthropic key did not work', text: 'Anthropic did not accept the key in ANTHROPIC_API_KEY (or .env). Fix it and start PTB again, or pick Word rules.', action: 'engine' };
  if (has('key', 'anthropic_unavailable', 'not_configured')) return { title: 'No Anthropic key yet', text: 'PTB found no key in ANTHROPIC_API_KEY (or .env). Add one and start PTB again, or pick Word rules (no AI) or Ollama.', action: 'engine' };
  if (has('ollama')) return { title: 'Ollama is not answering', text: 'Start Ollama on this computer, or pick Word rules (no AI). They always work.', action: 'engine' };
  if (has('model')) return { title: 'That AI model is not available', text: server || 'Please pick another one in the Engine step.', action: 'engine' };
  if (has('chat_busy', 'rate_limit')) return { title: 'Felixa is busy', text: 'Too many questions at once. Wait a few seconds and ask again.', action: 'retry' };
  if (has('rate', 'overload', '429', '529')) return { title: 'The engine is busy', text: 'Too many requests at once. Wait a moment and run again.', action: 'retry' };
  if (has('timeout', '504')) return { title: 'That took too long', text: 'The engine did not finish in time. Try fewer messages or a faster engine, then run again.', action: 'review' };
  if (has('422', 'validation', 'bad_request', 'invalid', '400')) return { title: 'Some choices were not accepted', text: server || 'Please go back and check your choices.', action: 'review' };
  if (has('500', 'internal', 'engine')) return { title: 'Something went wrong while reading', text: 'The engine ran into a problem. Nothing was saved. You can try again, or pick Word rules (no AI).', action: 'review' };
  return { title: 'Something went wrong', text: server || 'Please try again. If it keeps happening, start over.', action: 'retry', code: err?.code };
}
