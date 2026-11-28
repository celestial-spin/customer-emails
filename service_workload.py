#!/usr/bin/env python3
"""How much servicing work there is, month by month: GES's service records
cross-referenced with its invoices.

Three GES exports, each read by column name (console standard 6):
  --due-report  the Gas Service Due report: each property's next due date.
  --invoices    the weekly Invoices export: one row per invoice, with its job address.
  --lines       GES's custom export: one row per invoice line, with its description.
Invoices marked Archived? are left out (console standard 7).

Part A, the cross-reference. Every property now due on or after --since plus 12
months had a gas service or safety record in the 12 months before. For each, it
looks for an invoice at the same job address dated between 61 days before and 45
days after the due date less 12 months (GES keeps the old anniversary when a
service is done up to 60 days early), and reads what that invoice says was done.

Part B, the workload. Every invoice in the custom export dated in the 12 months
from --year-from that has a service or a landlord's safety check on it: visits,
boilers, gas fires (and space heaters) and other appliances, by month.

What was serviced is read from the line descriptions by fixed rules, written
below; a service line naming no appliance is counted as one boiler and marked so.
A fire on a line that says capped or removed is not counted as serviced.
Every figure traces to invoice numbers in the CSV files it writes (console
standard 5). It changes no export and asks nothing (standards 12 and 17).

Usage (from this folder):
  python3 service_workload.py --due-report ../data/ges-exports/<due>.csv \\
      --invoices ../data/ges-exports/<weekly>.csv --lines ../data/ges-exports/<custom>.csv \\
      --since 2025-11-29 --year-from 2025-10-01 --out out/<new folder>
"""
import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

WINTER = {10, 11, 12, 1, 2, 3}
SERVICE_WORDS = re.compile(r'servic', re.I)
CHECK_WORDS = re.compile(r'safety check|cp12|gas safety', re.I)
NOT_WORK = re.compile(r'quotation|quote date', re.I)
CAPPED = re.compile(r'capped|cap end|remov', re.I)
APPLIANCES = {
    'boilers': re.compile(r'^(boilers?|bliler|blr)$'),
    'fires': re.compile(r'^(fires?)$'),
    'hobs': re.compile(r'^hobs?$'),
    'cylinders': re.compile(r'^cylinders?$'),
}
NUMBERS = {'2': 2, 'two': 2, 'x2': 2, '2x': 2, '3': 3, 'three': 3, 'x3': 3, '3x': 3}


class Stop(Exception):
    pass


def read(path, needed):
    with open(path, newline='', encoding='utf-8-sig') as f:
        r = csv.DictReader(f)
        missing = [c for c in needed if c not in (r.fieldnames or [])]
        if missing:
            raise Stop(f'{path} has no column named: {", ".join(missing)}')
        return list(r)


def day(text):
    for fmt in ('%d/%m/%Y', '%Y-%m-%d'):
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            pass
    return None


def year_before(d):
    try:
        return d.replace(year=d.year - 1)
    except ValueError:  # 29 February
        return d.replace(year=d.year - 1, day=28)


def address_key(a):
    return re.sub(r'[^a-z0-9]', '', a.lower())


def read_work(texts):
    """What the descriptions say was done. Returns a dict of counts and marks."""
    out = Counter()
    for text in texts:
        t = ' '.join(text.split()).lower()
        if not t or NOT_WORK.search(t):
            continue
        service, check = bool(SERVICE_WORDS.search(t)), bool(CHECK_WORDS.search(t))
        if not (service or check):
            continue
        out['service_lines'] += service
        out['safety_check'] |= check
        tokens = re.findall(r'[a-z0-9]+', t)
        found = False
        for i, tok in enumerate(tokens):
            kind = next((k for k, rx in APPLIANCES.items() if rx.match(tok)), None)
            if tok == 'heater' and i and tokens[i - 1] == 'space':
                kind = 'fires'
            if not kind:
                continue
            found = True
            n = 1
            for back in tokens[max(0, i - 3):i]:
                n = NUMBERS.get(back, n)
            if kind == 'fires' and CAPPED.search(t):
                out['fire_capped_or_removed'] = 1
                continue
            out[kind] += n
        if service and not found:
            out['boilers'] += 1
            out['boiler_assumed'] = 1
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--due-report', required=True)
    p.add_argument('--invoices', required=True)
    p.add_argument('--lines', required=True)
    p.add_argument('--since', required=True, help='first day of the 12 months for part A')
    p.add_argument('--year-from', required=True, help='first day of the 12 months for part B')
    p.add_argument('--out', required=True)
    a = p.parse_args(argv)
    try:
        out = Path(a.out)
        if out.exists():
            raise Stop(f'{out} already exists')
        since, year_from = day(a.since), day(a.year_from)
        due_rows = read(a.due_report, ['Gas Service Due Date', 'Job Address', 'Customer'])
        inv_rows = read(a.invoices, ['Invoice Date', 'Invoice Number', 'Job Address', 'Job Description',
                                     'Net Invoice Amount', 'Archived?'])
        line_rows = read(a.lines, ['Invoice Number', 'Invoice Date', 'Archived?', 'Line Description',
                                   'Net Line Total'])
    except Stop as e:
        print(f'STOPPED: {e}', file=sys.stderr)
        return 1

    lines_by_inv = defaultdict(list)
    line_date, line_net = {}, Counter()
    for r in line_rows:
        if r['Archived?'].strip().lower().startswith('yes'):
            continue
        lines_by_inv[r['Invoice Number']].append(r['Line Description'])
        line_date[r['Invoice Number']] = day(r['Invoice Date'])
        try:
            line_net[r['Invoice Number']] += float(r['Net Line Total'] or 0)
        except ValueError:
            pass

    invoices = defaultdict(list)  # address key -> invoices
    for r in inv_rows:
        if r['Archived?'].strip().lower().startswith('yes'):
            continue
        d = day(r['Invoice Date'])
        texts = lines_by_inv.get(r['Invoice Number']) or [r['Job Description']]
        work = read_work(texts)
        invoices[address_key(r['Job Address'])].append({
            'number': r['Invoice Number'], 'date': d, 'net': r['Net Invoice Amount'],
            'lines_known': r['Invoice Number'] in lines_by_inv, 'work': work,
            'is_service': bool(work['service_lines'] or work['safety_check'])})

    # Part A
    first_due = since.replace(year=since.year + 1)
    a_rows, unmatched_reason = [], Counter()
    for r in due_rows:
        due = day(r['Gas Service Due Date'])
        if not due or due < first_due:
            continue
        anniversary = year_before(due)
        lo, hi = anniversary - timedelta(days=61), anniversary + timedelta(days=45)
        cands = [i for i in invoices.get(address_key(r['Job Address']), []) if i['date'] and lo <= i['date'] <= hi]
        service_cands = [i for i in cands if i['is_service']]
        pick = min(service_cands or cands, key=lambda i: abs((i['date'] - anniversary).days), default=None)
        w = pick['work'] if pick else Counter()
        if not pick:
            status = 'no invoice at this address in the window'
        elif not pick['is_service']:
            status = 'invoice found, but it names no service or safety check'
        else:
            status = 'service invoice found'
        unmatched_reason[status] += 1
        month = (pick['date'] if pick else anniversary)
        a_rows.append({'customer': r['Customer'], 'job_address': r['Job Address'],
                       'due_date': r['Gas Service Due Date'], 'service_month': f'{month:%Y-%m}',
                       'status': status, 'invoice': pick['number'] if pick else '',
                       'invoice_date': f"{pick['date']:%d/%m/%Y}" if pick else '',
                       'net': pick['net'] if pick else '',
                       'lines_known': pick['lines_known'] if pick else '',
                       'other_invoices_in_window': len(cands) - (1 if pick else 0),
                       'boilers': w['boilers'], 'fires': w['fires'], 'hobs': w['hobs'],
                       'cylinders': w['cylinders'], 'boiler_assumed': w['boiler_assumed'],
                       'safety_check': w['safety_check'],
                       'fire_capped_or_removed': w['fire_capped_or_removed']})

    # Part B
    year_to = year_from.replace(year=year_from.year + 1)
    b_rows = []
    for number, texts in lines_by_inv.items():
        d = line_date.get(number)
        if not d or not (year_from <= d < year_to):
            continue
        w = read_work(texts)
        if not (w['service_lines'] or w['safety_check']):
            continue
        b_rows.append({'invoice': number, 'invoice_date': f'{d:%d/%m/%Y}', 'month': f'{d:%Y-%m}',
                       'net': f'{line_net[number]:.2f}', 'boilers': w['boilers'], 'fires': w['fires'],
                       'hobs': w['hobs'], 'cylinders': w['cylinders'],
                       'boiler_assumed': w['boiler_assumed'], 'safety_check': w['safety_check'],
                       'fire_capped_or_removed': w['fire_capped_or_removed']})

    out.mkdir(parents=True)
    for name, rows in (('A-service-records-and-invoices.csv', a_rows), ('B-service-invoices.csv', b_rows)):
        with open(out / name, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ['none'])
            w.writeheader()
            w.writerows(rows)

    def appliances(r):
        return int(r['boilers']) + int(r['fires']) + int(r['hobs']) + int(r['cylinders'])

    lines = [f'Run {datetime.now():%d %B %Y %H:%M}', '',
             f'PART A: properties with a gas record in the 12 months from {since:%d %B %Y}: {len(a_rows)}']
    lines += [f'  {v:4}  {k}' for k, v in unmatched_reason.most_common()]
    found = [r for r in a_rows if r['status'] == 'service invoice found']
    known = [r for r in found if r['lines_known'] is True]
    lines += [f'  of the {len(found)} with a service invoice, {len(known)} have their lines in the custom export:',
              f'       with a gas fire or space heater serviced too: {sum(1 for r in known if r["fires"])}',
              f'       more than one appliance (boilers, fires, hobs, cylinders): {sum(1 for r in known if appliances(r) > 1)}',
              f'       a fire capped or removed: {sum(1 for r in known if r["fire_capped_or_removed"])}',
              f'       a landlord safety check named: {sum(1 for r in known if r["safety_check"])}',
              f'       no appliance named, counted as one boiler: {sum(1 for r in known if r["boiler_assumed"])}', '',
              f'PART B: invoices with a service or safety check, {year_from:%d %B %Y} to {year_to - timedelta(days=1):%d %B %Y}: {len(b_rows)}',
              '  month     visits  boilers  fires  hobs  cylinders  2+appliances  safety-check  net £']
    by = defaultdict(list)
    for r in b_rows:
        by[r['month']].append(r)
    tot = {'W': Counter(), 'S': Counter()}
    for m in sorted(by):
        rs = by[m]
        c = Counter(visits=len(rs), boilers=sum(r['boilers'] for r in rs), fires=sum(r['fires'] for r in rs),
                    hobs=sum(r['hobs'] for r in rs), cylinders=sum(r['cylinders'] for r in rs),
                    multi=sum(1 for r in rs if appliances(r) > 1), check=sum(1 for r in rs if r['safety_check']))
        net = sum(float(r['net']) for r in rs)
        tot['W' if int(m[5:]) in WINTER else 'S'].update(c)
        tot['W' if int(m[5:]) in WINTER else 'S']['net_pence'] += round(net * 100)
        lines.append(f'  {m}  {c["visits"]:6}  {c["boilers"]:7}  {c["fires"]:5}  {c["hobs"]:4}  {c["cylinders"]:9}'
                     f'  {c["multi"]:12}  {c["check"]:12}  {net:8.2f}')
    for k, label in (('W', 'October to March'), ('S', 'April to September')):
        c = tot[k]
        lines.append(f'  {label}: {c["visits"]} visits, {c["boilers"]} boilers, {c["fires"]} fires, '
                     f'{c["hobs"]} hobs, {c["cylinders"]} cylinders; {c["multi"]} visits with 2+ appliances; '
                     f'{c["check"]} name a safety check; net £{c["net_pence"] / 100:,.2f}')
    (out / 'summary.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))
    return 0


if __name__ == '__main__':
    sys.exit(main())
