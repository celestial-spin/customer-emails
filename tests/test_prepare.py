"""Tests for prepare.py. Made-up customers only: no real customer data here."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import prepare  # noqa: E402

HEADER = ['Gas Service Due Date', 'Job Address', 'Customer', 'Contact Number', 'Email Address']
TEMPLATE = ('Subject: Move it to {{new_month}}?\n\nDear {{first_name}},\n'
            'Due {{due_month}}; {{new_month_name}} instead. Ring {{office_phone}}.\n')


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
                            ('Acme Lettings Ltd', 'firm'), ('Smith', '1 words'),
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
                             '--due-to', '2027-11-14', '--template', str(self.template),
                             '--out', str(self.tmp / out), '--settings', str(self.settings),
                             *extra])

    def read(self, name, out='out'):
        with open(self.tmp / out / name, newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def test_groups_and_reasons(self):
        export = self.export([
            ['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com'],       # ready, first day
            ['14/11/2027', '2 B Road', 'bob ray', '', 'bob@example.com'],       # ready, last day
            ['15/11/2027', '3 C Road', 'Cy Doe', '', 'cy@example.com'],         # outside range
            ['31/10/2027', '4 D Road', 'Di Fox', '', 'di@example.com'],         # outside range
            ['05/11/2027', '5 E Road', 'Mr Gee', '', 'gee@example.com'],        # title
            ['06/11/2027', '6 F Road', 'Hal Ivy', '', ''],                      # no email
            ['07/11/2027', '7 G Road', 'Jo Kay', '', 'land@example.com'],       # same email twice
            ['08/11/2027', '8 H Road', 'Jo Kay', '', 'LAND@example.com'],
            ['09/11/2027', '9 I Road', 'Lu May', '', 'not-an-email'],           # bad email
            ['2027-11-09', '10 J Road', 'Mo Ned', '', 'mo@example.com'],        # unreadable date
        ])
        self.assertEqual(self.run_main(export), 0)
        ready = self.read('send-list.csv')
        self.assertEqual([r['email'] for r in ready], ['ann@example.com', 'bob@example.com'])
        self.assertEqual(ready[1]['first_name'], 'Bob')
        self.assertEqual(ready[0]['new_month'], 'May 2027')
        self.assertEqual(ready[0]['subject'], 'Move it to May 2027?')
        reasons = {c['export_line']: c['reason'] for c in self.read('check.csv')}
        self.assertIn('title', reasons['6'])
        self.assertEqual(reasons['7'], 'no email address')
        self.assertIn('same email on 2', reasons['8'])
        self.assertIn('same email on 2', reasons['9'])
        self.assertIn('unreadable', reasons['10'])
        self.assertEqual(reasons['11'], 'due date unreadable')
        self.assertEqual(len(reasons), 6)
        previews = (self.tmp / 'out' / 'previews.txt').read_text(encoding='utf-8')
        self.assertIn('Dear Ann,', previews)
        self.assertIn('Due November 2027; May instead. Ring OFFICE.', previews)
        self.assertNotIn('{{', previews)
        import json
        msgs = json.loads((self.tmp / 'out' / 'messages.json').read_text(encoding='utf-8'))
        self.assertEqual(msgs['template'], 't')
        self.assertEqual([m['email'] for m in msgs['messages']], ['ann@example.com', 'bob@example.com'])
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

    def test_missing_setting_stops(self):
        export = self.export([['01/11/2027', '1 A Road', 'Ann Lee', '', 'ann@example.com']])
        self.settings.write_text('{}', encoding='utf-8')
        self.assertEqual(self.run_main(export), 1)


if __name__ == '__main__':
    unittest.main()
