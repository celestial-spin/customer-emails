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
- **A customer who says yes** either books a date now, if they have next year's diary, or
  replies yes and Jade changes their service due date in GES to the new month (on the GES
  website: Job Addresses, the property, the service due date box, Save; the Gas Service Due
  report's screen does not allow it; Phil, 28 November 2026). GES then
  sends its usual reminder before it, and its 60-day rule keeps them on that month every
  year after.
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

## How to run

```
python3 prepare.py --export ../data/ges-exports/<export>.csv --due-from 2027-11-01 \
    --due-to 2027-11-14 --template templates/service-to-summer.txt --out out/<new folder>
python3 -m unittest discover -s tests
```

`prepare.py` sends nothing. It writes `send-list.csv`, `check.csv` (each row it could not
prepare and why), `previews.txt` (every email in full), `messages.json` (the same emails,
for sending) and `summary.txt` into a new folder. Its opening notes say what it does in order.

```
python3 send.py out/<folder>                         # sends nothing; counts what is waiting
python3 send.py out/<folder> --test                  # the first email, to the office mailbox only
python3 send.py out/<folder> --send --expect <N>     # to the customers, 75 seconds apart
```

`send.py` sends exactly what `previews.txt` shows. Its opening notes say what it does when
Zoho refuses an address, hits its hourly limit, or refuses the login. Sending to customers
is done only on Phil's word for that folder.

## What comes next

1. The trial: Phil stores the Zoho password in the Keychain; a test to the office mailbox;
   Phil reads it there (and whether a copy shows in Sent); then the send, on his word.
2. The count: after the reply period, a fresh export shows how many of those emailed now
   have a May due date.
3. **The financial impact** (Phil, 28 November 2026): once the trial has run, use its
   take-up and the workload analysis below to forecast what moving winter services to
   summer would be worth. How it is measured is agreed with Phil then.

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

## How a session ends

`CLOSE.md`, five steps. A session starts from `handovers/next-session-prompt.md`, which
the last close wrote.

## Run-time files

None of this folder's files is read by another project or tool.
