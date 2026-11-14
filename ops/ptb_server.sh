#!/bin/bash
# Starts PTB for launchd (com.felixa.ptb.server): the same as ./run.sh, with a PATH that finds the `claude` command and the other tools (launchd starts with a short PATH, and Claude would show as unavailable).
cd "$HOME/Library/Application Support/PTB/app" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
exec ./run.sh
