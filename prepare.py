#!/usr/bin/env python3
"""Prepare one email to a group of customers, from GES's Gas Service Due export.

What it does, in order:
  1. Reads the export by column name (console standard 6). A missing column
     stops the run with exit code 1.
  2. Keeps the properties whose gas service is due between two dates, both
     included. Before anything else, GES's text is checked (the console's
     request, Phil agreed 16 December 2026): Job Address, Customer and Email
     Address fail if they hold a web address (not Email Address), seven or more
     digits in a row, spaces ignored (not Email Address), a line break, < > or `,
     start with = + - @ or a tab, or are longer than 80, 60 and 80 characters. A
     row that fails is held back, and so is every property under its email
     address; check.csv and the summary name the field and the test, never the
     text. Planted words with no number pass every test: Phil's scan of the
     summary's greetings and addresses is the last check.
  3. Works out each customer's first name for the greeting, and the month the
     service would move to: six months before the month it is due.
  4. Writes, into a new folder:
       send-list.csv  one line per email that is ready
       check.csv      every row it could not prepare, with the reason
                      (console standard 8: nothing dropped silently or guessed)
       previews.txt   every ready email in full, to read before anything is sent
       messages.json  the same emails, which send.py sends exactly as previewed
       summary.txt    the counts

One week at most (Phil, 2 December 2026, so Jade is not swamped with calls):
the due dates may span at most 7 days, both ends included, such as 1 to 7
November. A run limited to one customer with --only-email is exempt.

Dates already done: send.py writes each range it sends to dates-log.csv (kept
out of git; never delete it). A range that overlaps one in that log, for the
same template, stops the run, so no due date is asked twice. The summary lists
the ranges already sent. --allow-overlap prepares them anyway (the override,
for the rare case, such as a customer's email address corrected in GES); the
sent log still skips everyone already sent this template, and the folder
records the override so send.py allows it too.

Service dates (Phil, 6 December 2026): GES sets a property's next due date
on the same date a year after its service (in 638 services matched to their
invoices on 28 November 2026, 417 invoices fell exactly a year before the due
date; most of the rest a few days off), so the weekday moves on by one: a
Monday service is due on a Tuesday. Talk is in service dates, so the summary
gives each row's service date (the due date a year earlier), and
--serviced-from and --serviced-to may be given in place of --due-from and
--due-to: --serviced-from 2026-11-02 is --due-from 2027-11-02.

The next week: --next-week, in place of --due-from and --due-to, takes the 7
days after the last due date sent with this template. With nothing sent yet it
stops and asks for the first week's dates. Without --out, the folder is
out/<template>_<from>_to_<to>.

Held back: every row it cannot prepare goes in check.csv with the reason and
what to do, and the summary opens with that table (Phil, 2 December 2026: the
first item for each week). A fix is either made in GES, then a fresh export,
or decided by Phil; a greeting Phil gives is kept in greetings-by-hand.csv
(kept out of git; columns email, first_name, decided, note) and used whenever
that email address comes up. A row whose email is the office's own address
(settings from_address) is held back: it is what GES holds for a customer
with no email of their own (Phil, 11 December 2026); one such customer's email
went to the office itself on 8 December 2026.

Several properties, one email address (a landlord, say): when they are due in
the same run, under the same customer name and in the same month, they go in
one email that names them, through {{about_properties}}. One property is
named too ("This email is about the boiler at 17 A Road NG1 1AA.", Phil,
7 December 2026), so a reply that quotes the email shows Jade which record it
is: GES cannot be searched by email address, and a name alone can be ambiguous. The sent log records each property, so a property due in a later
week still gets its own email then.

GES's due-date bug (2 December 2026): a code change GES released too early
moved some properties' due dates into the past (a surgery: 3 November 2027
became 7 October 2023). GES says it is a bug and will tell Phil when it is
fixed (Phil, 6 December 2026). Until then, the stop-gap: where a property's
date is in the past and an earlier export (--earlier-export, by default the 28
November 2026 export, from before the bug) gave it a later date, the later
date is used, and the summary lists every one. Dates in the future are never
changed, so a due date Jade moves after a customer's yes is left alone. Give
--earlier-export none once GES has fixed it.

Columns: an export with a column this tool has not seen stops the run. GES may
change this report when it fixes the bug (it may show both of a property's
dates), so a new column must be understood before the tool is changed for it.

Nothing is sent and the export is not changed. It runs start to finish without
asking anything (console standard 17). The output folder must not exist yet,
so a set of previews someone has read is never overwritten.

Usage (from this folder):
  python3 prepare.py --export PATH --due-from 2027-11-01 --due-to 2027-11-07 \\
      --template templates/service-to-summer.txt --out out/2027-11-01_to_2027-11-07
  python3 prepare.py --export PATH --next-week --template templates/service-to-summer.txt

A test for one customer: add --only-email ADDRESS, which ignores every row with
another email address, and if their GES name gives no first name (a firm's name,
say), --first-name NAME for the greeting.

Slots the template may use: {{about_properties}} (above), {{first_name}}, {{due_month}} ("November 2027"),
{{new_month}} ("May 2027"; with --days-later, the part of the month, "late April 2027"),
{{new_month_name}} ("May"), {{reminder_when}}
("late March 2027": when GES's reminder comes for the new due date, below),
{{reminder_month_name}} (the month before the new month; no longer used), and any
key in the settings file (settings.local.json, kept out of git), such as {{office_phone}}.
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPORTS = HERE.parent / 'data' / 'ges-exports'
STOPGAP_EXPORT = EXPORTS / '2026-11-28_gas-service-reports.csv'  # before GES's bug of 2 December 2026
MAX_DAYS = 7

COL_DUE = 'Gas Service Due Date'
COL_ADDRESS = 'Job Address'
COL_CUSTOMER = 'Customer'
COL_EMAIL = 'Email Address'
REQUIRED = [COL_DUE, COL_ADDRESS, COL_CUSTOMER, COL_EMAIL]
KNOWN = REQUIRED + ['Contact Number']

MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
          'August', 'September', 'October', 'November', 'December']

TITLES = {'mr', 'mrs', 'ms', 'miss', 'mx', 'dr', 'rev', 'revd', 'sir', 'lady',
          'lord', 'prof', 'master'}
FIRM_WORDS = re.compile(
    r'\b(ltd|limited|plc|llp|lettings?|estates?|properties|property|housing|homes|'
    r'council|management|services|trust|church|school|association|group|company|'
    r'partners|agency|agents|investments|developments|landlord|tenant|occupier|'
    r'surgery|practice|clinic|pharmacy|chemist|dental|dentist|medical|health|nursery|'
    r'academy|college|hotel|restaurant|cafe|salon|studio|garage|centre|center|'
    r'office|offices|club|society|charity|foundation|ministries|chapel|surveyors|'
    r'solicitors|accountants|motors|enterprises|holdings|ventures|solutions|inc)\b'
    r'|c/o', re.I)
MORE_THAN_ONE = re.compile(r'&|\+|/|\band\b', re.I)
NAME_WORD = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*")
EMAIL = re.compile(r'[^@\s;,]+@[^@\s;,]+\.[^@\s;,]+')
SLOT = re.compile(r'{{\s*([a-z_]+)\s*}}')

# GES's text, checked before it goes into anything a customer gets (the console's request,
# Phil agreed 16 December 2026; draft console standard 21). Someone who broke into GES
# could plant words in a record, and Job Address goes word for word into the email.
# Lengths: the longest in the 11 December 2026 export were 51, 34 and 40.
TEXT_LIMITS = {COL_ADDRESS: 80, COL_CUSTOMER: 60, COL_EMAIL: 80}
WEB_ADDRESS = re.compile(
    r'https?:|www\.|\b[a-z0-9-]+\.(?:co\.uk|org\.uk|com|uk|net|org|eu|io|info|biz|me|app|online|site|'
    r'xyz|ru|cn|top|link|click|ly|gl)\b', re.I)
SEVEN_DIGITS = re.compile(r'\d(?:\s*\d){6,}')   # longest run in the 11 December export: 4
FORMULA_START = ('=', '+', '-', '@', '\t')


class Stop(Exception):
    """A failed precondition: the run stops with exit code 1."""


def first_name(customer):
    """Return (first name, None), or (None, the reason it cannot be worked out)."""
    name = ' '.join(customer.split())
    if not name:
        return None, 'no customer name'
    if FIRM_WORDS.search(name):
        return None, 'looks like a firm or agent, not a person'
    if MORE_THAN_ONE.search(name):
        return None, 'more than one person named'
    words = name.split(' ')
    if words[0].lower().rstrip('.') in TITLES:
        return None, 'starts with a title, so no first name'
    if len(words) != 2:
        return None, f'{len(words)} words in the name, not a first name and a surname'
    if not all(NAME_WORD.fullmatch(w) for w in words):
        return None, 'name has characters other than letters, hyphens or apostrophes'
    first = words[0]
    if len(re.sub(r"['-]", '', first)) < 2:
        return None, 'first name is an initial'
    if first.islower() or first.isupper():
        first = '-'.join(p[:1].upper() + p[1:].lower() for p in first.split('-'))
    return first, None


FIXES = [
    ("GES's text fails", "Look at this customer's record in GES: text that fails may have been "
                         "planted there; nothing is sent until it is put right and a fresh export taken"),
    ('another record with this email', "Look at that record in GES (it fails a check of GES's text)"),
    ('no customer name', 'Jade adds the name in GES, or Phil gives the greeting'),
    ('firm or agent', 'Phil gives a contact\'s first name (the export has no contact name)'),
    ('more than one person', 'Phil gives the greeting, such as both first names'),
    ('title', 'Jade adds the first name in GES if known, or Phil gives the greeting'),
    ('words in the name', 'Phil gives the first name, or Jade corrects the name in GES'),
    ('characters other than', 'Jade corrects the name in GES (a stray full stop, say)'),
    ('initial', 'Jade adds the full first name in GES if known, or Phil gives the greeting'),
    ('no email address', 'Nothing to send unless Jade adds an email address in GES'),
    ("office's own email", 'Nothing to send: no email of their own (Phil, 11 December 2026: GES has the office address in its place)'),
    ('email address unreadable', 'Jade corrects the email address in GES'),
    ('same email on', 'Phil decides: the names or months differ, so one email cannot cover them'),
    ('due date unreadable', 'Jade corrects the due date in GES'),
    ('wrong number of fields', 'Look at the row in the export; Jade corrects it in GES'),
    ('several records', 'Phil or Jade looks in GES for the right due date (GES\'s due-date bug)'),
]


def ges_text_fails(row):
    """[(column, test failed)] for a GES export row; empty if its text passes. Contact Number
    is not checked here: texts.py keeps only 07 and nine more digits."""
    fails = []
    for col, limit in TEXT_LIMITS.items():
        value = row.get(col) or ''
        if col != COL_EMAIL and WEB_ADDRESS.search(value):
            fails.append((col, 'a web address'))
        if col != COL_EMAIL and SEVEN_DIGITS.search(value):
            fails.append((col, 'seven or more digits in a row'))
        if '\n' in value or '\r' in value:
            fails.append((col, 'a line break'))
        if re.search(r'[<>`]', value):
            fails.append((col, 'one of < > `'))
        if value.lstrip(' ').startswith(FORMULA_START):
            fails.append((col, 'starts with = + - @ or a tab'))
        if len(value.strip()) > limit:
            fails.append((col, f'longer than {limit} characters'))
    return fails


NOT_SHOWN = '(not shown: fails a check)'
FIELD_KEYS = {COL_ADDRESS: 'job_address', COL_CUSTOMER: 'customer', COL_EMAIL: 'email'}


def text_check_reason(fails):
    return ("GES's text fails a check: " + '; '.join(f'{col}: {test}' for col, test in fails)
            + ' (the text is not shown)')


def fix_for(reason):
    return next((fix for part, fix in FIXES if part in reason), 'Phil decides')


def read_greetings(path):
    """Phil's greetings by hand: {email (lower case): first name}."""
    path = Path(path)
    if not path.exists():
        return {}
    with open(path, newline='', encoding='utf-8') as f:
        return {r['email'].strip().lower(): r['first_name'].strip()
                for r in csv.DictReader(f) if r.get('email') and r.get('first_name')}


def about_properties(addresses):
    addresses = [' '.join(a.split()) for a in addresses]  # 33 in the export have double spaces
    if len(addresses) == 1:
        return f'This email is about the boiler at {addresses[0]}.'
    listed = ', '.join(addresses[:-1]) + ' and ' + addresses[-1]
    return f'This email is about your properties at {listed}, whose services are due in the same month.'


def months_earlier(year, month, n=6):
    """The (year, month) n months before the given one."""
    total = year * 12 + (month - 1) - n
    return total // 12, total % 12 + 1


# GES sends its service reminder a set number of days before the due date, set in its
# reminder parameters (Phil, 7 December 2026): 50 days now, needed in winter; Phil
# changes it to 40 in March 2027. Each entry: (from this date, days), in date order.
# When Phil changes it in GES, change it here.
GES_REMINDER_DAYS = [(date(2000, 1, 1), 50), (date(2027, 3, 1), 40)]


def reminder_date(due):
    """The day GES sends the reminder for a due date, under the setting in force then."""
    for i, (start, days) in enumerate(GES_REMINDER_DAYS):
        end = GES_REMINDER_DAYS[i + 1][0] if i + 1 < len(GES_REMINDER_DAYS) else date.max
        sent = max(due - timedelta(days=days), start)
        if sent < end:
            return sent
    return due - timedelta(days=GES_REMINDER_DAYS[-1][1])


def part_of_month(d):
    return f"{'early' if d.day <= 10 else 'mid' if d.day <= 20 else 'late'} {MONTHS[d.month - 1]} {d.year}"


def reminder_when(new_due):
    return part_of_month(reminder_date(new_due))


def new_due_for(due, days_later=0):
    """The new due date: the same day six months earlier, plus days_later (Phil, 17 December
    2026: services 12 to 18 October 2026 go to late April, 22 to 28 April 2027). It must stay
    in the month six months earlier, or the email's month would be wrong."""
    six = six_months_earlier(due)
    new = six + timedelta(days=days_later)
    if (new.year, new.month) != (six.year, six.month):
        raise Stop(f'--days-later {days_later} takes {due:%d/%m/%Y} to {new:%d/%m/%Y}, out of '
                   f'{MONTHS[six.month - 1]}: choose fewer days')
    return new


def six_months_earlier(d):
    """The same day six months before (the 31st becomes the month's last day)."""
    y, m = months_earlier(d.year, d.month)
    for day in range(d.day, 0, -1):
        try:
            return date(y, m, day)
        except ValueError:
            continue


def month_label(year, month):
    return f'{MONTHS[month - 1]} {year}'


def render(template, values):
    """Fill every {{slot}}; a slot with no value stops the run."""
    missing = sorted({s for s in SLOT.findall(template) if s not in values})
    if missing:
        raise Stop('the template uses slots with no value: ' + ', '.join(missing))
    return SLOT.sub(lambda m: values[m.group(1)], template)


def split_template(text):
    first, _, body = text.partition('\n')
    if not first.startswith('Subject:'):
        raise Stop('the template\'s first line must start with "Subject:"')
    return first[len('Subject:'):].strip(), body.lstrip('\n')


def a_year(d, years):
    """The same date the given number of years on (29 February becomes 28 February)."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def serviced(due_text):
    """'02/11/2027' -> 'Mon 02/11/2026': the service the due date follows from."""
    try:
        return f'{a_year(datetime.strptime(due_text, "%d/%m/%Y").date(), -1):%a %d/%m/%Y}'
    except ValueError:
        return f'(due {due_text or "unreadable"})'


def parse_day(text):
    try:
        return datetime.strptime(text, '%Y-%m-%d').date()
    except ValueError:
        raise Stop(f'not a date in the form 2027-11-01: {text}')


def read_export(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise Stop(f'the export has no column named: {", ".join(missing)}')
        new = [c for c in reader.fieldnames if c not in KNOWN]
        if new:
            raise Stop(f'{Path(path).name} has columns this tool has not seen: {", ".join(new)}. GES may have '
                       'changed the report when fixing its due-date bug; find out what they hold before '
                       'the tool is changed to use or ignore them')
        return list(reader)


def address_key(address):
    return ' '.join((address or '').lower().split())


def read_earlier(path):
    if not Path(path).exists():
        raise Stop(f'no earlier export at {path} (the stop-gap for GES\'s due-date bug); '
                   'give --earlier-export none to go without it')
    return read_export(path)


def record_key(row):
    """A property's record: its address, email and customer name (capitals and spacing ignored)."""
    return (address_key(row.get(COL_ADDRESS)), (row.get(COL_EMAIL) or '').strip().lower(),
            ' '.join((row.get(COL_CUSTOMER) or '').lower().split()))


def row_day(row):
    try:
        return datetime.strptime((row.get(COL_DUE) or '').strip(), '%d/%m/%Y').date()
    except ValueError:
        return None


def stopgap_dates(rows, earlier_rows, today):
    """The stop-gap for GES's due-date bug: ({index in rows: the date to use}, {index: earlier dates, unsure}).

    Records are matched on address, email and name. Under one match, the dates
    the two exports share pair off first. If one date is left on each side, the
    record's date moved: when the date now is in the past and the earlier one is
    later, the earlier one is used. If more are left on a side, nothing is
    changed, and each date now in the past is returned as unsure, with the
    earlier dates left over, so none is dropped silently (console standard 8).
    """
    before = defaultdict(list)
    for r in earlier_rows:
        d = row_day(r)
        if d:
            before[record_key(r)].append(d)
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        d = row_day(r)
        if d:
            groups[record_key(r)].append((i, d))
    fixes, unsure = {}, {}
    for key, items in groups.items():
        old = list(before.get(key, []))
        left = []
        for i, d in items:
            if d in old:
                old.remove(d)
            else:
                left.append((i, d))
        if not old:
            continue
        if len(left) == 1 and len(old) == 1:
            i, d = left[0]
            if d < today and old[0] > d:
                fixes[i] = old[0]
        else:
            unsure.update({i: sorted(old) for i, d in left if d < today})
    return fixes, unsure


def dates_done(log_path, template):
    """The (due_from, due_to, sent on, folder) ranges dates-log.csv holds for this template."""
    log_path = Path(log_path)
    if not log_path.exists():
        return []
    with open(log_path, newline='', encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f) if r['template'] == template]
    seen, done = set(), []
    for r in rows:
        key = (r['due_from'], r['due_to'])
        if key not in seen:
            seen.add(key)
            done.append((parse_day(r['due_from']), parse_day(r['due_to']), r['time'][:10], r['folder']))
    return sorted(done)


def next_week(dates_log, template):
    """The 7 days after the last due date sent with this template."""
    done = dates_done(dates_log, template)
    if not done:
        raise Stop(f'no due dates have been sent with template {template} yet; '
                   'give --due-from and --due-to for the first week')
    start = max(d_to for _, d_to, _, _ in done) + timedelta(days=1)
    return start, start + timedelta(days=MAX_DAYS - 1)


def prepare(export, due_from, due_to, template_path, out_dir, settings_path,
            only_email=None, first_name_given=None, dates_log=None, allow_overlap=False,
            greetings_path=None, earlier_export=None, today=None, days_later=0):
    if due_to < due_from:
        raise Stop('--due-to is before --due-from')
    days = (due_to - due_from).days + 1
    if days > MAX_DAYS and not only_email:
        raise Stop(f'{due_from:%d %B} to {due_to:%d %B %Y} is {days} days; one run covers at most '
                   f'{MAX_DAYS} days of due dates, so Jade is not swamped with calls')
    template_name = Path(template_path).stem
    done = dates_done(dates_log or HERE / 'dates-log.csv', template_name)
    if not only_email and not allow_overlap:
        for d_from, d_to, sent_on, folder in done:
            if d_from <= due_to and due_from <= d_to:
                raise Stop(f'due dates {d_from:%d %B %Y} to {d_to:%d %B %Y} were already sent with '
                           f'this template on {sent_on} ({folder}); choose dates that do not overlap, '
                           'or add --allow-overlap to prepare them anyway')
    if first_name_given and not only_email:
        raise Stop('--first-name is only for a run limited to one customer with --only-email')
    out_dir = Path(out_dir)
    if out_dir.exists():
        raise Stop(f'{out_dir} already exists; choose a new folder so earlier previews are kept')
    settings = {}
    if Path(settings_path).exists():
        settings = json.loads(Path(settings_path).read_text(encoding='utf-8'))
    subject_t, body_t = split_template(Path(template_path).read_text(encoding='utf-8'))

    rows = read_export(export)
    today = today or date.today()
    fixes, unsure = stopgap_dates(rows, read_earlier(earlier_export), today) if earlier_export else ({}, {})
    in_range, check, restored, failed_emails = [], [], [], set()
    for n, row in enumerate(rows, start=2):  # line 1 is the header
        base = {'export_line': n,
                'customer': (row.get(COL_CUSTOMER) or '').strip(),
                'email': (row.get(COL_EMAIL) or '').strip(),
                'job_address': (row.get(COL_ADDRESS) or '').strip(),
                'due_date': (row.get(COL_DUE) or '').strip()}
        if only_email and base['email'].lower() != only_email.lower():
            continue
        fails = ges_text_fails(row) if None not in row else []
        if fails:
            failed_emails.add(base['email'].lower())
            base.update({FIELD_KEYS[col]: NOT_SHOWN for col, _ in fails})
        if None in row or any(v is None for v in row.values()):
            check.append({**base, 'reason': 'row has the wrong number of fields'})
            continue
        try:
            due = datetime.strptime(base['due_date'], '%d/%m/%Y').date()
        except ValueError:
            check.append({**base, 'reason': 'due date unreadable'})
            continue
        if n - 2 in unsure and any(due_from <= e <= due_to for e in unsure[n - 2]):
            check.append({**base, 'reason': 'several records at this address under this name and email; '
                                             'the 28 November export had one due in this range, and which '
                                             'is which cannot be told'})
            continue
        used = fixes.get(n - 2, due)
        if used != due:
            restored.append({**base, 'used': used})
            base['due_date'], due = used.strftime('%d/%m/%Y'), used
        if due_from <= due <= due_to:
            if fails:
                check.append({**base, 'reason': text_check_reason(fails)})
                continue
            in_range.append((base, due))

    greetings = read_greetings(greetings_path or HERE / 'greetings-by-hand.csv')
    groups = defaultdict(list)
    for base, due in in_range:
        groups[base['email'].lower()].append((base, due))
    ready, by_hand = [], []
    for base, due in in_range:
        email = base['email']
        if not email:
            check.append({**base, 'reason': 'no email address'})
            continue
        if email.lower() in failed_emails:
            check.append({**base, 'reason': "another record with this email address fails a check of "
                                             "GES's text, so none of its properties is sent"})
            continue
        if not EMAIL.fullmatch(email):
            check.append({**base, 'reason': 'email address unreadable, or more than one'})
            continue
        if email.lower() == (settings.get('from_address') or '').strip().lower():
            check.append({**base, 'reason': "the office's own email address"})
            continue
        group = groups[email.lower()]
        if len(group) > 1:
            if group[0][0] is not base:
                continue  # the group's first row stands for it
            names = {' '.join(b['customer'].lower().split()) for b, _ in group}
            months = {(d.year, d.month) for _, d in group}
            if len(names) > 1 or len(months) > 1:
                for b, _ in group:
                    check.append({**b, 'reason': f'same email on {len(group)} properties in this range, '
                                                 'under different names or months'})
                continue
        addresses = [b['job_address'] for b, _ in group]
        if first_name_given:
            first, why = first_name_given, None
        elif email.lower() in greetings:
            first, why = greetings[email.lower()], None
            by_hand.append((base, first))
        else:
            first, why = first_name(base['customer'])
        if why:
            for b, _ in group:
                check.append({**b, 'reason': why})
            continue
        ny, nm = months_earlier(due.year, due.month)
        new_dues = [new_due_for(d, days_later) for _, d in group]
        values = {**settings,
                  'about_properties': about_properties(addresses),
                  'first_name': first,
                  'due_month': month_label(due.year, due.month),
                  'new_month': part_of_month(new_dues[0]) if days_later else month_label(ny, nm),
                  'new_month_name': MONTHS[nm - 1],
                  'reminder_month_name': MONTHS[months_earlier(ny, nm, 1)[1] - 1],
                  'reminder_when': reminder_when(new_dues[0])}
        ready.append({**base, 'first_name': first, 'job_addresses': addresses,
                      'due_dates': [d.isoformat() for _, d in group],
                      'new_due_dates': [d.isoformat() for d in new_dues],
                      'job_address': ' | '.join(addresses),
                      'due_month': values['due_month'], 'new_month': values['new_month'],
                      'subject': render(subject_t, values),
                      'body': re.sub(r'\n{3,}', '\n\n', render(body_t, values))})

    out_dir.mkdir(parents=True)
    list_cols = ['export_line', 'email', 'first_name', 'customer', 'job_address',
                 'due_date', 'due_month', 'new_month', 'subject']
    with open(out_dir / 'send-list.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list_cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(ready)
    for c in check:
        c['what_to_do'] = fix_for(c['reason'])
    check_cols = ['export_line', 'reason', 'what_to_do', 'customer', 'email', 'job_address', 'due_date']
    with open(out_dir / 'check.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=check_cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(sorted(check, key=lambda c: c['export_line']))
    with open(out_dir / 'previews.txt', 'w', encoding='utf-8') as f:
        for i, r in enumerate(ready, start=1):
            f.write(f'===== {i} of {len(ready)} =====\n')
            f.write(f'To: {r["email"]}\nSubject: {r["subject"]}\n\n{r["body"]}\n')
    messages = {'template': template_name,
                'due_from': due_from.isoformat(), 'due_to': due_to.isoformat(),
                'only_email': bool(only_email), 'allow_overlap': bool(allow_overlap),
                'earlier_export': Path(earlier_export).name if earlier_export else None,
                'messages': [{k: r[k] for k in ('export_line', 'email', 'customer', 'job_addresses',
                                                'due_dates', 'new_due_dates', 'subject', 'body')}
                             for r in ready]}
    (out_dir / 'messages.json').write_text(json.dumps(messages, indent=1, ensure_ascii=False),
                                           encoding='utf-8')
    in_range_check = [c for c in check if c['reason'] not in ('due date unreadable', 'row has the wrong number of fields')]
    reasons = Counter(c['reason'] for c in check)
    held = [c for c in in_range_check]
    lines = [f'Services done {a_year(due_from, -1):%a %d %B %Y} to {a_year(due_to, -1):%a %d %B %Y} '
             f'(due {due_from:%a %d %B %Y} to {due_to:%a %d %B %Y})',
             'HELD BACK in this range: ' + ('none' if not held else f'{len(held)}, in check.csv')]
    lines += [f'  serviced {serviced(c["due_date"])} | {c["customer"] or "(no name)"} | {c["job_address"]} | {c["reason"]} '
              f'| {c["what_to_do"]}' for c in sorted(held, key=lambda c: c['export_line'])]
    if earlier_export:
        here = [r for r in restored if due_from <= r['used'] <= due_to]
        lines += [f'Due dates from {Path(earlier_export).name} (stop-gap for GES\'s due-date bug): '
                  f'{len(here)} in this range ({len(restored)} in the whole export; '
                  f'{len(unsure)} left alone, unsure, in the whole export)']
        lines += [f'  {r["customer"] or "(no name)"} | {r["job_address"]} | GES now due {r["due_date"]} '
                  f'-> used due {r["used"]:%d/%m/%Y} (serviced {a_year(r["used"], -1):%a %d/%m/%Y})'
                  for r in here]
    else:
        lines += ['Stop-gap for GES\'s due-date bug: not used (--earlier-export none)']
    if days_later:
        lines += [f'New due dates: six months earlier plus {days_later} days (--days-later), so the email '
                  'names the part of the month and the reminder for that date; respond.py answers a yes '
                  'with the same date (new_due_dates in messages.json)']
        lines += [f'  {r["customer"]} | due {date.fromisoformat(r["due_dates"][0]):%d/%m/%Y} -> new due '
                  f'{date.fromisoformat(r["new_due_dates"][0]):%a %d/%m/%Y} ({r["new_month"]}), reminder '
                  f'{reminder_when(date.fromisoformat(r["new_due_dates"][0]))}' for r in ready]
    lines += ['Greetings given by hand (greetings-by-hand.csv): ' + ('none' if not by_hand else '')]
    lines += [f'  {b["customer"]} | {b["job_address"]} | greeted as {f}' for b, f in by_hand]
    lines += [f'Greetings and addresses, for Phil to scan ({len(ready)}): customer in GES | '
              'the address as the email names it -> greeting (the last check of GES\'s text)']
    lines += [f'  {r["customer"]} | {" | ".join(" ".join(a.split()) for a in r["job_addresses"])} '
              f'-> Dear {r["first_name"]}' for r in ready]
    multi = [r for r in ready if len(r['job_addresses']) > 1]
    lines += ['One email for several properties: ' + ('none' if not multi else '')]
    lines += [f'  {r["customer"]} | {r["job_address"]}' for r in multi]
    lines += ['',
             f'Prepared {datetime.now():%d %B %Y %H:%M}',
             f'Export: {export}',
             f'Earlier export, for the stop-gap: {earlier_export or "none"}',
             f'Template: {template_path}',
             f'Due from {due_from:%d %B %Y} to {due_to:%d %B %Y}, both included'
             + ('; OVERRIDE: --allow-overlap given' if allow_overlap else ''),
             f'Limited to one customer\'s email address: {"yes" if only_email else "no"}'
             + (f'; greeting given by hand: {first_name_given}' if first_name_given else ''),
             f'Rows in the export: {len(rows)}',
             f'Rows due in that range: {len(in_range)}',
             f'Emails ready: {len(ready)}',
             f'Rows due in that range that need checking: {len(in_range_check)}',
             f'Rows anywhere in the export that could not be read: {len(check) - len(in_range_check)}']
    lines += [f'  {v} {k}' for k, v in reasons.most_common()]
    lines.append('Due dates already sent with this template: '
                 + ('none' if not done else ''))
    lines += [f'  {a:%d %B %Y} to {b:%d %B %Y}, sent {on} ({folder})' for a, b, on, folder in done]
    (out_dir / 'summary.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return lines


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--export', required=True)
    p.add_argument('--due-from')
    p.add_argument('--due-to')
    p.add_argument('--serviced-from', help='in place of --due-from: the first service date (a year before)')
    p.add_argument('--serviced-to', help='in place of --due-to: the last service date (a year before)')
    p.add_argument('--next-week', action='store_true',
                   help='the 7 days after the last due date sent, in place of --due-from and --due-to')
    p.add_argument('--days-later', type=int, default=0, metavar='N',
                   help='new due date N days after the same day six months earlier; the email then says '
                        '"late April 2027" and the reminder for that date (default 0: "April 2027")')
    p.add_argument('--allow-overlap', action='store_true',
                   help='the override: prepare due dates already sent (the sent log still skips those sent)')
    p.add_argument('--template', required=True)
    p.add_argument('--out', help='default out/<template>_<from>_to_<to>')
    p.add_argument('--settings', default=str(HERE / 'settings.local.json'))
    p.add_argument('--only-email', help='a test: only the rows with this email address')
    p.add_argument('--first-name', help='with --only-email: the greeting\'s name, given by hand')
    p.add_argument('--dates-log', default=str(HERE / 'dates-log.csv'))
    p.add_argument('--greetings', default=str(HERE / 'greetings-by-hand.csv'))
    p.add_argument('--earlier-export', default=str(STOPGAP_EXPORT),
                   help='the stop-gap for GES\'s due-date bug (default: the 28 November 2026 export); none to stop it')
    a = p.parse_args(argv)
    earlier = None if a.earlier_export.lower() == 'none' else a.earlier_export
    try:
        if a.serviced_from or a.serviced_to:
            if not (a.serviced_from and a.serviced_to) or a.due_from or a.due_to or a.next_week:
                raise Stop('give --serviced-from and --serviced-to together, and without the due dates '
                           'or --next-week')
            a.due_from = a_year(parse_day(a.serviced_from), 1).isoformat()
            a.due_to = a_year(parse_day(a.serviced_to), 1).isoformat()
        if a.next_week:
            if a.due_from or a.due_to:
                raise Stop('give either --next-week or --due-from and --due-to, not both')
            due_from, due_to = next_week(a.dates_log, Path(a.template).stem)
        elif a.due_from and a.due_to:
            due_from, due_to = parse_day(a.due_from), parse_day(a.due_to)
        else:
            raise Stop('give --due-from and --due-to, or --next-week')
        out = a.out or str(HERE / 'out' / f'{Path(a.template).stem}_{due_from}_to_{due_to}')
        lines = prepare(a.export, due_from, due_to, a.template, out, a.settings,
                        a.only_email, a.first_name, a.dates_log, a.allow_overlap, a.greetings, earlier,
                        days_later=a.days_later)
        lines.append(f'Folder: {out}')
    except Stop as e:
        print(f'STOPPED: {e}', file=sys.stderr)
        return 1
    print('\n'.join(lines))
    return 0


if __name__ == '__main__':
    sys.exit(main())
