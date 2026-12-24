# CLOSE.md: how a session here ends

*Written 2 December 2026, on Phil's word (invariant 9: anything that must happen at close
is a step here). Widened 8 December 2026 (Phil: a new session must start again with no loss
of data, context or process).* Six steps, in order. Any ⚠ blocks the close until it is
resolved. Phil starts it by saying "close" (or "end the session", "wrap up"); run it also
before a long gap, and whenever Phil asks for a handover.

**How the next session picks up.** CLAUDE.md loads by itself and tells the session to
read `handovers/next-session-prompt.md` first and check it against disk. Everything of
value must therefore be in one of: CLAUDE.md, the next-session prompt, the code and
templates (git), or the logs and folders on disk named in the prompt. Nothing may live
only in the conversation, the session's scratchpad (temporary, wiped) or Phil's memory.

**1. Sort what the session left.** Go back through the whole session, the conversation as
well as the commits, for anything decided, anything discussed but not decided, anything
for another project or for the rules every project keeps, and anything promised. Put each
in the one place below that someone opens at a known moment. If none fits, ask Phil.

| The item is | Where it goes | Opened by, when |
|---|---|---|
| A decision about the emails or the tool | CLAUDE.md, "The first use, as Phil decided it" (or a new section for a later use) | every session here, at the start |
| What happens next, or what we are waiting on (Phil, Jade, a reply period) | CLAUDE.md, "What comes next" | every session here, at the start |
| Something for another project | that project's own route (for the console, `console/REQUESTS.md`) | Phil, carrying it into that project's session |
| A rule every project should keep, or a change to `~/.claude/CLAUDE.md` | one dated line in `~/.claude/PLAN.md`, "Open decisions, and whose", committed and pushed there; tell Phil in the closing message | Phil, when he opens a session in `~/.claude` |
| A promise to Phil, or the next session's first job | the next-session prompt (step 4) | the next session, at open |
| A fact or preference of Phil's that other projects may want | a memory in AI-Brain | any session's memory search |
| A script, template or wording written during the session (the scratchpad, a one-off) that will be wanted again | into the project as code or a template, with a test, committed | every session, as part of the tool |
| Text Phil carried elsewhere (`~/Desktop/prompts-<date>/`), or a message sent to or received from another open session, that is a record of what was sent or agreed (the Baxi email) | its gist and date in CLAUDE.md, and in the prompt the file's path, or for a message the other session's name and the date; ask Phil before copying names into git | every session here, at the start |

**2. No customer data in git** (invariant 4; console standard 12). This must print ✓:

```bash
cd ~/Projects/AHS/customer-emails && {
  bad=$( { git ls-files; git ls-files --others --exclude-standard; } \
    | grep -E '^out/|sent-log|settings\.local\.json|messages\.json|previews\.txt|\.csv$' \
    | grep -v '^tests/' || true)
  if [ -z "$bad" ]; then echo "✓ no customer data tracked or waiting to be added"
  else echo "⚠ customer data tracked or waiting to be added:"; printf '   %s\n' $bad; fi
}
```

**3. The data outside git is there, and backed up.** The logs that say who has been
emailed and answered live only on this Mac: `sent-log.csv`, `dates-log.csv`,
`responses-log.csv`, `replies-log.csv`, `texts-log.csv`, `figures-log.csv`,
`sms-credits.csv`, `greetings-by-hand.csv`, `settings.local.json` and `out/`. Count the
rows (header excluded) for the prompt, so the next session can check nothing was lost:

```bash
cd ~/Projects/AHS/customer-emails && for f in sent-log.csv dates-log.csv responses-log.csv replies-log.csv texts-log.csv figures-log.csv sms-credits.csv greetings-by-hand.csv; do
  [ -f "$f" ] && printf '%s: %s rows\n' "$f" "$(( $(wc -l < "$f") - 1 ))" || echo "$f: none yet"; done
```

Then `tmutil latestbackup` as a command on its own (with anything added, the sandbox
refuses it). A backup older than the day's last send does not hold that send's log rows.

If `tmutil` gives no date (the backup drive, a Seagate Expansion Drive, not plugged in),
tell Phil in the closing message when the last backup was, if known, and that these files
are on this Mac only until it runs. Never delete or rewrite them.

**4. Tests pass.** `python3 -m unittest discover -s tests`, and say the count in the
closing message.

**5. Next-session prompt.** Overwrite `handovers/next-session-prompt.md`, never patch it:
where things stand (which folders are prepared, what has been sent, what is waiting on
whom), the row counts from step 3, what to read, and the first job. Under 300 words.
Facts that must outlive the next session go in CLAUDE.md, not here: the prompt is
overwritten at every close. If the session continues after a
close, the next close rewrites it whole.

**6. Commit and push.** Message written to a file and committed with `git commit -F`;
then `git push`, and `git status` says the branch is up to date with 'origin/main' and
there is nothing to commit.
