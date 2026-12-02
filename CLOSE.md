# CLOSE.md: how a session here ends

*Written 2 December 2026, on Phil's word (invariant 9: anything that must happen at close
is a step here).* Five steps, in order. Any ⚠ blocks the close until it is resolved.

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

**3. Tests pass.** `python3 -m unittest discover -s tests`, and say the count in the
closing message.

**4. Next-session prompt.** Overwrite `handovers/next-session-prompt.md`, never patch it:
where things stand (which folders are prepared, what has been sent, what is waiting on
whom), what to read, and the first job. Under 300 words. If the session continues after a
close, the next close rewrites it whole.

**5. Commit and push.** Message written to a file and committed with `git commit -F`;
then `git push`, and `git status` says the branch is up to date with 'origin/main' and
there is nothing to commit.
