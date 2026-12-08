# Next session: AHS customer emails

*Written 8 December 2026 at close. Check it against disk before acting (invariant 8).*

Read CLAUDE.md (it loads by itself), then this.

## Where things stand

- **Sent** (service-to-summer): every service of Monday 2 to Sunday 8 November 2026,
  21 emails, in three folders: `out/trial-test-serviced-2026-11-02` (4),
  `out/trial-serviced-2026-11-03` (5), `out/trial-serviced-2026-11-04_to_2026-11-08` (12).
  Phil's own house was left out on his word.
- **Replies** (8 December): 8 of 21, all yes, all asking for the reminder. Phil changed all
  8 due dates in GES; all 8 have had the reminder answer. One also had the email-changed
  answer (`respond.py --email-changed`, built today).
- **Logs on disk, rows at close:** sent-log.csv 21, dates-log.csv 3, responses-log.csv 9,
  greetings-by-hand.csv 4. If any is lower, stop and tell Phil.
- **Backup:** Time Machine ran 8 December 2026 at 17:38 (the Seagate drive); the five
  files above and settings.local.json in it are identical to those on disk.
- **Tests:** 76, all OK.

## Waiting on

- Phil: a fresh Gas Service Due export, so replies.py and conversion.py see the 8 changed
  dates (the newest is 4 December).
- Jade: the duplicate record (CLAUDE.md, What comes next, item 3).
- Baxi: its answer to Phil's email (item 3b).

## The first job

Ask Phil for the fresh export if there is none newer than 4 December in
`~/Projects/AHS/data/ges-exports/`; then `python3 replies.py` and `python3 conversion.py`,
and check the 8 show "replied, changed" and the chart shows 8 rescheduled. Answer any new
reply with `respond.py` once Phil says GES is changed. The next tranche,
`prepare.py --next-week` (services from Monday 9 November 2026), only when Phil asks.
