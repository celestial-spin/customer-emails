# CLAUDE.md — AHS customer emails

*Started 28 November 2026, in a session opened in the quoting app.*

## What this is

A small tool that sends one email to a chosen group of Attenborough Heating Services'
customers, each greeted by their first name. The group and the customers' details come
from a GES export; GES itself cannot send one email to many customers (its help pages,
read 28 November 2026). The console standards load from `~/Projects/AHS/CLAUDE.md`.

Its first use: asking customers to move their yearly boiler service from winter to summer.

## The first use, as Phil decided it (28 November 2026)

- **Why.** Winter is overloaded with breakdowns and services while summer is quiet. And the
  gas leak rules changed a few weeks before: zero tolerance on any pipework leak, less
  tolerance on an appliance leak, so a minor leak found at a service now means capping the
  gas, which is far worse in winter.
- **Earlier, never later.** The next service is brought forward. Nobody goes more than 12
  months between services: boiler warranties, some home insurance and a landlord's gas
  safety check all need a service at least every 12 months. The email says so.
- **About six months.** Each customer moves to the summer month six months before their
  winter one: October to April, November to May, December to June, and so on, so the late
  summer months stay free for the late winter customers.
- **In stages, by date range.** The first stage is a trial with no discount: does the gas
  leak argument alone get customers to move? It is the customers due 1 to 14 November 2027
  (those serviced in early November 2026), sent as soon as possible; then Phil decides
  whether the process needs changing.
- **After the trial, October** (Phil, 2 December 2026): the customers due in October 2027
  go next, before 15 November onwards. November was the trial because it is colder, a
  better test (Phil, 28 November); October was always in the plan. Its new month is
  April 2027, so it must not wait long. Then `--next-week` carries on from 15 November.
- **The winter customers come through as they are serviced.** GES sets the next due date
  only once a service is done, so a customer due December 2026 to March 2027 cannot be
  asked yet (six months before is already past). After this winter's service they show in
  a fresh export as due the next winter, and the weekly routine reaches them.
- **A customer who says yes** either books a date now, if they have next year's diary, or
  replies yes and Jade changes their service due date in GES to the new month. **Where
  the dates can be changed** (Phil, 28 November and 7 December 2026): the Service Due Date
  and the Gas Safety Due Date can be changed only on the property's address page (GES
  website: Job Addresses, the property, the date box, Save). Neither can be changed in the
  Gas Record report or the Gas Service Due report. GES then
  sends its usual reminder before it, and its 60-day rule keeps them on that month every
  year after.
- **One week of due dates at a time** (Phil, 2 December 2026), so Jade is not swamped
  with calls: `prepare.py` refuses a range over 7 days and `send.py` refuses a folder
  over 7 days. So the trial goes in two folders, 1 to 7 and 8 to 14 November.
- **What the customer is asked to do** (Phil's wording, 2 December 2026): ring the office
  to book a date in the new month now, if they have next year's diary; or reply YES, and
  the records are changed so an automated reminder comes the month before the new month
  (`{{reminder_when}}`, "late March 2027": see the reminder days, under Replies; until
  7 December 2026 it said the month before, April for May, which was wrong). Keeping the old month needs nothing.
- **Talk in service dates** (Phil, 6 December 2026). GES's due date is the service date a
  year on, so its weekday is one later (a Monday service is due on a Tuesday). Tranches
  are described, and chosen, by the week the services were done, Monday to Sunday:
  `--serviced-from`/`--serviced-to` in place of the due dates, and each summary opens with
  the services' dates. The logs and `messages.json` keep due dates. The test is Monday
  2 November 2026's services (4 emails); then Tuesday 3 to Sunday 8 November 2026 by
  service date; then `--next-week` keeps to Monday-to-Sunday service weeks.
- **Each email names the property** (Phil, 7 December 2026): "This email is about the
  boiler at 17 A Road NG1 1AA." A reply shows Jade only the customer's email address,
  GES cannot be searched by email address, and a name alone can be ambiguous; a reply
  that quotes the email shows the address. From the tranche after the test (the test's
  4 emails did not name it).
- **Greeted by first name** (Phil, 6 December 2026): "Dear John". Phil asked for "Dear
  [surname]", but none of the 1,913 names in GES's export has a title (Mr, Mrs), so it
  would mean guessing titles from first names; he chose the first name. A greeting given
  by hand (greetings-by-hand.csv) is used as given.
- **Held back, first** (Phil, 2 December 2026): every tranche starts with the table of
  customers held back, the reason and what to do. Some are fixed in GES (then a fresh
  export); for others Phil says what to do. A greeting Phil gives goes in
  `greetings-by-hand.csv` and is used whenever that email address comes up.
- **GES's due-date bug** (Phil, 6 December 2026): on 2 December 2026 GES released a code
  change too early, and some properties' due dates moved into the past (a doctors' surgery:
  3 November 2027 became 7 October 2023; nobody had touched it). GES says it is a bug and
  will tell Phil when it is fixed. Until then both scripts use a stop-gap: a date now in
  the past whose record (same address, email and name) had a later date in the 28 November
  2026 export, made before the bug, takes that later date. Where one place has several
  records that cannot be paired, nothing changes and the row is held back. Dates in the
  future are never changed, so a date Jade moves after a yes stands. Each summary lists
  every date the stop-gap supplied. When GES says it is fixed: take a fresh export, check
  the surgery (the one greeted by hand) shows 3 November 2027, then give `--earlier-export none` (or change
  `STOPGAP_EXPORT` in prepare.py to None) and say so here. GES may also change the report's
  columns then (it may show both dates): a column the tool has not seen stops both scripts,
  and the tool is changed only once Phil knows what the column holds.
- **A landlord's yes** means Jade changes the property's **Gas Safety Due Date** in GES
  (Phil, 4 December 2026; not yet tried). For a landlord property the Gas Service Due
  report gives the gas safety date, and the Gas Service Due Date box is empty (a
  landlord's properties, seen in GES on 2 December 2026).
- **A landlord with several properties** due in the same tranche gets one email naming
  them (Phil, 2 December 2026: "just address the current ones"). The sent log records each
  property, so one due in a later tranche gets its own email then.
- **No "reply stop" line.** Phil: this is customer service, not marketing, and a customer
  replying "stop" would raise whether to stop their service reminders too.
- **Sent from the office mailbox** on Zoho Mail (EU), so replies come back to Jade. The
  address and the server are in `settings.local.json`; the password is in the Keychain.

## Data, and what never goes into git

- The input is GES's **Gas Service Due** report (GES web portal, Reports, Gas Service Due,
  Export Report). Its columns: Gas Service Due Date, Job Address, Customer, Contact Number,
  Email Address. Exports are kept in `~/Projects/AHS/data/ges-exports/`, dated, and never
  changed (console standard 12). The 28 November 2026 export holds every property GES has,
  due dates from 2018 to 2028; the tool picks the date range itself.
- Customers' names, emails, phone numbers and addresses never go into git (invariant 4):
  `out/`, any CSV outside `tests/`, `settings.local.json` and any send log are ignored.
  The tests use made-up customers only.
- `settings.local.json` holds the office phone number for the template's `{{office_phone}}`,
  and the sending settings: from_address, from_name, smtp_host, smtp_port and
  keychain_service (the name the Zoho password is stored under in the Keychain).
- `sent-log.csv` records every email sent, when, and whether Zoho accepted it. It is how
  a second run knows not to send to the same customer twice; never delete it.
- `dates-log.csv` records each range of due dates sent, per template, written when a real
  send starts. `prepare.py` refuses a range that overlaps one in it and lists the ranges
  done in its summary; `send.py` refuses a folder whose dates another folder has sent.
  Never delete it either. Both logs are kept out of git.
- `replies-log.csv`, `texts-log.csv` and `figures-log.csv` (out of git; never delete them):
  every email reply, every text (Texts, below), and the figures by week over time
  (Conversion, below).
- `sms-credits.csv` (out of git): the text balance from each answer of The SMS Works,
  tests included; texts.py's send step opens with "Credits left: about N" and warns when
  fewer than the texts waiting (Phil, 21 December 2026). Phil chose to let the credit run
  out on a real round to see The SMS Works's actual refusal, then build the fail
  procedure from it (texts.py already stops, and the same command finishes after a top-up).
- `greetings-by-hand.csv` (out of git): Phil's greetings for customers whose first name
  the tool cannot work out (email, first_name, decided, note). The export has no contact
  name, so a firm's contact's name must come from here.

## How to run

```
python3 prepare.py --export ../data/ges-exports/<export>.csv --due-from 2027-11-01 \
    --due-to 2027-11-07 --template templates/service-to-summer.txt --out out/<new folder>
python3 -m unittest discover -s tests
```

`prepare.py` sends nothing. It writes `send-list.csv`, `check.csv` (each row it could not
prepare and why), `previews.txt` (every email in full), `messages.json` (the same emails,
for sending) and `summary.txt` into a new folder. Its opening notes say what it does in order.

```
python3 send.py out/<folder>                         # sends nothing; counts what is waiting
python3 send.py out/<folder> --test                  # the first email, to the office mailbox only
python3 send.py out/<folder> --send --expect <N>     # to the customers, 75 seconds apart
python3 replies.py                                   # who has replied, and how to find them in GES
python3 respond.py --address "17 A Road" --reminder  # the answer to a yes; add --send on Phil's word
python3 respond.py --address "17 A Road" --email-changed new@example.com   # their email changed in GES
python3 texts.py prepare                             # texts to those who have not answered; sends nothing
python3 texts.py send out/texts-<date> --test        # the first text, to the office mobile only
```

```
python3 prepare.py --export ../data/ges-exports/<export>.csv --next-week \
    --template templates/service-to-summer.txt               # the 7 days after the last sent
```

`--allow-overlap` is the override for due dates already sent (rarely needed; the sent log
still skips everyone already emailed).

**The routine, in a session here** (Phil, 2 December 2026: every tranche is produced,
sent and recorded from a Claude Code session in this folder, not from a script or a
front end). When Phil asks for the next tranche: check the newest export in
`~/Projects/AHS/data/ges-exports/` is recent enough (ask if not); run `prepare.py
--next-week`; show Phil the held-back table first (the summary opens with it), with every
greeting for him to scan (4 December 2026: a surgery was greeted "Dear" and the first word of its name until
the business words were widened; no word list catches every business), then the dates,
the count, any greetings by hand and any one-email-for-several-properties; send the test to
the office mailbox; send to the customers only on Phil's word for that folder. The dates
are recorded by `send.py` in `dates-log.csv`, never by memory.

`send.py` sends exactly what `previews.txt` shows. Its opening notes say what it does when
Zoho refuses an address, hits its hourly limit, or refuses the login. Sending to customers
is done only on Phil's word for that folder.

## What comes next

1. The trial. The test went to the customers on 6 December 2026: the 4 whose services
   were on Monday 2 November 2026 (`out/trial-test-serviced-2026-11-02`, in sent-log.csv
   and dates-log.csv). Then services Tuesday 3 November (5 emails, 7 December 2026) and
   Wednesday 4 to Sunday 8 November 2026 (12 emails, 8 December 2026,
   `out/trial-serviced-2026-11-04_to_2026-11-08`). Phil's own house, recorded in GES under
   the firm's name, is held back and left out (Phil, 8 December 2026). Services Monday 9
   to Sunday 15 November 2026: 19 emails, 15 December 2026
   (`out/serviced-2026-11-09_to_2026-11-15`; the week's folders are named by service
   dates from here). Services Monday 16 to Sunday 22 November 2026: 14 emails,
   24 December 2026 (`out/serviced-2026-11-16_to_2026-11-22`); one held back for a
   greeting. Next, on Phil's word: `--next-week`, services from Monday
   23 November 2026. A "service date" is the due
   date less a year, not read from a gas record: two "weekend services" were a customer
   invoiced on 26 October and one with no invoice (8 December 2026). The week 1 and week 2 folders made before the test are marked
   superseded and are not sent. The password is in the
   Keychain and the test reached the office Inbox and Sent (2 December 2026). Each send
   waits on Phil's word for that folder; the week after week 1 is the recommended gap.
2. October 2027 (Phil, 15 December 2026): by service week, alongside the November weeks,
   with `--serviced-from`/`--serviced-to` (`--next-week` takes the latest date sent, so
   it is not thrown). Services Monday 19 to Sunday 25 October 2026: 18 emails sent
   15 December 2026 (`out/serviced-2026-10-19_to_2026-10-25`), moved to April as the
   six-month rule gives. Services 1 to 18 October 2026 are lower priority: done at the
   end, only if more still need moving, and their new dates are chosen afresh then, to
   fit the calendar as it stands (Phil, 15 December 2026). Services Monday 12 to Sunday 18 October 2026
   (Phil, 17 December 2026): to **late April**, with the reminder in March, so
   `--days-later 10` (the same day six months earlier plus 10 days: 22 to 28 April 2027;
   the email says "late April 2027" and "mid March 2027"). The new due date is kept in
   the folder's messages.json (`new_due_dates`), and respond.py answers a yes with it, so
   Jade sets that date in GES (the summary lists each one). 10 emails sent 17 December 2026,
   `out/serviced-2026-10-12_to_2026-10-18`; a first folder for April was superseded. Services Monday 26 October to
   Sunday 1 November 2026, the gap between the October and November weeks: 13 emails
   sent 21 December 2026, to April (`out/serviced-2026-10-26_to_2026-11-01`; one held
   back, the office's own address; two already emailed in the 12-18 October week were
   in range only because GES showed a wrong date for them, since corrected).
   Emailed now without a gap: services Monday 12 October to Sunday 22 November 2026
   (95 emails). Services 1 to 11 October 2026 (24 rows) are not sent: "12th onwards for
   October is enough for now" (Phil, 21 December 2026). If wanted later, six months
   earlier puts them in early April, which is still empty.
3. The count: `python3 conversion.py` after each fresh export (section Conversion).
   **A duplicate record** (8 December 2026): one property emailed (serviced Sunday
   8 November 2026) has two rows in the export, the old one due November 2025, both with
   the same email, so replies.py and conversion.py cannot tell which is current and show
   it as not found. Two more on 15 December 2026, so the tools now leave out a row whose
   due date was already past when the email went, where an address has several rows with
   the same email (conversion.py's classify; replies.py and texts.py use it). Jade may
   still archive the old records in GES.
   **The office's own address in GES** (11 December 2026): a customer with no email of
   their own has the office's address in GES in its place, on purpose (Phil). 4 records
   had it then. One was emailed on 8 December 2026, so that email went to the office
   itself, and the office's reply on another matter was taken for the customer's reply.
   Now: prepare.py holds such a row back (nothing to send), replies.py never counts the
   office's own message as a reply and lists the property apart, and texts.py does not
   text it (the text asks about an email they never got). That one customer was
   emailed in name only: conversion.py still counts the property among those emailed.
3a. **Reminder texts, later, not in the trial** (Phil, 6 December 2026): a short text to
   customers emailed who have not replied, 3 days after the email (Phil, 15 December 2026;
   it was two weeks, then 5 days from 10 December 2026), so the trial
   measures the email alone. Not replied = due date not moved in a fresh export (as
   conversion.py counts kept), less anyone who replied by email or rang (a no, a question,
   a booking Jade has not yet entered). A no by phone, or by any way the tool cannot
   read (Phil, 7 December 2026): the due date is moved **one day earlier** in GES as a
   mark (earlier, so nobody goes past 12 months); conversion.py counts a date one day
   from the original as "said no", not counted and listed. Email replies: anyone who
   replied but whose date is unchanged goes on a list for Jade to check (a yes may have
   been missed) and gets no reminder. Email replies are read by `replies.py` (built
   7 December 2026; see Replies). No list of calls: a no by phone is the one-day mark.
   The tool can read the office mailbox (6 December 2026): Phil turned on IMAP Access in
   Zoho Mail (Settings, Mail Accounts, the address, IMAP; Auto-Expunge and Include
   Archived emails left off), and a read-only login to imappro.zoho.eu:993 worked.
   Folders: INBOX, Drafts, Templates, Snoozed, Sent, Spam, Trash, Notification,
   Newsletter, Archive. Zoho files some mail into Notification and Newsletter by itself,
   so a search for replies covers every incoming folder, Spam and Trash included. Sent
   through a paid text service, not a phone: SMARTY's plans are for personal,
   non-commercial use (its price guide, read 6 December 2026), and EE's personal plans
   likewise by forum report only. **Built 10 December 2026: `texts.py`** (see Texts); not yet
   used: no account yet.
   **The plan** (recommended to Phil 9 December 2026; he asked for it to be recorded,
   provider not yet chosen): The SMS Works (UK, pay as you go; 4.4p a text, Phil's
   figure, 10 December 2026, though its pricing page says from 2.37p + VAT; credit never
   expires; only delivered texts charged; still the choice at 4.4p, since at about 150
   to 200 texts a year the cheapest service would save about £4; check the smallest
   purchase); Firetext the fallback (5p, 500 for £25). Sent from a name (Phil to choose: "AHS" is too
   short, see Texts), with no reply number (a rented mobile number customers can text back to, £9–13.50 a month):
   the text asks them to ring the office or reply to the email, so replies arrive where
   Jade and replies.py already look. If the first round gets few answers, a reply number
   can be tried for a month. Timing: was early January 2027, to keep two weeks clear of
   Christmas; with 5 days (Phil, 10 December 2026), those emailed 6 to 8 December are due
   a text from 11 to 13 December, and Phil is opening the account as soon as he can.
   **Replies to a text** (read 10 December 2026, thesmsworks.co.uk/sms-sender-id and
   /incoming-sms): from a sender name a phone says it cannot reply, or the reply is not
   delivered. Only a text from a mobile number can be answered: The SMS Works's reply
   number, £13.50 + VAT a month, no setup fee, cancel any time, a 7-day free trial (not
   for an account opened with a personal email address), set up within 2 working days;
   replies forwarded to an email address or a web address of our choosing, and kept in
   the account (export to a spreadsheet). Whether the office's own mobile can be the
   sender is not said there; ask The SMS Works.
   On 9 December 2026, 13 of the 21 emailed had not replied, 11 of them with a mobile in
   GES. Building it: one session; the account in the business's name, its key in the
   Keychain, sent by our own code through the service's web address (nothing installed,
   invariant 10), logged like sent-log.csv so nobody is texted twice. Check the live
   price and the smallest purchase before Phil pays.
   **GES's own reminders by text from our code** (Phil, 9 December 2026): about £100 a
   year cheaper (652 reminders, 20p with GES against about 4.4p), but not worth the risk
   while GES's data comes from hand-made exports. Recorded as a later idea in the console
   (console commit 0d75d90, DESIGN.md, Growth, Open; its GES question 16). It waits on GES
   changing its answer of 14 October 2026: no API, none planned, and exports cannot be
   scheduled or emailed (the console, 9 December 2026). The saving counted every
   reminder as a text; texts can go only to the 561 with a mobile, about £88 a year. The texts must stay a service message
   (no offer or discount); with a discount they become marketing under the ICO's rules
   (PECR), needing consent or soft opt-in and an opt-out in every text, and the emails too.
3b. **Baxi's postcard reminders** (Phil, 7 December 2026): Baxi posts its own service
   reminders on the old schedule, so a customer who moved would get one in the autumn.
   Phil wants Baxi to change their dates, and will give Baxi a list (a CSV, or whatever
   Baxi needs) of the customers who moved. Baxi's area rep suggested an email making the
   case; Phil's email (7 December 2026) asks Baxi which details it needs to find each
   boiler and whether it can update in bulk, offering one list at the end of the winter.
   The email's final text is `~/Desktop/prompts-2026-12-07/baxi-email.txt` (Phil
   deletes those folders once used). Waiting on Baxi's answer;
   the list is built only from what Baxi says it needs.
3c. **GES's text is checked before it reaches a customer** (the console's request,
   agreed by Phil 16 December 2026; draft console standard 21,
   `~/Projects/AHS/console/GES-DATA-SAFETY.md`). **Built 17 December 2026.** A break-in at
   GES could plant words in a record, and Job Address goes word for word into each email
   (and respond.py's answers). prepare.py's `ges_text_fails`, on every row before anything
   else: Job Address, Customer and Email Address fail if they hold a web address (not
   Email Address), seven or more digits in a row, spaces ignored (not Email Address), a
   line break or < > `, start with = + - @ or a tab, or are longer than 80 / 60 / 80
   characters (the 11 December export's longest: 51 / 34 / 40). A row that fails is held
   back, with every property under its email address; check.csv and the summary name the
   field and the test, never the text, and say to look at the record in GES. texts.py
   runs the same check on the fresh export's row. Contact Number keeps texts.py's own
   rule (07 and nine more digits). The summary's greeting list shows each address too:
   planted words with no number pass every test, so Phil's scan is the last check. On the
   11 December export no row fails. The console also asked: the replies log stays as it
   is, nothing about spreadsheet-safe writing.
3d. **A reminder email to customers who missed their service: to be built** (Phil,
   21 December 2026, the console's brief by message, replacing the morning's "build
   nothing"; Phil chose to go ahead, told that it probably counts as marketing with no
   soft opt-in, low but not nil risk). Each run: every property whose two-year
   anniversary (due date plus a year) is 8 weeks away or past, not yet reminded for this
   missed service; left out as now (do-not-contact list, a later record, GES's bug,
   field checks); about 30 a run, upcoming first, then past, most recent first; a
   never-twice log and a runs record (counts, read by the console); wording about their
   record, no offer, no STOP line, Phil to approve; bookings counted as services done
   since. Estimate sent (about a session, runs by hand), with five points: 944 past and
   about 4 a week, so 30 a week clears it in about 8 months; "last service" is the due
   date less a year and wrong for a boiler fitted and never serviced; a booking does not
   move the due date; the runs record is a run-time file; the timed Tuesday job adds
   little while exports are by hand. Waiting on the console or Phil to say build.
   **Phil's answers** (the console's message, 21 December 2026): **no backlog**: only
   customers whose two-year anniversary falls from the scheme's start date to 8 weeks
   ahead (none already past two years before the start, so the 159 due during 2025 and
   all earlier are never picked); a missed week leaves no gap; about 30 a run, upcoming
   first. Wording "our last visit"; a booked customer is emailed until serviced;
   success is services done since; the runs record is a run-time file on both sides.
   By hand on Tuesdays after Phil's export; the preparing step must run start to finish
   with nothing asked (console standard 17), so it can be automated later. Phil approves
   the wording before the first send. Replied the same day: the first run is about 33,
   not 40 to 50; the start date must be a stated date (suggested: the first run's date;
   Phil to confirm).
   **Start date 1 December 2026, fixed** (Phil, 21 December 2026, by the console): due 1
   December 2025 or later is in; earlier is left out for good. Build now; first run
   aimed at Tuesday 5 January 2027 (a slip loses nobody). Counts sent (21 December
   export): 6 due in December 2025; 5 January 49 qualify (6 past, 43 upcoming), 30 go;
   12 January 22; 19 January 7; then about 4 a week. **Past first** (Phil, 21 December
   2026): those already past two years go before those coming up, so the 6 due in
   December 2025 are in the first run. Confirmed to the console by message.
   Superseded the same morning:
   **not by email or text** (Phil, 21 December
   2026, by the console's message): no opt-out is offered when AHS takes a customer's
   details, so the soft opt-in does not apply. Build nothing for it here. A letter
   (post needs no consent, with a line that they can ask not to be written to) is open
   for Phil; the console will say if he wants it. The summer-move emails stay service
   messages (Phil: a fix AHS offers existing customers for the problem the gas leak
   rule change caused), with no stop line. The history:
   (the console's message of 20 December 2026,
   asked by Phil; linked to the console's task 14, service visits planned by area). Not
   started. Counts in the 19 December export: 828 rows due before 2025 (last service
   before 2024); 785 addresses with no later record, after GES's bug, of which 774 have an
   email and 640 a UK mobile. Two years or more since a service (due before 20 December
   2025): 944 addresses. **First** the ICO's PECR guidance is read: asking lapsed
   customers to book probably counts as marketing, needing consent or soft opt-in and an
   opt-out in every message, which Phil ruled out for the current emails. Phil decides.
   Then about a session: a new template, a batch chooser (the one-week limit and the
   six-month move do not fit), and figures that count bookings. Reply sent to the console
   by message, 20 December 2026.
   **The console's answer** (by message, 20 December 2026, as Phil's; to be confirmed by
   Phil here): it is marketing on the ICO's guidance, sent under the soft opt-in. To build:
   an opt-out line in every email and text ("Reply STOP and we won't send you messages
   like this again"); a do-not-contact list (who, when, how: email, text or phone),
   out of git, checked before every send of this kind; replies.py picks up STOP by email.
   Jade also notes an opt-out on the customer's GES record (console standard 19). The
   summer-move emails stay without a stop line. Corrected by message the same day: a STOP
   by text reaches the office mobile (the sender), not the tool, so Jade adds it by hand.
   **Blocks sending:** whether customers were offered a way to opt out when AHS first took
   their details (a soft opt-in condition). Open too: whether STOP also stops GES's
   yearly reminders (the console recommends not).
   **On hold** (Phil, 24 December 2026): "dont send the lapsed service jobs yet". None is
   sent until he says; 5 January 2027 was the aim, not a commitment. Not built yet.
3e. **Answers parked until after Christmas** (Phil, 24 December 2026): seven customers who
   replied, their due dates not yet changed in GES, and two whose date in GES (May) is not
   the month their answer gave (April), to check with Jade. The list is
   `out/parked-answers-2026-12-24.txt` (names, so out of git).
3f. **An out-of-office counts as a reply** (seen 24 December 2026): replies.py takes an
   automatic answer for the customer's own, so texts.py never texts them. One customer so
   far, in the parked list. Leaving automatic answers out is not decided.
3g. **Python 3.14** (24 December 2026): 3.14.11 is installed beside Apple's 3.9.6, which
   `python3` still runs. This project uses no add-on packages and its 96 tests pass on
   3.14, but 3.14 had no security certificates, so it could not reach Zoho or The SMS
   Works until Phil runs `Install Certificates.command`. The sandbox and ask rules name
   plain `python3`, so they change first, in a `~/.claude` session. The order of moving
   projects is Phil's, an open line in `~/.claude/PLAN.md`; suggested for this one: after
   the 29 December texts. Told to and answered by the console by message, 24 December.
4. **The financial impact** (Phil, 28 November 2026): once the trial has run, use its
   take-up and the workload analysis below to forecast what moving winter services to
   summer would be worth. How it is measured is agreed with Phil then.

## Conversion (Phil, 6 December 2026)

`conversion.py` charts how many of the properties emailed have been rescheduled, by the
date each service was **originally** due, not the day the customer said yes. So every
run starts from nothing and reads it all again (sent-log.csv and the newest Gas Service
Due export); a late yes raises its original day. Its opening notes give the rules: a
property counts once its due date in GES is in the new month (or a year on, once
serviced there); one a day from its original date said no (Jade's mark for a no by
phone, under What comes next); one still in its old month is kept; any other date, or no row in the
export, is not counted and is listed in `out/conversion/summary.txt` for Phil. A yes
counts only once Jade has changed the due date in GES.

**The figures, by week** (Phil, 15 December 2026: keep a record of the numbers sent,
replied, moved). Each run's summary has a table: for each week sent (dates-log.csv), the
date emailed, emailed, replied by email (replies-log.csv, as of the last replies.py run),
texted (texts-log.csv), moved, said no, kept, other or not found, and the share moved;
then any other emails, then all. Written to `out/conversion/by-week.csv`, and kept over
time in `figures-log.csv` (out of git, counts only; never delete it): one set per day and
export, the day's latest run replacing an earlier one. A yes by text or phone shows only
as moved. Run replies.py first, then conversion.py, for the day's figures.

What it shows (Phil's choice): the daily rate, the rolling week's rate (the 7 days ending
that day) and the running total rescheduled, each line turned on and off by a button.
The rate and the total are on two panels sharing the date axis, not one chart with two
scales: a percentage and a count on two scales on one plot invite reading the crossing
points as meaning something. The page is `~/Projects/AHS/console/artefacts/customer-emails/conversion.html`
(open it in a browser), with `conversion-daily.csv`, the same figures for the console:
counts only, no names, kept out of the console's git. Run `python3 conversion.py` after
each fresh export. Nothing has been sent yet (6 December 2026), so the page says so.

The sent log keeps each property's original due date (`due_dates`, from 6 December
2026), which `prepare.py` puts in `messages.json`; `send.py` refuses a folder without them.

## Replies (Phil, 7 December 2026)

`replies.py` reads the office mailbox and lists every reply to the emails with the
customer's name, job address, service date and due date, and the due date in the newest
export, so Jade can find the record in GES (which cannot be searched by email address).
It opens every folder read-only and never marks, moves or deletes anything; Sent, Drafts
and Templates are skipped. It matches a reply by sender, treating gmail.com and
googlemail.com as one (the test's second yes came from the other), and lists a reply to
the same subject from an address not emailed for matching by hand. Its summary
(`out/replies/summary.txt`) has four parts: replied with the due date not changed (a yes
to enter, a no or question to answer, or a yes missed), replied and changed, replies from
addresses not emailed, and no reply yet. "Changed" is only as fresh as the export. Its
opening notes give the rules.

The test (6 December 2026): 2 of the 4 replied yes the same day. By 8 December 2026:
8 of the 21 emailed had replied, all yes, all asking for the reminder; 5 of the 12 sent
that morning replied within two hours.

**Answering a yes** (Phil, 7 December 2026): `respond.py`, wording in
`templates/responses/`. A yes either asks to book a date or asks for a reminder:
- `--booked 2027-05-12 [--time "in the morning"]`: booked for the date asked for.
- `--not-available "Wednesday 12 May"`: that date is taken; they are asked to ring the
  office to choose another (Phil, 7 December 2026: no dates offered by email).
- `--reminder`: the due date has been moved; GES's automated reminder comes a set number
  of days before the due date, set in GES's reminder parameters: 50 days now, needed in
  winter, and Phil changes it to 40 in March 2027 (Phil, 7 December 2026). GES uses the
  number in force on the day, so a reminder 50 days before falling before 1 March goes
  then, and any later one goes 40 days before. Said as early, mid or late in a month
  ("late March 2027" for a due date of 2 May 2027). The first email says the same
  (`{{reminder_when}}`). Both read `GES_REMINDER_DAYS` in prepare.py: when Phil changes
  the number in GES, or the day he changes it, change it there. The new due date is the old one six months
  earlier unless `--new-due` gives the date Jade set. **How Phil sets the new due date**
  (Phil, 8 December 2026): the same day six months earlier (20 November 2027 becomes
  20 May 2027), which is what the tool assumes. He may later bring some forward further to
  keep August light, around the summer holidays; he will say so, and then each such
  answer needs `--new-due`, and the first email's "about six months" may need a look.
- `--email-changed NEW`: the customer asked for their email address to be changed and
  Jade has changed it in GES; they are told so, with NEW copied in (Phil, 8 December
  2026). The tool still knows them by the address emailed (sent-log.csv), so a later
  reply from NEW shows under "replies from an address not emailed", matched by hand.
It answers the customer's latest email reply, in the same thread and to the address they
replied from, or emails the address emailed if they rang. GES's automated reminder goes by
email (Phil, 17 December 2026), so a customer who asks to be reminded by email needs
nothing more than the usual answer. The surgery greeted by hand is answered at the
address emailed, though its practice manager replied from her own address (Phil,
17 December 2026: until the surgery says otherwise). Without `--send` it only shows
the email. **Sent only once Phil says the diary or the due date has been changed in GES.**
Each answer is recorded in `responses-log.csv` (out of git; never delete it), and the
same kind of answer is not sent twice for a property without `--again`.

## Texts (built 10 December 2026)

`texts.py prepare` reads the mailbox (as replies.py) and the newest export, and texts only
a property emailed at least 3 days before (Phil, 15 December 2026; 5 from 10 December) whose customer has not replied by email and
whose due date in GES is still in the old month (not moved, not the one-day mark of a no,
found in the export), with a UK mobile, not texted before; one text per mobile. It refuses
an export over 2 days old, since a yes Jade has entered shows only in a fresh one. Each
text is `templates/texts/service-to-summer.txt` with the greeting the email used; length
counted in the GSM alphabet (one credit up to 160 characters; a curly quote or emoji makes
it Unicode and stops the run). `texts.py send <folder>` then `--test` (to `test_mobile`)
and `--send --expect N`, through The SMS Works's web address with our own code; every text
in `texts-log.csv` (out of git; never delete it), so nobody is texted twice. Its opening
notes give the rules.

**Texts go on a weekday** (Phil, 19 December 2026): a text asks the customer to ring the
office, and Jade does not usually answer the phone at weekends. A text due at a weekend
waits for Monday, prepared afresh that day from a fresh export (so weekend replies are
left out). 27 texts prepared on Saturday 19 December 2026 were not sent
(`out/superseded-2026-12-19_texts-2026-12-19`; the test text reached the test mobile);
they went on Monday 21 December 2026 with the late-April week's: **34 texts sent**
(`out/texts-2026-12-21`), all accepted; about 5 credits left. Not texted: 6 with no
mobile in GES and the one with no email of their own. The 26 October to 1 November
week's texts (due Christmas Eve) wait for Tuesday 29 December, when the credit is
expected to run out and the real refusal is seen.

**Who was texted and who replied** (Phil, 10 December 2026: keep a record of both).
Texted: `texts-log.csv`, one row per text (when, mobile, email, address, The SMS Works's
message id). Replied by email: `replies-log.csv`, added to by every run of replies.py (and
texts.py prepare): each reply once, with when, from, the words and the property, kept
even if the email is later deleted from the mailbox; started 10 December 2026 with the
10 replies then in the mailbox. replies.py's summary shows each property's text date, so
a reply after a text shows as such. Replied by phone: the due date in GES, as before.

**A dry run on 10 December 2026** (the 4 December export allowed, no 14-day wait, nothing
sent): 10 texts, all one credit (149 to 154 characters); held back: 2 with no mobile in
GES, and the duplicate record (What comes next, item 3). It found a fault, fixed the same
day: the greeting was read from the first prepared folder alphabetically, superseded ones
included, so the surgery would have been "Hi Manor"; superseded and test folders are now
skipped (respond.py's answers used the same lookup).

**Decided 11 December 2026** (Phil): the reply number on The SMS Works's 7-day free trial,
replies forwarded to the office mailbox (replies.py to read them, once a forwarded one is
seen); the draft wording for the first round; the first text to the first customer on
the list only (`--send --first`), reviewed before the rest; texts-log.csv keeps each
text's words. Keychain names in settings.local.json: ahs-smsworks-token, ahs-office.
Setup steps for Phil: `~/Desktop/prompts-2026-12-11/sms-works-setup.txt`.
The token is in the Keychain (11 December 2026, made from a new API key: the first key
was replaced after its token was pasted into a chat). Store a token with
`security add-generic-password -U -s ahs-smsworks-token -a ahs-office -w "$(pbpaste)"`:
the hidden "password data" prompt keeps only 128 characters and cut the first one short.
Check it with part lengths only, never by showing it. test_mobile is set (a mobile of
Phil's choosing, 11 December 2026). **First practice text sent 11 December 2026** to
the test mobile, from the name AHSHeating (sms_sender until the reply number comes), the
text for the top customer, from `out/test-texts-2026-12-11` (a test folder: not sent to
customers). The first try was refused (HTTP 401): the header needs "JWT " before the
token. A second, with Phil's wording, from `out/test-texts-2026-12-11-b`: The SMS Works
answered HTTP 201 with messageid, status (SENT), credits (left: 48), creditsUsed and
messageparts, so the log's message_id is read right.
**Sender: the office mobile** (Phil, 11 December 2026): a practice text with
`--sender 447985419101` arrived showing 07985419101, could be replied to, and the reply
reached the office mobile. So sms_sender is 447985419101, no reply number is needed (Phil
cancels the request), and replies to texts reach Jade on the office mobile: she enters a
yes (the due date) or a no (the one-day mark) in GES as for a call, and the tool reads it
from the next export; it does not see the words. Shorter wording (Phil): "Hi {{first_name}},
Jade at Attenborough Heating. Did you see our email about moving your service to
{{new_month_name}}? Please reply to the email or ring {{office_phone}}." (25 characters
left for name and month, so a long name with September fits one text.)
**First texts sent 11 December 2026**: 9, `out/texts-2026-12-11`, prepared with `--days 3`
on Phil's word (all 11 not replied, today; 2 had no mobile), the trial's services Monday
2 to Sunday 8 November 2026; all accepted, in texts-log.csv. Not texted: 2 with no
mobile, the one with no email of their own, and the duplicate record.
**Waiting on Phil** before the first send (was January 2027): the wording (the template, a
draft); the sender name (4 to 11 letters or digits, no spaces; "AHS" is too short; generic
words such as Reminder, Reply, Info are blocked by the networks), or a reply number
(Replies to a text, under What comes next, 3a); the account at The SMS Works (opened by
Phil on 11 December 2026, in the name Attenborough Heating Services Ltd with the office
email address; 50 free texts for testing; no practice mode that sends nothing), its JSON Web Token
generated once in the account's API Key page and stored in the Keychain; and in
`settings.local.json`: `sms_sender`, `sms_keychain_service`, `sms_account`, `test_mobile`.
The service's instructions were read 10 December 2026; the shape of its answer to a send
was not shown there, so the first `--test` checks it.

## The workload analysis (28 November 2026)

`service_workload.py` matches each property with a gas record in the last 12 months to the
invoice at its job address near the anniversary (part A), and counts service visits and the
appliances on them, month by month, from the custom export's line descriptions (part B).
Its opening notes give the rules. Its first run, kept for the forecast (never delete it):
`out/workload-2026-11-28/` (summary.txt, and part A and B CSVs with invoice numbers), from
the exports in `~/Projects/AHS/data/ges-exports/` dated 2026-11-28 (the full Gas Service
Due report), 2026-11-22 (Invoices) and 2026-11-06 (the custom export to October 2026).
The exports are never changed, so the same run gives the same figures. The figures stay
out of git (console standard 12).

What it found that changes a count: the Gas Service Due report also lists boilers AHS
fitted, whose first service GES sets 12 months after fitting (Phil, 28 November 2026,
confirmed it), so it overstates the services done; and 45 of the 662 records had no
invoice at their address in the Invoices export of 22 November. Run again on 28 November
with that day's export (`out/workload-2026-11-28-invoices-28nov/`), 24 had none: 2 from
November 2026 and 22 from December 2025 to October 2026, listed in its
`no-invoice-found.txt` for Phil or Jade to look up in GES.

## The sandbox (18 and 19 December 2026)

Claude Code's sandbox holds every command here (`~/.claude/CLAUDE.md`, "Walls that run by
themselves"). This project's `.claude/settings.local.json` (Phil's, made in `~/.claude`;
never edited from here) lets out of it the commands that reach the mailbox: `send.py`,
`respond.py`, `replies.py` and `texts.py prepare`. A let-out works only for the command
on its own: no `cd`, `&&` or pipe, or it stays in the sandbox and fails with "nodename
nor servname provided". A box comes up before every run of `send.py`, `respond.py` and
`texts.py send`, and before every message to another session; tested 19 December 2026,
after a restart, with Phil watching for which box came up (an approved box is easy to
take for no box). Commands may write into `~/Projects/AHS/data/ges-exports`, so a fresh
export is moved there from Downloads as before. They can read the last backup's
date only with `tmutil latestbackup` on its own (24 December 2026), and cannot write the console's chart folder (`conversion.py`'s chart: not yet tried
since). Results sent to the `~/.claude` session ("eco") by message, 19 December 2026.

## How a session starts and ends

**At the start of every session here:** read `handovers/next-session-prompt.md` (the last
close wrote it), check its figures, folders and log row counts against disk before acting
(invariant 8), and tell Phil anything that does not match.

**When Phil says "close"** (or "end the session", "wrap up"): `CLOSE.md`, six steps. It
puts everything of value from the session where the next one will find it (Phil,
8 December 2026: no loss of data, context or process between sessions).

## Run-time files

None of this folder's files is read by another project or tool. `conversion.py` writes
into `~/Projects/AHS/console/artefacts/customer-emails/` (the console's README there
names it); if the console moves that folder, `CONSOLE_DIR` in conversion.py moves with it.
