#!/usr/bin/env python3
"""How many of the properties emailed have been rescheduled, by their original due date.

  python3 conversion.py                  # the newest Gas Service Due export
  python3 conversion.py --export ../data/ges-exports/<export>.csv

Every run starts from nothing and reads it all again (Phil, 6 December 2026), so
a customer who says yes weeks after the email is counted on the day their
service was originally due, not on the day they said yes:

1. Reads sent-log.csv: every property emailed with the template (result "sent"),
   with its due date as the export gave it when the email was prepared
   (due_dates; send.py writes it). A property emailed twice counts once, from
   its first email. An email with no due date (a test to one customer) is
   left out and counted in the summary.
2. Reads the newest *_gas-service-reports.csv in ~/Projects/AHS/data/ges-exports/
   (or --export), matching each property by its job address (capitals and
   spacing ignored). Where the address has several rows, the row with the same
   email address is used; if that still leaves several, a row whose due date
   was already past when the email went is an old record and is left out
   (15 December 2026: three properties had one).
3. Compares each property's due date now with its original one:
     rescheduled          now in the new month (six months before the original)
     rescheduled, serviced  in the new month a year or more on: serviced in the
                          new month, and GES has set the next one
     said no              one day from the original date (Phil, 7 December 2026):
                          a customer who says no by phone, or anywhere the tool
                          cannot read, has their due date moved one day earlier
                          by Jade, as a mark; not counted, listed
     kept                 still in the original month (any year)
     other move           any other date: not counted, listed in the summary
                          for Phil (the due dates GES moved into the past on
                          2 December 2026 would land here)
     not found            no row for the address, or several rows and none
                          with the email: not counted, listed
   The stop-gap for GES's due-date bug (prepare.py's notes) applies here too:
   a date now in the past that the earlier export had later is read as the
   later one, so a property the bug moved is not listed as an other move.
   A yes counts only once Jade has changed the due date in GES: a customer
   who rings and books but whose due date is left alone is counted as kept.
4. For each day from the first original due date to the last (every day, so
   the dates are evenly spaced): properties emailed and rescheduled that
   day; the daily rate; the rolling week's rate (the 7 days ending that day,
   totals over totals, so a quiet day weighs less); and the running total
   rescheduled. Rates are worked out here, in code (console standard 1).
5. Writes, replacing the last run's:
   - out/conversion/ (kept out of git): properties.csv (each property and how
     it was counted), daily.csv and summary.txt.
   - ~/Projects/AHS/console/artefacts/customer-emails/ (kept out of the console's
     git): conversion.html, the chart (open it in a browser; each line can be
     turned off and on), and conversion-daily.csv, the same figures for the
     console. Counts only: no names, emails or addresses.
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import prepare
from prepare import COL_ADDRESS, COL_DUE, COL_EMAIL, Stop, months_earlier

HERE = Path(__file__).resolve().parent
EXPORTS = prepare.EXPORTS
CONSOLE_DIR = HERE.parent / 'console' / 'artefacts' / 'customer-emails'
DAILY_COLS = ['original_due_date', 'emailed', 'rescheduled', 'daily_pct',
              'week_emailed', 'week_rescheduled', 'week_pct', 'total_emailed', 'total_rescheduled']
COUNTED = ('rescheduled', 'rescheduled, serviced')
FIGURES_COLS = ['run_date', 'export', 'week', 'emailed_on', 'emailed', 'replied_by_email', 'texted', 'moved',
                'said_no', 'kept', 'other_or_not_found', 'moved_pct']


def key(address):
    return ' '.join(address.lower().split())


def newest_export(folder):
    found = sorted(Path(folder).glob('*_gas-service-reports.csv'))
    if not found:
        raise Stop(f'no Gas Service Due export in {folder}')
    return found[-1]


def read_sent(log_path, template):
    """Each property emailed once: (email, address, original due date, sent on); and the number left out."""
    log_path = Path(log_path)
    if not log_path.exists():
        return [], 0
    seen, out, no_date = set(), [], 0
    with open(log_path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['template'] != template or r['result'] != 'sent':
                continue
            addresses = r['job_addresses'].split(' | ')
            dues = r.get('due_dates', '').split(' | ') if r.get('due_dates') else []
            if len(dues) != len(addresses):
                no_date += len(addresses)
                continue
            for a, d in zip(addresses, dues):
                if key(a) in seen:
                    continue
                seen.add(key(a))
                out.append({'email': r['email'], 'job_address': a,
                            'original': datetime.strptime(d, '%Y-%m-%d').date(),
                            'sent_on': r['time'][:10]})
    return out, no_date


def kind(original, now):
    if abs((now - original).days) == 1:
        return 'said no'
    ny, nm = months_earlier(original.year, original.month)
    if now.month == nm and now.year >= ny:
        return 'rescheduled' if now.year == ny else 'rescheduled, serviced'
    if now.month == original.month and now.year >= original.year:
        return 'kept'
    return 'other move'


def due_of(row, fixes):
    if row['_index'] in fixes:
        return fixes[row['_index']]
    try:
        return datetime.strptime((row.get(COL_DUE) or '').strip(), '%d/%m/%Y').date()
    except ValueError:
        return None


def classify(sent, export_rows, fixes=None):
    """fixes: {index in export_rows: the date to use}, from prepare.stopgap_dates."""
    fixes = fixes or {}
    by_address = defaultdict(list)
    for i, row in enumerate(export_rows):
        by_address[key(row.get(COL_ADDRESS) or '')].append({**row, '_index': i})
    for p in sent:
        rows = by_address.get(key(p['job_address']), [])
        if len(rows) > 1:
            rows = [r for r in rows if (r.get(COL_EMAIL) or '').strip().lower() == p['email'].lower()]
        if len(rows) > 1 and p.get('sent_on'):
            # an old record left at the address (8 and 15 December 2026: three properties): a due date
            # already past when the email went is not the current one; a move or the mark is always later
            sent_day = date.fromisoformat(p['sent_on'])
            current = [r for r in rows if not (due_of(r, fixes) and due_of(r, fixes) < sent_day)]
            rows = current or rows
        dues = {(fixes[r['_index']].strftime('%d/%m/%Y') if r['_index'] in fixes else (r.get(COL_DUE) or '').strip(),
                 r['_index'] in fixes) for r in rows}
        p['new_month'] = prepare.month_label(*months_earlier(p['original'].year, p['original'].month))
        if len(dues) != 1:
            p['now'], p['kind'] = '', 'not found'
            continue
        text, fixed = dues.pop()
        try:
            now = datetime.strptime(text, '%d/%m/%Y').date()
        except ValueError:
            p['now'], p['kind'] = '', 'not found'
            continue
        p['stopgap'] = 'yes' if fixed else ''
        p['now'], p['kind'] = now.isoformat(), kind(p['original'], now)
    return sent


def pct(part, whole):
    return round(100 * part / whole, 1) if whole else None


def daily(props):
    if not props:
        return []
    emailed, done, sent_on = defaultdict(int), defaultdict(int), defaultdict(set)
    for p in props:
        emailed[p['original']] += 1
        done[p['original']] += p['kind'] in COUNTED
        sent_on[p['original']].add(p['sent_on'])
    first, last = min(emailed), max(emailed)
    days, total_e, total_r = [], 0, 0
    d = first
    while d <= last:
        total_e += emailed[d]
        total_r += done[d]
        window = [d - timedelta(days=i) for i in range(7)]
        we, wr = sum(emailed[w] for w in window), sum(done[w] for w in window)
        days.append({'original_due_date': d.isoformat(), 'emailed': emailed[d], 'rescheduled': done[d],
                     'daily_pct': pct(done[d], emailed[d]), 'week_emailed': we, 'week_rescheduled': wr,
                     'week_pct': pct(wr, we), 'total_emailed': total_e, 'total_rescheduled': total_r,
                     'sent_on': sorted(sent_on[d])})
        d += timedelta(days=1)
    return days


def addresses_in(log_path, col, keep):
    """Job address keys in a log (column col, ' | ' between several) whose row passes keep."""
    found = set()
    if log_path and Path(log_path).exists():
        with open(log_path, newline='', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if keep(r):
                    found.update(key(a) for a in (r.get(col) or '').split(' | ') if a.strip())
    return found


def year_before(d):
    try:
        return d.replace(year=d.year - 1)
    except ValueError:  # 29 February
        return d.replace(year=d.year - 1, day=28)


def by_week(props, dates_log, template, replies_log=None, texts_log=None):
    """The figures for each week sent (dates-log.csv), then any other emails, then all."""
    replied = addresses_in(replies_log, 'job_address', lambda r: r['part'].startswith('replied'))
    texted = addresses_in(texts_log, 'job_addresses',
                          lambda r: r['template'] == template and r['result'] == 'sent')

    def figures(week, on, group):
        moved = sum(p['kind'] in COUNTED for p in group)
        return {'week': week, 'emailed_on': on, 'emailed': len(group),
                'replied_by_email': sum(key(p['job_address']) in replied for p in group),
                'texted': sum(key(p['job_address']) in texted for p in group),
                'moved': moved, 'said_no': sum(p['kind'] == 'said no' for p in group),
                'kept': sum(p['kind'] == 'kept' for p in group),
                'other_or_not_found': sum(p['kind'] in ('other move', 'not found') for p in group),
                'moved_pct': pct(moved, len(group))}

    rows, placed = [], set()
    for d_from, d_to, on, _ in (prepare.dates_done(dates_log, template) if dates_log else []):
        group = [p for p in props if d_from <= p['original'] <= d_to]
        placed.update(id(p) for p in group)
        rows.append(figures(f'services {year_before(d_from):%d/%m} to {year_before(d_to):%d/%m/%Y}', on, group))
    rest = [p for p in props if id(p) not in placed]
    if rest:
        rows.append(figures('other emails', '', rest))
    rows.append(figures('all', '', props))
    return rows


def record_figures(log_path, rows, run_date, export_name):
    """Puts this run's figures in figures-log.csv: one set per day and export, the day's latest
    run replacing an earlier one; earlier days are kept, a record of how the numbers change
    (Phil, 15 December 2026). Counts only."""
    kept = []
    if Path(log_path).exists():
        with open(log_path, newline='', encoding='utf-8') as f:
            kept = [r for r in csv.DictReader(f) if (r['run_date'], r['export']) != (run_date, export_name)]
    new = [{**r, 'run_date': run_date, 'export': export_name} for r in rows]
    write_csv(log_path, FIGURES_COLS, kept + new)
    return len(new)


def write_csv(path, cols, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow({k: ('' if r.get(k) is None else r.get(k)) for k in cols})


def page(data):
    template = (HERE / 'templates' / 'conversion-chart.html').read_text(encoding='utf-8')
    blob = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    return template.replace('/*DATA*/null', blob)


def run(export, log_path, template, out_dir, console_dir, today=None, earlier_export=None,
        dates_log=None, replies_log=None, texts_log=None, figures_log=None):
    today = today or date.today()
    export = Path(export)
    sent, no_date = read_sent(log_path, template)
    rows = prepare.read_export(export)
    fixes = prepare.stopgap_dates(rows, prepare.read_earlier(earlier_export), today)[0] if earlier_export else {}
    props = classify(sent, rows, fixes)
    days = daily(props)
    counts = {k: sum(p['kind'] == k for p in props)
              for k in ('rescheduled', 'rescheduled, serviced', 'said no', 'kept', 'other move', 'not found')}
    counted = counts['rescheduled'] + counts['rescheduled, serviced']

    out_dir, console_dir = Path(out_dir), Path(console_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    console_dir.mkdir(parents=True, exist_ok=True)
    props.sort(key=lambda p: (p['original'], p['job_address']))
    write_csv(out_dir / 'properties.csv',
              ['original', 'new_month', 'now', 'stopgap', 'kind', 'sent_on', 'email', 'job_address'], props)
    write_csv(out_dir / 'daily.csv', DAILY_COLS, days)
    write_csv(console_dir / 'conversion-daily.csv', DAILY_COLS, days)

    lines = [f'Conversion, built {today:%d %B %Y} from {export.name} (template {template})',
             f'Properties emailed: {len(props)}; rescheduled: {counted}'
             + (f' ({pct(counted, len(props))}%)' if props else ''),
             *[f'  {k}: {n}' for k, n in counts.items()],
             f'Emails left out, no due date recorded (tests to one customer): {no_date}',
             'Stop-gap for GES\'s due-date bug: ' + (f'{Path(earlier_export).name}, used for '
             f'{sum(bool(p.get("stopgap")) for p in props)} properties' if earlier_export else 'not used'), '']
    weeks = by_week(props, dates_log, template, replies_log, texts_log)
    lines.append('BY WEEK (replied by email: as of the last replies.py run; a yes by text or phone shows as moved)')
    for r in weeks:
        share = '' if r['moved_pct'] is None else f" ({r['moved_pct']}%)"
        lines.append(f"  {r['week']:<33} {r['emailed_on']:<10} emailed {r['emailed']:>3} | replied by email "
                     f"{r['replied_by_email']:>3} | texted {r['texted']:>3} | moved {r['moved']:>3}{share}"
                     f" | said no {r['said_no']} | kept {r['kept']} | other or not found {r['other_or_not_found']}")
    write_csv(out_dir / 'by-week.csv', FIGURES_COLS[2:], weeks)
    if figures_log:
        added = record_figures(figures_log, weeks, today.isoformat(), export.name)
        lines.append(f'Recorded in {Path(figures_log).name}: {added} rows (one per week; the day\'s latest run)')
    lines.append('')
    for k in ('said no', 'other move', 'not found'):
        listed = [p for p in props if p['kind'] == k]
        lines.append(f'{k.upper()}, not counted' + (', for Phil to look at' if k != 'said no' else '') + ': ' + ('none' if not listed else str(len(listed))))
        lines += [f'  due {p["original"]:%d/%m/%Y} | now {p["now"] or "-"} | {p["job_address"]} | {p["email"]}'
                  for p in listed]
    (out_dir / 'summary.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')

    data = {'built': today.isoformat(), 'export': export.name, 'template': template,
            'emailed': len(props), 'rescheduled': counted, 'counts': counts, 'no_date': no_date,
            'days': days}
    (console_dir / 'conversion.html').write_text(page(data), encoding='utf-8')
    return lines


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--export', help='a Gas Service Due export (default: the newest in the exports folder)')
    p.add_argument('--template', default='service-to-summer')
    p.add_argument('--log', default=str(HERE / 'sent-log.csv'))
    p.add_argument('--out', default=str(HERE / 'out' / 'conversion'))
    p.add_argument('--console-dir', default=str(CONSOLE_DIR))
    p.add_argument('--earlier-export', default=str(prepare.STOPGAP_EXPORT),
                   help='the stop-gap for GES\'s due-date bug (default: the 28 November 2026 export); none to stop it')
    a = p.parse_args(argv)
    earlier = None if a.earlier_export.lower() == 'none' else a.earlier_export
    try:
        export = Path(a.export) if a.export else newest_export(EXPORTS)
        lines = run(export, a.log, a.template, a.out, a.console_dir, earlier_export=earlier,
                    dates_log=HERE / 'dates-log.csv', replies_log=HERE / 'replies-log.csv',
                    texts_log=HERE / 'texts-log.csv', figures_log=HERE / 'figures-log.csv')
    except Stop as e:
        print(f'STOPPED: {e}', file=sys.stderr)
        return 1
    print('\n'.join(lines[:next(i for i, x in enumerate(lines) if x.startswith('SAID NO'))]))
    print(f'Lists for Phil: {Path(a.out) / "summary.txt"}')
    print(f'Chart: {Path(a.console_dir) / "conversion.html"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
