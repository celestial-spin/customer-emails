# Next session: AHS customer emails

*Written 24 December 2026 at close. Check it against disk before acting (invariant 8).*

Read CLAUDE.md (it loads by itself), then this.

## Where things stand

- **Emailed:** 95 properties, services 12 October to 22 November 2026, no gap; the last 14
  on 24 December. Next, on Phil's word: `--next-week`, services from 23 November.
- **Texts:** none sent since 21 December. About 5 credits left.
- **Parked until after Christmas:** seven answers, two dates to check with Jade, one
  greeting needed, one out-of-office: `out/parked-answers-2026-12-24.txt`. Raise it with
  Phil. One of the seven also waits on his new-boiler quote.
- **Lapsed (missed-service) emails:** on hold until Phil says (CLAUDE.md, 3d). Not built.
- **Python:** stay on 3.9.6 for now (CLAUDE.md, 3g).
- **Logs, rows:** sent-log 95, dates-log 8, responses-log 19, replies-log 28, texts-log 43,
  figures-log 12, sms-credits 35, greetings-by-hand 4. If any is lower, stop and tell Phil.
- **Tests:** 96, all OK. **Last backup:** 24 December 12:34, before that day's 14 sends.
- **Messages:** one sent to the console and one received, 24 December, on Python 3.14.

## The first job: texts, Tuesday 29 December

1. Ask Phil for a fresh Gas Service Due export (at most 2 days old); file it.
2. `python3 texts.py prepare`, show Phil the list. Up to 22: 10 emailed 21 December, 12
   emailed 24 December, less replies.
3. Test, then send on Phil's word. Phil wants the credit to run out in this round, to see
   The SMS Works's real refusal; record it, then the same command finishes after a top-up.
4. `python3 replies.py`, then `python3 conversion.py`, for the figures (last run
   17 December; the sandbox may refuse its chart).

Then the parked answers, once Jade has changed the dates in GES.
