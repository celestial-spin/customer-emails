"""Tests for conversion.py. Made-up customers and addresses only."""
import csv
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import conversion  # noqa: E402
import send  # noqa: E402

HEADER = ['Gas Service Due Date', 'Job Address', 'Customer', 'Contact Number', 'Email Address']


class Conversion(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.log = self.tmp / 'sent-log.csv'
        self.export = self.tmp / 'export.csv'
        self.out = self.tmp / 'out'
        self.console = self.tmp / 'console'

    def write_log(self, rows):
        with open(self.log, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(send.LOG_COLS)
            for email, addresses, dues, result, *rest in rows:
                sent = rest[0] if rest else '2026-12-07T09:00:00'
                w.writerow([sent, 'service-to-summer', email, addresses, dues, 'S', result, ''])

    def write_export(self, rows):
        with open(self.export, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            w.writerows(rows)

    def run_it(self):
        return conversion.run(self.export, self.log, 'service-to-summer', self.out, self.console,
                              today=date(2027, 1, 10))

    def read(self, path):
        with open(path, newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def test_an_old_record_at_the_address_is_left_out(self):
        self.write_log([('ann@example.com', '1 A Road', '2027-11-02', 'sent', '2026-12-07T09:00:00')])
        self.write_export([['20/11/2025', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                           ['02/05/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.run_it()
        self.assertEqual(self.read(self.out / 'properties.csv')[0]['kind'], 'rescheduled')

    def test_kinds(self):
        nov = date(2027, 11, 3)
        self.assertEqual(conversion.kind(nov, date(2027, 5, 1)), 'rescheduled')
        self.assertEqual(conversion.kind(nov, date(2028, 5, 20)), 'rescheduled, serviced')
        self.assertEqual(conversion.kind(nov, date(2027, 11, 3)), 'kept')
        self.assertEqual(conversion.kind(nov, date(2028, 11, 9)), 'kept')
        self.assertEqual(conversion.kind(nov, date(2023, 10, 7)), 'other move')
        self.assertEqual(conversion.kind(nov, date(2027, 6, 1)), 'other move')
        self.assertEqual(conversion.kind(nov, date(2027, 11, 2)), 'said no')   # Jade's mark: a day earlier
        self.assertEqual(conversion.kind(nov, date(2027, 11, 4)), 'said no')   # or later
        self.assertEqual(conversion.kind(date(2027, 11, 1), date(2027, 10, 31)), 'said no')  # across a month end

    def test_counts_by_original_date_with_rolling_week_and_total(self):
        self.write_log([
            ['ann@example.com', '1 A Road', '2027-11-01', 'sent'],
            ['bob@example.com', '2 B Road', '2027-11-01', 'sent'],
            ['cy@example.com', '3 C Road', '2027-11-03', 'sent'],
            ['gil@example.com', '4 D Road | 5 E Road', '2027-11-08 | 2027-11-09', 'sent'],
        ])
        self.write_export([
            ['14/05/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com'],   # moved: counted
            ['01/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com'],   # kept
            ['03/11/2027', '3 C Road', 'Cy Moe', '', 'cy@example.com'],     # kept
            ['08/05/2027', '4 D Road', 'Gil Hart', '', 'gil@example.com'],  # moved: counted
            ['09/11/2027', '5 E Road', 'Gil Hart', '', 'gil@example.com'],  # kept
        ])
        self.run_it()
        days = {r['original_due_date']: r for r in self.read(self.out / 'daily.csv')}
        self.assertEqual(len(days), 9)  # 1 to 9 November, every day
        self.assertEqual((days['2027-11-01']['emailed'], days['2027-11-01']['rescheduled'],
                          days['2027-11-01']['daily_pct']), ('2', '1', '50.0'))
        self.assertEqual(days['2027-11-02']['daily_pct'], '')          # nobody due that day
        self.assertEqual(days['2027-11-02']['week_pct'], '50.0')       # 1 of 2 in 26 Oct to 2 Nov
        self.assertEqual(days['2027-11-08']['week_pct'], '50.0')       # 1 Nov out; 3 and 8 Nov in: 1 of 2
        self.assertEqual(days['2027-11-09']['week_pct'], '33.3')       # 1 of 3
        self.assertEqual([days[d]['total_rescheduled'] for d in sorted(days)],
                         ['1', '1', '1', '1', '1', '1', '1', '2', '2'])

    def test_a_late_yes_lands_on_the_original_day(self):
        self.write_log([['ann@example.com', '1 A Road', '2027-11-01', 'sent'],
                        ['bob@example.com', '2 B Road', '2027-11-05', 'sent']])
        self.write_export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                           ['05/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com']])
        self.run_it()
        self.assertEqual(self.read(self.out / 'daily.csv')[0]['rescheduled'], '0')
        self.write_export([['20/05/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                           ['05/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com']])
        self.run_it()  # a later run, a later export: recounted from the start
        days = self.read(self.out / 'daily.csv')
        self.assertEqual((days[0]['rescheduled'], days[-1]['total_rescheduled']), ('1', '1'))

    def test_left_out_and_not_counted_are_listed(self):
        self.write_log([
            ['ann@example.com', '1 A Road', '2027-11-01', 'sent'],
            ['ann@example.com', '1 A Road', '2027-11-01', 'sent'],      # sent twice: counts once
            ['me@example.com', '9 Own Road', '', 'sent'],               # a test to one customer
            ['bad@example.com', '7 G Road', '2027-11-02', 'failed'],    # not sent
            ['old@example.com', '8 H Road', '2027-11-02', 'sent'],
            ['two@example.com', '6 F Road', '2027-11-03', 'sent'],
        ])
        self.write_export([
            ['07/10/2023', '1 a road', 'Ann Lee', '', 'ann@example.com'],     # moved into the past
            ['03/11/2027', '6 F Road', 'Old Owner', '', 'other@example.com'],
            ['03/05/2027', '6 F Road', 'New Owner', '', 'two@example.com'],    # the row with the email
        ])
        lines = self.run_it()
        props = {p['job_address']: p['kind'] for p in self.read(self.out / 'properties.csv')}
        self.assertEqual(props, {'1 A Road': 'other move', '8 H Road': 'not found', '6 F Road': 'rescheduled'})
        summary = (self.out / 'summary.txt').read_text(encoding='utf-8')
        self.assertIn('OTHER MOVE, not counted, for Phil to look at: 1', summary)
        self.assertIn('NOT FOUND, not counted, for Phil to look at: 1', summary)
        self.assertIn('no due date recorded (tests to one customer): 1', '\n'.join(lines))

    def test_chart_page_carries_counts_only(self):
        self.write_log([['ann@example.com', '1 A Road', '2027-11-01', 'sent']])
        self.write_export([['14/05/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.run_it()
        page = (self.console / 'conversion.html').read_text(encoding='utf-8')
        for private in ('ann@example.com', 'A Road', 'Ann Lee'):
            self.assertNotIn(private, page)
        self.assertNotIn('/*DATA*/null', page)
        blob = page.split('const DATA = ', 1)[1].split(';\nconst SERIES', 1)[0]
        data = json.loads(blob)
        self.assertEqual((data['emailed'], data['rescheduled'], data['days'][0]['daily_pct']), (1, 1, 100.0))
        daily = self.read(self.console / 'conversion-daily.csv')
        self.assertEqual(daily[0]['total_rescheduled'], '1')
        self.assertNotIn('email', daily[0])

    def test_stopgap_reads_a_date_the_bug_moved_as_the_earlier_one(self):
        self.write_log([['ann@example.com', '1 A Road', '2027-11-03', 'sent'],
                        ['bob@example.com', '2 B Road', '2027-11-04', 'sent']])
        self.write_export([['07/10/2023', '1 A Road', 'Ann Lee', '', 'ann@example.com'],   # the bug
                           ['10/05/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com']])  # a yes
        earlier = self.tmp / 'earlier.csv'
        with open(earlier, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            w.writerows([['03/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                         ['04/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com']])
        conversion.run(self.export, self.log, 'service-to-summer', self.out, self.console,
                       today=date(2027, 1, 10), earlier_export=earlier)
        props = {p['job_address']: (p['kind'], p['stopgap']) for p in self.read(self.out / 'properties.csv')}
        self.assertEqual(props, {'1 A Road': ('kept', 'yes'), '2 B Road': ('rescheduled', '')})

    def test_nothing_sent_yet_still_makes_a_page(self):
        self.write_export([['14/05/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.run_it()
        page = (self.console / 'conversion.html').read_text(encoding='utf-8')
        self.assertIn('"days": []', page)


if __name__ == '__main__':
    unittest.main()
