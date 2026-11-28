#!/usr/bin/env python3
"""Prepare one email to a group of customers, from GES's Gas Service Due export.

What it does, in order:
  1. Reads the export by column name (console standard 6). A missing column
     stops the run with exit code 1.
  2. Keeps the properties whose gas service is due between two dates, both
     included.
  3. Works out each customer's first name for the greeting, and the month the
     service would move to: six months before the month it is due.
  4. Writes, into a new folder:
       send-list.csv  one line per email that is ready
       check.csv      every row it could not prepare, with the reason
                      (console standard 8: nothing dropped silently or guessed)
       previews.txt   every ready email in full, to read before anything is sent
       messages.json  the same emails, which send.py sends exactly as previewed
       summary.txt    the counts

Nothing is sent and the export is not changed. It runs start to finish without
asking anything (console standard 17). The output folder must not exist yet,
so a set of previews someone has read is never overwritten.

Usage (from this folder):
  python3 prepare.py --export PATH --due-from 2027-11-01 --due-to 2027-11-14 \\
      --template templates/service-to-summer.txt --out out/2027-11-01_to_2027-11-14

A test for one customer: add --only-email ADDRESS, which ignores every row with
another email address, and if their GES name gives no first name (a firm's name,
say), --first-name NAME for the greeting.

Slots the template may use: {{first_name}}, {{due_month}} ("November 2027"),
{{new_month}} ("May 2027"), {{new_month_name}} ("May"), and any key in the
settings file (settings.local.json, kept out of git), such as {{office_phone}}.
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent

COL_DUE = 'Gas Service Due Date'
COL_ADDRESS = 'Job Address'
COL_CUSTOMER = 'Customer'
COL_EMAIL = 'Email Address'
REQUIRED = [COL_DUE, COL_ADDRESS, COL_CUSTOMER, COL_EMAIL]

MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
          'August', 'September', 'October', 'November', 'December']

TITLES = {'mr', 'mrs', 'ms', 'miss', 'mx', 'dr', 'rev', 'revd', 'sir', 'lady',
          'lord', 'prof', 'master'}
FIRM_WORDS = re.compile(
    r'\b(ltd|limited|plc|llp|lettings?|estates?|properties|property|housing|homes|'
    r'council|management|services|trust|church|school|association|group|company|'
    r'partners|agency|agents|investments|developments|landlord|tenant|occupier)\b'
    r'|c/o', re.I)
MORE_THAN_ONE = re.compile(r'&|\+|/|\band\b', re.I)
NAME_WORD = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*")
EMAIL = re.compile(r'[^@\s;,]+@[^@\s;,]+\.[^@\s;,]+')
SLOT = re.compile(r'{{\s*([a-z_]+)\s*}}')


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


def months_earlier(year, month, n=6):
    """The (year, month) n months before the given one."""
    total = year * 12 + (month - 1) - n
    return total // 12, total % 12 + 1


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
        return list(reader)


def prepare(export, due_from, due_to, template_path, out_dir, settings_path,
            only_email=None, first_name_given=None):
    if due_to < due_from:
        raise Stop('--due-to is before --due-from')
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
    in_range, check = [], []
    for n, row in enumerate(rows, start=2):  # line 1 is the header
        base = {'export_line': n,
                'customer': (row.get(COL_CUSTOMER) or '').strip(),
                'email': (row.get(COL_EMAIL) or '').strip(),
                'job_address': (row.get(COL_ADDRESS) or '').strip(),
                'due_date': (row.get(COL_DUE) or '').strip()}
        if only_email and base['email'].lower() != only_email.lower():
            continue
        if None in row or any(v is None for v in row.values()):
            check.append({**base, 'reason': 'row has the wrong number of fields'})
            continue
        try:
            due = datetime.strptime(base['due_date'], '%d/%m/%Y').date()
        except ValueError:
            check.append({**base, 'reason': 'due date unreadable'})
            continue
        if due_from <= due <= due_to:
            in_range.append((base, due))

    by_email = Counter(b['email'].lower() for b, _ in in_range if b['email'])
    ready = []
    for base, due in in_range:
        email = base['email']
        if not email:
            check.append({**base, 'reason': 'no email address'})
            continue
        if not EMAIL.fullmatch(email):
            check.append({**base, 'reason': 'email address unreadable, or more than one'})
            continue
        if by_email[email.lower()] > 1:
            check.append({**base, 'reason': f'same email on {by_email[email.lower()]} properties in this range'})
            continue
        first, why = (first_name_given, None) if first_name_given else first_name(base['customer'])
        if why:
            check.append({**base, 'reason': why})
            continue
        ny, nm = months_earlier(due.year, due.month)
        values = {**settings,
                  'first_name': first,
                  'due_month': month_label(due.year, due.month),
                  'new_month': month_label(ny, nm),
                  'new_month_name': MONTHS[nm - 1]}
        ready.append({**base, 'first_name': first,
                      'due_month': values['due_month'], 'new_month': values['new_month'],
                      'subject': render(subject_t, values),
                      'body': render(body_t, values)})

    out_dir.mkdir(parents=True)
    list_cols = ['export_line', 'email', 'first_name', 'customer', 'job_address',
                 'due_date', 'due_month', 'new_month', 'subject']
    with open(out_dir / 'send-list.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list_cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(ready)
    check_cols = ['export_line', 'reason', 'customer', 'email', 'job_address', 'due_date']
    with open(out_dir / 'check.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=check_cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(sorted(check, key=lambda c: c['export_line']))
    with open(out_dir / 'previews.txt', 'w', encoding='utf-8') as f:
        for i, r in enumerate(ready, start=1):
            f.write(f'===== {i} of {len(ready)} =====\n')
            f.write(f'To: {r["email"]}\nSubject: {r["subject"]}\n\n{r["body"]}\n')
    messages = {'template': Path(template_path).stem,
                'messages': [{k: r[k] for k in ('export_line', 'email', 'customer', 'subject', 'body')}
                             for r in ready]}
    (out_dir / 'messages.json').write_text(json.dumps(messages, indent=1, ensure_ascii=False),
                                           encoding='utf-8')
    in_range_check = [c for c in check if c['reason'] not in ('due date unreadable', 'row has the wrong number of fields')]
    reasons = Counter(c['reason'] for c in check)
    lines = [f'Prepared {datetime.now():%d %B %Y %H:%M}',
             f'Export: {export}',
             f'Template: {template_path}',
             f'Due from {due_from:%d %B %Y} to {due_to:%d %B %Y}, both included',
             f'Limited to one customer\'s email address: {"yes" if only_email else "no"}'
             + (f'; greeting given by hand: {first_name_given}' if first_name_given else ''),
             f'Rows in the export: {len(rows)}',
             f'Rows due in that range: {len(in_range)}',
             f'Emails ready: {len(ready)}',
             f'Rows due in that range that need checking: {len(in_range_check)}',
             f'Rows anywhere in the export that could not be read: {len(check) - len(in_range_check)}']
    lines += [f'  {v} {k}' for k, v in reasons.most_common()]
    (out_dir / 'summary.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return lines


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--export', required=True)
    p.add_argument('--due-from', required=True)
    p.add_argument('--due-to', required=True)
    p.add_argument('--template', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--settings', default=str(HERE / 'settings.local.json'))
    p.add_argument('--only-email', help='a test: only the rows with this email address')
    p.add_argument('--first-name', help='with --only-email: the greeting\'s name, given by hand')
    a = p.parse_args(argv)
    try:
        lines = prepare(a.export, parse_day(a.due_from), parse_day(a.due_to),
                        a.template, a.out, a.settings, a.only_email, a.first_name)
    except Stop as e:
        print(f'STOPPED: {e}', file=sys.stderr)
        return 1
    print('\n'.join(lines))
    return 0


if __name__ == '__main__':
    sys.exit(main())
