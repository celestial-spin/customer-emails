# Next session: AHS customer emails

*Written 2 December 2026. Check what it says against disk before acting (invariant 8).*

Read CLAUDE.md, then this.

## Where things stand

- `out/trial-2027-11-01_to_2027-11-14/`: the trial, prepared 28 November 2026 from that
  day's Gas Service Due export. 39 emails ready, none sent, no `sent-log.csv` yet. One
  more customer is in its `check.csv` (a name with a character other than a letter,
  hyphen or apostrophe) and gets no email unless Phil says otherwise.
- The Zoho app password was **not** in the Keychain on 2 December (no item named
  `customer-emails-zoho`). The steps for Phil are in
  `~/Desktop/prompts-2026-11-28/zoho-password-to-keychain.txt`.
- The office email's spam fault of August 2026 is fixed (Phil, 1 December 2026: the
  email had been poorly configured at the start), so delivery is not a doubt for the trial.

## Who moves first

Phil: stores the password and says "password stored".

## The first job

Check the Keychain item exists (`security find-generic-password -s customer-emails-zoho`,
without `-w`; never show the password). Then
`python3 send.py out/trial-2027-11-01_to_2027-11-14 --test` sends the first email to the
office mailbox only. Phil reads it there and checks a copy shows in Sent. The send to the
39 customers waits for his word for that folder.
