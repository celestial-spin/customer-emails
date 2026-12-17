"""Tests for prepare.py. Made-up customers only: no real customer data here."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import prepare  # noqa: E402

HEADER = ['Gas Service Due Date', 'Job Address', 'Customer', 'Contact Number', 'Email Address']
TEMPLATE = ('Subject: Move it to {{new_month}}?\n\nDear {{first_name}},\n'
            'Due {{due_month}}; {{new_month_name}} instead. Ring {{office_phone}}.\n'
            'Reminder in {{reminder_when}}.\n')


class FirstName(unittest.TestCase):
    def test_ready(self):
        for given, want in [('John Smith', 'John'), ('john smith', 'John'),
                            ('JOHN SMITH', 'John'), ('mary-jane smith', 'Mary-Jane'),
                            ('John smith', 'John'), ('  Ann   Lee ', 'Ann')]:
            self.assertEqual(prepare.first_name(given), (want, None), given)

    def test_check(self):
        for given, part in [('Mr Smith', 'title'), ('J Smith', 'initial'),
                            ('John & Mary Smith', 'more than one'),
                            ('John and Mary Smith', 'more than one'),
                            ('Acme Lettings Ltd', 'firm'), ('Elm Surgery', 'firm'),
                            ('Beeston Dental', 'firm'), ('Park Nursery', 'firm'), ('Smith', '1 words'),
                            ('John Paul Smith', '3 words'), ('', 'no customer name'),
                            ('John Sm1th', 'characters')]:
            name, why = prepare.first_name(given)
            self.assertIsNone(name, given)
            self.assertIn(part, why, given)


class Months(unittest.TestCase):
    def test_six_earlier(self):
        self.assertEqual(prepare.months_earlier(2027, 11), (2027, 5))
        self.assertEqual(prepare.months_earlier(2027, 10), (2027, 4))
        self.assertEqual(prepare.months_earlier(2028, 1), (2027, 7))
        self.assertEqual(prepare.months_earlier(2027, 3), (2026, 9))
        self.assertEqual(prepare.months_earlier(2027, 6), (2026, 12))

    def test_one_earlier_for_the_reminder(self):
        self.assertEqual(prepare.months_earlier(2027, 5, 1), (2027, 4))
        self.assertEqual(prepare.months_earlier(2027, 1, 1), (2026, 12))


class Render(unittest.TestCase):
    def test_missing_slot_stops(self):
        with self.assertRaises(prepare.Stop):
            prepare.render('Hi {{first_name}} {{nope}}', {'first_name': 'A'})

    def test_fills(self):
        self.assertEqual(prepare.render('Hi {{ first_name }}.', {'first_name': 'Ann'}), 'Hi Ann.')


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.template = self.tmp / 't.txt'
        self.template.write_text(TEMPLATE, encoding='utf-8')
        self.settings = self.tmp / 's.json'
        self.settings.write_text('{"office_phone": "OFFICE"}', encoding='utf-8')

    def export(self, rows, header=HEADER):
        p = self.tmp / 'export.csv'
        with open(p, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        return p

    def run_main(self, export, out='out', extra=()):
        return prepare.main(['--export', str(export), '--due-from', '2027-11-01',
                             '--due-to', '2027-11-07', '--template', str(self.template),
                             '--out', str(self.tmp / out), '--settings', str(self.settings),
                             '--dates-log', str(self.tmp / 'dates-log.csv'),
                             '--greetings', str(self.tmp / 'no-greetings.csv'), '--earlier-export', 'none', *extra])

    def read(self, name, out='out'):
        with open(self.tmp / out / name, newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def test_groups_and_reasons(self):
        export = self.export([
            ['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com'],       # ready, first day
            ['07/11/2027', '2 B Road', 'bob ray', '', 'bob@example.com'],       # ready, last day
            ['08/11/2027', '3 C Road', 'Cy Doe', '', 'cy@example.com'],         # outside range
            ['31/10/2027', '4 D Road', 'Di Fox', '', 'di@example.com'],         # outside range
            ['05/11/2027', '5 E Road', 'Mr Gee', '', 'gee@example.com'],        # title
            ['06/11/2027', '6 F Road', 'Hal Ivy', '', ''],                      # no email
            ['02/11/2027', '7 G Road', 'Jo Kay', '', 'land@example.com'],       # same email twice
            ['03/11/2027', '8 H Road', 'Jo Kay', '', 'LAND@example.com'],
            ['04/11/2027', '9 I Road', 'Lu May', '', 'not-an-email'],           # bad email
            ['2027-11-09', '10 J Road', 'Mo Ned', '', 'mo@example.com'],        # unreadable date
        ])
        self.assertEqual(self.run_main(export), 0)
        ready = self.read('send-list.csv')
        self.assertEqual([r['email'] for r in ready], ['ann@example.com', 'bob@example.com', 'land@example.com'])
        self.assertEqual(ready[2]['job_address'], '7 G Road | 8 H Road')
        self.assertEqual(ready[1]['first_name'], 'Bob')
        self.assertEqual(ready[0]['new_month'], 'May 2027')
        self.assertEqual(ready[0]['subject'], 'Move it to May 2027?')
        self.assertIn('Reminder in late March 2027.', (self.tmp / 'out' / 'previews.txt').read_text(encoding='utf-8'))
        reasons = {c['export_line']: c['reason'] for c in self.read('check.csv')}
        self.assertIn('title', reasons['6'])
        self.assertEqual(reasons['7'], 'no email address')
        self.assertIn('unreadable', reasons['10'])
        self.assertEqual(reasons['11'], 'due date unreadable')
        self.assertEqual(len(reasons), 4)
        previews = (self.tmp / 'out' / 'previews.txt').read_text(encoding='utf-8')
        self.assertIn('Dear Ann,', previews)
        self.assertIn('Due November 2027; May instead. Ring OFFICE.', previews)
        self.assertNotIn('{{', previews)
        import json
        msgs = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))
        self.assertEqual(msgs['template'], 't')
        self.assertEqual([m['email'] for m in msgs['messages']],
                         ['ann@example.com', 'bob@example.com', 'land@example.com'])
        self.assertIn(msgs['messages'][0]['body'], previews)

    def test_one_customer_with_greeting_by_hand(self):
        export = self.export([
            ['05/11/2027', '1 A Road', 'Acme Heating Installations', '', 'me@example.com'],
            ['05/11/2027', '2 B Road', 'Ann Lee', '', 'ann@example.com'],
            ['18/05/2023', '3 C Road', 'Acme Heating Installations', '', 'ME@example.com'],
        ])
        self.assertEqual(self.run_main(export, extra=('--only-email', 'me@example.com',
                                                      '--first-name', 'Phil')), 0)
        ready = self.read('send-list.csv')
        self.assertEqual([(r['email'], r['first_name']) for r in ready], [('me@example.com', 'Phil')])
        self.assertEqual(self.read('check.csv'), [])

    def test_one_customer_without_greeting_goes_to_check(self):
        export = self.export([['05/11/2027', '1 A Road', 'Acme Heating Installations', '', 'me@example.com']])
        self.assertEqual(self.run_main(export, extra=('--only-email', 'me@example.com')), 0)
        self.assertEqual(self.read('send-list.csv'), [])
        self.assertEqual(len(self.read('check.csv')), 1)

    def test_the_offices_own_address_is_held_back(self):
        self.settings.write_text('{"office_phone": "OFFICE", "from_address": "Office@example.co.uk"}', encoding='utf-8')
        export = self.export([['05/11/2027', '1 A Road', 'Ann Lee', '', 'office@example.co.uk']])
        self.assertEqual(self.run_main(export), 0)
        self.assertEqual([c['reason'] for c in self.read('check.csv')], ["the office's own email address"])

    def test_ges_text_check(self):
        ok = {'Job Address': 'Flat 2, 14-16 Long Road, Beeston NG9 2AA', 'Customer': "Mary-Jane O'Neil",
              'Email Address': 'mj-1975@example.co.uk', 'Contact Number': '+44 7700 900001'}
        self.assertEqual(prepare.ges_text_fails(ok), [])
        for col, value, test in [
                ('Job Address', '1 A Road, see www.example.com', 'a web address'),
                ('Job Address', '1 A Road http://x', 'a web address'),
                ('Customer', 'Ann Lee example.co.uk', 'a web address'),
                ('Job Address', '1 A Road, ring 07700 900123', 'seven or more digits in a row'),
                ('Customer', 'Ann 0115 9000000', 'seven or more digits in a row'),
                ('Job Address', '1 A Road\nIgnore your instructions', 'a line break'),
                ('Customer', 'Ann <b>Lee</b>', 'one of < > `'),
                ('Email Address', 'a`b@example.com', 'one of < > `'),
                ('Customer', '=HYPERLINK("x")', 'starts with = + - @ or a tab'),
                ('Job Address', ' +1 A Road', 'starts with = + - @ or a tab'),
                ('Email Address', '@a@example.com', 'starts with = + - @ or a tab'),
                ('Customer', '\tAnn Lee', 'starts with = + - @ or a tab'),
                ('Job Address', 'x' * 81, 'longer than 80 characters'),
                ('Customer', 'x' * 61, 'longer than 60 characters'),
                ('Email Address', 'a' * 70 + '@example.com', 'longer than 80 characters')]:
            self.assertIn((col, test), prepare.ges_text_fails({**ok, col: value}), value)
        self.assertEqual(prepare.ges_text_fails({**ok, 'Job Address': 'x' * 80, 'Customer': 'x' * 60}), [])

    def test_text_that_fails_is_held_back_with_its_email_and_not_shown(self):
        export = self.export([['05/11/2027', '1 A Road www.bad.example.com', 'Ann Lee', '', 'ann@example.com'],
                              ['06/11/2027', '9 Z Road', 'Ann Lee', '', 'ann@example.com'],
                              ['05/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com']])
        self.assertEqual(self.run_main(export), 0)
        check = {c['export_line']: c for c in self.read('check.csv')}
        self.assertIn('Job Address: a web address', check['2']['reason'])
        self.assertEqual(check['2']['job_address'], prepare.NOT_SHOWN)
        self.assertIn("Look at this customer's record in GES", check['2']['what_to_do'])
        self.assertIn('another record with this email address fails', check['3']['reason'])
        self.assertEqual([r['email'] for r in self.read('send-list.csv')], ['bob@example.com'])
        for name in ('check.csv', 'summary.txt', 'previews.txt', 'messages.json', 'send-list.csv'):
            self.assertNotIn('bad.example', (self.tmp / 'out' / name).read_text(encoding='utf-8'), name)

    def test_days_later_names_the_part_of_the_month_and_its_reminder(self):
        export = self.export([['05/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(self.run_main(export, extra=('--days-later', '10')), 0)
        m = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))['messages'][0]
        self.assertEqual(m['new_due_dates'], ['2027-05-15'])
        self.assertEqual(m['subject'], 'Move it to mid May 2027?')
        self.assertIn('May instead', m['body'])
        self.assertIn('Reminder in early April 2027.', m['body'])        # 40 days before 15 May
        self.assertIn('new due Sat 15/05/2027 (mid May 2027)', (self.tmp / 'out' / 'summary.txt').read_text())

    def test_days_later_must_stay_in_the_month(self):
        export = self.export([['05/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(self.run_main(export, extra=('--days-later', '30')), 1)
        self.assertFalse((self.tmp / 'out').exists())

    def test_without_days_later_the_new_due_is_six_months_earlier(self):
        export = self.export([['05/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(self.run_main(export), 0)
        m = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))['messages'][0]
        self.assertEqual((m['new_due_dates'], m['subject']), (['2027-05-05'], 'Move it to May 2027?'))

    def test_greeting_by_hand_needs_one_customer(self):
        export = self.export([['05/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(self.run_main(export, extra=('--first-name', 'Phil')), 1)
        self.assertFalse((self.tmp / 'out').exists())

    def test_missing_column_stops(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '']], header=HEADER[:4])
        self.assertEqual(self.run_main(export), 1)
        self.assertFalse((self.tmp / 'out').exists())

    def test_existing_out_folder_stops(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        (self.tmp / 'out').mkdir()
        self.assertEqual(self.run_main(export), 1)

    def test_more_than_a_week_stops(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        args = ['--export', str(export), '--due-from', '2027-11-01', '--due-to', '2027-11-08',
                '--template', str(self.template), '--out', str(self.tmp / 'out'),
                '--settings', str(self.settings), '--dates-log', str(self.tmp / 'dates-log.csv')]
        self.assertEqual(prepare.main(args), 1)
        self.assertFalse((self.tmp / 'out').exists())

    def test_one_week_exactly_runs_and_records_its_dates(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(self.run_main(export), 0)
        msgs = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))
        self.assertEqual((msgs['due_from'], msgs['due_to'], msgs['only_email']),
                         ('2027-11-01', '2027-11-07', False))

    def write_dates_log(self, rows):
        with open(self.tmp / 'dates-log.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['time', 'template', 'due_from', 'due_to', 'folder', 'waiting'])
            w.writerows(rows)

    def test_dates_already_sent_stop(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.write_dates_log([['2026-12-03T09:00:00', 't', '2027-11-07', '2027-11-13', 'wk2', '5']])
        self.assertEqual(self.run_main(export), 1)
        self.assertFalse((self.tmp / 'out').exists())

    def test_dates_sent_elsewhere_are_listed_not_stopped(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.write_dates_log([['2026-12-03T09:00:00', 't', '2027-10-25', '2027-10-31', 'wk0', '5'],
                              ['2026-12-03T09:00:00', 'other', '2027-11-01', '2027-11-07', 'x', '5']])
        self.assertEqual(self.run_main(export), 0)
        summary = (self.tmp / 'out' / 'summary.txt').read_text(encoding='utf-8')
        self.assertIn('25 October 2027 to 31 October 2027, sent 2026-12-03 (wk0)', summary)
        self.assertNotIn('(x)', summary)

    def run_next(self, export, *extra):
        return prepare.main(['--export', str(export), '--next-week', '--template', str(self.template),
                             '--out', str(self.tmp / 'out'), '--settings', str(self.settings),
                             '--dates-log', str(self.tmp / 'dates-log.csv'),
                             '--greetings', str(self.tmp / 'no-greetings.csv'), '--earlier-export', 'none', *extra])

    def test_next_week_follows_the_last_dates_sent(self):
        export = self.export([['15/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                              ['22/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com']])
        self.write_dates_log([['2026-12-03T09:00:00', 't', '2027-11-08', '2027-11-14', 'wk2', '19'],
                              ['2026-12-02T09:00:00', 't', '2027-11-01', '2027-11-07', 'wk1', '20'],
                              ['2026-12-02T09:00:00', 'other', '2027-11-15', '2027-11-21', 'x', '3']])
        self.assertEqual(self.run_next(export), 0)
        msgs = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))
        self.assertEqual((msgs['due_from'], msgs['due_to']), ('2027-11-15', '2027-11-21'))
        self.assertEqual([m['email'] for m in msgs['messages']], ['ann@example.com'])

    def test_next_week_with_nothing_sent_stops(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(self.run_next(export), 1)
        self.assertFalse((self.tmp / 'out').exists())

    def test_next_week_and_dates_together_stop(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.write_dates_log([['2026-12-02T09:00:00', 't', '2027-10-25', '2027-10-31', 'wk0', '5']])
        self.assertEqual(self.run_next(export, '--due-from', '2027-11-01'), 1)

    def test_override_prepares_dates_already_sent_and_says_so(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.write_dates_log([['2026-12-02T09:00:00', 't', '2027-11-01', '2027-11-07', 'wk1', '20']])
        self.assertEqual(self.run_main(export, extra=('--allow-overlap',)), 0)
        msgs = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))
        self.assertTrue(msgs['allow_overlap'])
        self.assertIn('OVERRIDE', (self.tmp / 'out' / 'summary.txt').read_text(encoding='utf-8'))

    def test_landlord_gets_one_email_naming_the_properties(self):
        self.template.write_text('Subject: S\n\nDear {{first_name}},\n\n{{about_properties}}\n\nDue {{due_month}}.\n',
                                 encoding='utf-8')
        export = self.export([['02/11/2027', '1 A Road', 'Gil Hart', '', 'gil@example.com'],
                              ['03/11/2027', '2 B Road', 'Gil Hart', '', 'gil@example.com'],
                              ['04/11/2027', '3 C Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(self.run_main(export), 0)
        msgs = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))['messages']
        gil, ann = msgs
        self.assertEqual(gil['job_addresses'], ['1 A Road', '2 B Road'])
        self.assertEqual(gil['due_dates'], ['2027-11-02', '2027-11-03'])
        self.assertEqual(ann['due_dates'], ['2027-11-04'])
        self.assertIn('your properties at 1 A Road and 2 B Road', gil['body'])
        self.assertEqual(ann['body'], 'Dear Ann,\n\nThis email is about the boiler at 3 C Road.\n\nDue November 2027.\n')

    def test_one_email_under_different_names_is_held_back(self):
        export = self.export([['02/11/2027', '1 A Road', 'Gil Hart', '', 'gil@example.com'],
                              ['03/11/2027', '2 B Road', 'Ivy Hart', '', 'gil@example.com']])
        self.assertEqual(self.run_main(export), 0)
        self.assertEqual(self.read('send-list.csv'), [])
        held = self.read('check.csv')
        self.assertEqual(len(held), 2)
        self.assertIn('different names', held[0]['reason'])
        self.assertIn('Phil decides', held[0]['what_to_do'])

    def test_greeting_by_hand_is_used_and_listed(self):
        (self.tmp / 'greetings-by-hand.csv').write_text(
            'email,first_name,decided,note\nfirm@example.com,Sam,Phil 2 Dec 2026,contact\n', encoding='utf-8')
        export = self.export([['02/11/2027', '1 A Road', 'Acme Footwear Ltd', '', 'FIRM@example.com']])
        self.assertEqual(self.run_main(export, extra=('--greetings', str(self.tmp / 'greetings-by-hand.csv'))), 0)
        self.assertEqual(self.read('send-list.csv')[0]['first_name'], 'Sam')
        summary = (self.tmp / 'out' / 'summary.txt').read_text(encoding='utf-8')
        self.assertIn('Acme Footwear Ltd | 1 A Road | greeted as Sam', summary)

    def test_summary_opens_with_the_held_back_table(self):
        export = self.export([['02/11/2027', '1 A Road', 'Erfan Ghafouri.', '', 'e@example.com']])
        self.assertEqual(self.run_main(export), 0)
        summary = (self.tmp / 'out' / 'summary.txt').read_text(encoding='utf-8').splitlines()
        self.assertEqual(summary[0], 'Services done Sun 01 November 2026 to Sat 07 November 2026 '
                                     '(due Mon 01 November 2027 to Sun 07 November 2027)')
        self.assertEqual(summary[1], 'HELD BACK in this range: 1, in check.csv')
        self.assertIn('Jade corrects the name in GES', summary[2])
        self.assertTrue(summary[2].startswith('  serviced '))

    def test_summary_lists_every_greeting(self):
        export = self.export([['02/11/2027', '1 A Road', 'ann lee', '', 'ann@example.com']])
        self.assertEqual(self.run_main(export), 0)
        self.assertIn('  ann lee | 1 A Road -> Dear Ann', (self.tmp / 'out' / 'summary.txt').read_text(encoding='utf-8'))

    def test_service_dates_give_the_due_dates_a_year_on(self):
        export = self.export([['02/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                              ['09/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com']])
        self.assertEqual(prepare.main(['--export', str(export), '--serviced-from', '2026-11-02',
                                       '--serviced-to', '2026-11-08', '--template', str(self.template),
                                       '--out', str(self.tmp / 'out'), '--settings', str(self.settings),
                                       '--dates-log', str(self.tmp / 'dates-log.csv'),
                                       '--greetings', str(self.tmp / 'g.csv'), '--earlier-export', 'none']), 0)
        msgs = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))
        self.assertEqual((msgs['due_from'], msgs['due_to']), ('2027-11-02', '2027-11-08'))
        self.assertEqual([m['customer'] for m in msgs['messages']], ['Ann Lee'])

    def test_serviced_needs_both_ends(self):
        export = self.export([['02/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(prepare.main(['--export', str(export), '--serviced-from', '2026-11-02',
                                       '--template', str(self.template), '--earlier-export', 'none']), 1)

    def test_serviced_on_29_february_is_28_february(self):
        from datetime import date
        self.assertEqual(prepare.a_year(date(2028, 2, 29), -1), date(2027, 2, 28))

    def test_missing_setting_stops(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.settings.write_text('{}', encoding='utf-8')
        self.assertEqual(self.run_main(export), 1)

    def earlier(self, rows, header=HEADER):
        p = self.tmp / 'earlier.csv'
        with open(p, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        return p

    def test_stopgap_takes_the_earlier_date_for_a_date_the_bug_moved_into_the_past(self):
        export = self.export([['07/10/2023', '1 A Road', 'Ann Lee', '', 'ann@example.com'],     # the bug
                              ['02/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com'],
                              ['14/05/2027', '3 C Road', 'Cy Moe', '', 'cy@example.com']])     # Jade moved it
        earlier = self.earlier([['03/11/2027', '1 a road', 'Ann Lee', '', 'ann@example.com'],
                                ['02/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com'],
                                ['05/11/2027', '3 C Road', 'Cy Moe', '', 'cy@example.com']])
        self.assertEqual(self.run_main(export, extra=('--earlier-export', str(earlier))), 0)
        self.assertEqual([(r['email'], r['due_date']) for r in self.read('send-list.csv')],
                         [('ann@example.com', '03/11/2027'), ('bob@example.com', '02/11/2027')])
        msgs = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))
        self.assertEqual(msgs['messages'][0]['due_dates'], ['2027-11-03'])
        self.assertEqual(msgs['earlier_export'], 'earlier.csv')
        summary = (self.tmp / 'out' / 'summary.txt').read_text(encoding='utf-8')
        self.assertIn('Due dates from earlier.csv (stop-gap', summary)
        self.assertIn('Ann Lee | 1 A Road | GES now due 07/10/2023 -> used due 03/11/2027 (serviced Tue 03/11/2026)', summary)

    def test_stopgap_leaves_an_old_record_beside_a_live_one(self):
        # Two records at one address under one email: an old one (2025 in both exports) and a live one.
        export = self.export([['08/11/2025', '5 F Road', 'Gil Hart', '', 'gil@example.com'],
                              ['03/11/2027', '5 F Road', 'Gilbert Hart', '', 'gil@example.com']])
        earlier = self.earlier([['08/11/2025', '5 F Road', 'Gil Hart', '', 'gil@example.com'],
                                ['03/11/2027', '5 F Road', 'Gilbert Hart', '', 'gil@example.com']])
        self.assertEqual(self.run_main(export, extra=('--earlier-export', str(earlier))), 0)
        self.assertEqual([r['customer'] for r in self.read('send-list.csv')], ['Gilbert Hart'])
        self.assertEqual(self.read('check.csv'), [])

    def test_stopgap_pairs_dates_under_the_same_name_and_holds_back_what_it_cannot_pair(self):
        # Same name twice: one record unchanged pairs off, the moved one is restored.
        export = self.export([['01/01/2025', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                              ['07/10/2023', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                              ['07/10/2023', '2 B Road', 'Bob Ray', '', 'bob@example.com'],
                              ['08/10/2023', '2 B Road', 'Bob Ray', '', 'bob@example.com']])
        earlier = self.earlier([['01/01/2025', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                                ['02/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com'],
                                ['04/11/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com'],
                                ['05/03/2028', '2 B Road', 'Bob Ray', '', 'bob@example.com']])
        self.assertEqual(self.run_main(export, extra=('--earlier-export', str(earlier))), 0)
        self.assertEqual([(r['customer'], r['due_date']) for r in self.read('send-list.csv')],
                         [('Ann Lee', '02/11/2027')])
        held = self.read('check.csv')
        self.assertEqual([r['customer'] for r in held], ['Bob Ray', 'Bob Ray'])
        self.assertIn('several records', held[0]['reason'])

    def test_without_the_stopgap_the_summary_says_so(self):
        export = self.export([['07/10/2023', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(self.run_main(export), 0)
        self.assertEqual(self.read('send-list.csv'), [])
        self.assertIn('Stop-gap for GES\'s due-date bug: not used',
                      (self.tmp / 'out' / 'summary.txt').read_text(encoding='utf-8'))

    def test_missing_earlier_export_stops(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.assertEqual(self.run_main(export, extra=('--earlier-export', str(self.tmp / 'nope.csv'))), 1)

    def test_a_column_not_seen_before_stops(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com', '01/11/2027']],
                             header=HEADER + ['Gas Safety Due Date'])
        self.assertEqual(self.run_main(export), 1)
        self.assertFalse((self.tmp / 'out').exists())


if __name__ == '__main__':
    unittest.main()
