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
  replies yes and Jade changes their service due date in GES to the new month. GES then
  sends its usual reminder before it, and its 60-day rule keeps them on that month every
  year after.

## Data, and what never goes into git

- The input is GES's **Gas Service Due** report (GES web portal, Reports, Gas Service Due,
  Export Report). Its columns: Gas Service Due Date, Job Address, Customer, Contact Number,
  Email Address. Exports are kept in `~/Projects/AHS/data/ges-exports/`, dated, and never
  changed (console standard 12). The 28 November 2026 export holds every property GES has,
  due dates from 2018 to 2028; the tool picks the date range itself.
- Customers' names, emails, phone numbers and addresses never go into git (invariant 4):
  `out/`, any CSV outside `tests/`, `settings.local.json` and any send log are ignored.
  The tests use made-up customers only.
- `settings.local.json` holds the office phone number for the template's `{{office_phone}}`.

## How to run

```
python3 prepare.py --export ../data/ges-exports/<export>.csv --due-from 2027-11-01 \
    --due-to 2027-11-14 --template templates/service-to-summer.txt --out out/<new folder>
python3 -m unittest discover -s tests
```

`prepare.py` sends nothing. It writes `send-list.csv`, `check.csv` (each row it could not
prepare and why), `previews.txt` (every email in full) and `summary.txt` into a new folder.
Its opening notes say what it does in order.

## What comes next

1. Phil approves the email's wording (`templates/service-to-summer.txt`) and reads the
   trial's previews and its one row to check.
2. The send step: from AHS's Zoho Mail mailbox, one email at a time, a test to Phil first,
   a log so nobody is sent the same email twice. Its password lives in the Keychain only.
3. The count: after the reply period, a fresh export shows how many of those emailed now
   have a May due date.

## Run-time files

None of this folder's files is read by another project or tool.
