# Next session: AHS customer emails

*Written 21 December 2026 at close. Check it against disk before acting (invariant 8).*

Read CLAUDE.md (it loads by itself), then this.

## Where things stand

- **Emailed:** 81 properties, services Monday 12 October to Sunday 15 November 2026 with
  no gap (dates-log.csv). Services 1 to 11 October are not sent (Phil: enough for now).
  Next, on Phil's word: `--next-week`, services from Monday 16 November.
- **Answers:** every yes received has been entered in GES and answered, except one waiting
  on a new-boiler quote from Phil (9–15 November week; see `out/replies/summary.txt`).
- **Texts:** 34 sent 21 December (`out/texts-2026-12-21`). About 5 credits left
  (`sms-credits.csv`). The 26 October–1 November week's texts were due Christmas Eve:
  send them on **Tuesday 29 December**. Phil wants the credit to run out on that round, to
  see The SMS Works's real refusal; texts.py stops and finishes after a top-up.
- **Logs, rows at close:** sent-log 81, dates-log 7, responses-log 19, replies-log 21,
  texts-log 43, figures-log 12, sms-credits 35, greetings-by-hand 4. If any is lower,
  stop and tell Phil.
- **Tests:** 96, all OK. **Backup:** not known; the sandbox blocks `tmutil`.
- **Messages this session:** with the console (console-bf at the end), on the
  missed-service reminder; all recorded in CLAUDE.md, item 3d.

## Added 24 December 2026

- **Parked until after Christmas** (Phil): the answers to seven customers who replied, and
  two dates to check with Jade. The list, with the new due dates, is
  `out/parked-answers-2026-12-24.txt` (out of git). Raise it at the next session.
- **Invites**, services 16 to 22 November: 14 sent 24 December, none
  failed (`out/serviced-2026-11-16_to_2026-11-22`). Rows now: sent-log 95, dates-log 8.
  Emailed in all: 95 properties, services 12 October to 22 November 2026. One is
  held back for a greeting. Their texts can join the Tuesday 29 December round.
- **Lapsed (missed-service) emails:** none to be sent yet (Phil, 24 December).

- **Python 3.14.11** was installed on 24 December beside 3.9.6, which `python3` still
  runs. Tests pass on 3.14 (96), but it has no security certificates, so it could not
  reach Zoho or The SMS Works. Do not run `Update Shell Profile.command`. Suggested, not
  decided by Phil: move this project after the 29 December texts (certificates, by Phil;
  the `python3` rules, in a `~/.claude` session; then a mailbox read and the two tests).
  **Message sent** to the console the same day with these findings, asking whether it has
  a plan for the other projects. **Answered** the same day: the order is Phil's to decide,
  an open line in `~/.claude/PLAN.md`; the console suggests updating Apple's Command Line
  Tools after a backup, then one project at a time, customer-emails and AI-Brain first.
  Phil has been asked to run `Install Certificates.command`; not done then.
- **An out-of-office counts as a reply**: one of the 14 (away until 11 January) will get
  no text on 29 December; see `out/parked-answers-2026-12-24.txt`.

## The first job: build the missed-service reminder (CLAUDE.md, item 3d)

The first run is aimed at **Tuesday 5 January 2027**. Every rule is in item 3d: start date
1 December 2026, fixed; anniversary up to 8 weeks ahead; past first; about 30 a run; a
never-twice log; a runs record the console reads (named as a run-time file on both sides);
"our last visit" wording, no offer, no STOP line; bookings counted as services done since.
The preparing step runs start to finish with nothing asked (console standard 17).
Draft the wording for Phil first: **he approves it before the first send.** Tell the
console (by message, if open) when it is built.
