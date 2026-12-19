# Next session: AHS customer emails

*Written 19 December 2026 at close. Check it against disk before acting (invariant 8).*

Read CLAUDE.md (it loads by itself), then this.

## Where things stand

- **Emailed:** 68 properties in six service weeks (dates-log.csv): 2, 3 and 4–8 November,
  9–15 November, 19–25 October (April) and 12–18 October (late April, `--days-later 10`,
  sent 17 December).
- **Answers:** every yes entered in GES has had its answer (responses-log.csv), except
  three from the late-April week. Jade's list is
  `~/Desktop/prompts-2026-12-19/for-jade-ges-updates.txt`. Once Phil says they are
  changed, run `respond.py --address … --reminder` for each. The date comes from the
  folder, so no `--new-due`.
- **On hold:** one yes from the 9–15 November week asked for a new-boiler quote. Phil is
  arranging it. Its due date stays as it is until he says.
- **Texts:** 27 prepared on Saturday 19 December were not sent (texts go on weekdays) and
  are in a superseded folder. Credits left: 39.
- **Logs, rows at close:** sent-log 68, dates-log 6, responses-log 16, replies-log 21,
  texts-log 9, figures-log 12, greetings-by-hand 4. If any is lower, stop and tell Phil.
- **Tests:** 94, all OK. **Backup:** not known; the sandbox blocks `tmutil`.
- **Messages:** sandbox results sent to the `~/.claude` session ("eco"), 19 December.

## The first job (Monday 21 December)

The texts. Ask Phil for a fresh Gas Service Due export and move it into
`~/Projects/AHS/data/ges-exports/` (allowed now). Then run `python3 texts.py prepare`
on its own, with nothing added. Expect about 34 texts, the late-April week's included.
Then `texts.py send <folder> --test`, and `--send --expect N` on Phil's word. Then
`replies.py` and `conversion.py` for the figures. conversion.py's chart folder is outside
this project, so it may be refused: say so if it is.

## Later, on Phil's word

`prepare.py --next-week` (services from Monday 16 November 2026); services 1–11 October
(lower priority); Baxi's answer (item 3b).
