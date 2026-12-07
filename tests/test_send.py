"""Tests for send.py. A pretend mail server and made-up customers: nothing is sent."""
import csv
import json
import smtplib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import send  # noqa: E402

FROM = 'office@example.co.uk'


class FakeSMTP:
    """Stands in for smtplib.SMTP_SSL. Class attributes set each test's behaviour."""
    refuse = set()          # addresses refused one by one
    limit_after = None      # refuse everything after this many sends, as an hourly limit would
    password = 'pw'
    sent = []
    connections = 0

    def __init__(self, host, port, context=None, timeout=None):
        FakeSMTP.connections += 1

    def login(self, user, password):
        if password != FakeSMTP.password:
            raise smtplib.SMTPAuthenticationError(535, b'bad password')

    def send_message(self, msg):
        if FakeSMTP.limit_after is not None and len(FakeSMTP.sent) >= FakeSMTP.limit_after:
            raise smtplib.SMTPDataError(550, b'rate limit exceeded')
        if msg['To'] in FakeSMTP.refuse:
            raise smtplib.SMTPRecipientsRefused({msg['To']: (550, b'no such user')})
        FakeSMTP.sent.append(msg)

    def quit(self):
        pass

    def close(self):
        pass


class Send(unittest.TestCase):
    def setUp(self):
        FakeSMTP.refuse, FakeSMTP.limit_after, FakeSMTP.sent, FakeSMTP.connections = set(), None, [], 0
        self.tmp = Path(tempfile.mkdtemp())
        self.folder = self.tmp / 'prepared'
        self.folder.mkdir()
        msgs = [{'export_line': n, 'email': f'c{n}@example.com', 'customer': f'C {n}',
                 'job_addresses': [f'{n} Made Up Road'], 'due_dates': [f'2027-11-0{n}'],
                 'subject': f'Subject {n}', 'body': f'Dear C{n},\nBody.\n'} for n in (2, 3, 4)]
        self.write_folder(msgs)
        self.settings = self.tmp / 's.json'
        self.settings.write_text(json.dumps({'from_address': FROM, 'from_name': 'AHS',
                                             'smtp_host': 'h', 'smtp_port': 465,
                                             'keychain_service': 'k'}))
        self.log = self.tmp / 'log.csv'
        self.dates_log = self.tmp / 'dates-log.csv'
        self.sleeps = []

    def write_folder(self, msgs=None, **dates):
        if msgs is None:
            msgs = json.loads((self.folder / 'messages.json').read_text())['messages']
        data = {'template': 'tpl', 'due_from': '2027-11-01', 'due_to': '2027-11-07', 'only_email': False}
        data.update(dates)
        data = {k: v for k, v in data.items() if v is not None}
        (self.folder / 'messages.json').write_text(json.dumps({**data, 'messages': msgs}))

    def dates_rows(self):
        with open(self.dates_log, newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def run_send(self, *args, password='pw'):
        return send.main([str(self.folder), '--settings', str(self.settings), '--log', str(self.log),
                          '--dates-log', str(self.dates_log), *args],
                         smtp_factory=FakeSMTP, password_reader=lambda s, a: password,
                         sleep=self.sleeps.append)

    def log_rows(self):
        with open(self.log, newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def test_no_mode_sends_nothing(self):
        self.assertEqual(self.run_send(), 0)
        self.assertEqual(FakeSMTP.connections, 0)
        self.assertFalse(self.log.exists())

    def test_test_goes_to_the_office_only_and_is_not_logged(self):
        self.assertEqual(self.run_send('--test'), 0)
        self.assertEqual(len(FakeSMTP.sent), 1)
        self.assertEqual(FakeSMTP.sent[0]['To'], FROM)
        self.assertEqual(FakeSMTP.sent[0]['Subject'], '[TEST] Subject 2')
        self.assertIn('Dear C2,', FakeSMTP.sent[0].get_content())
        self.assertFalse(self.log.exists())

    def test_test_to_another_address_is_not_logged(self):
        self.assertEqual(self.run_send('--test', '--test-to', 'phil@example.com'), 0)
        self.assertEqual([m['To'] for m in FakeSMTP.sent], ['phil@example.com'])
        self.assertFalse(self.log.exists())
        self.assertFalse(self.dates_log.exists())

    def test_send_needs_the_right_expect(self):
        self.assertEqual(self.run_send('--send'), 1)
        self.assertEqual(self.run_send('--send', '--expect', '2'), 1)
        self.assertEqual(FakeSMTP.connections, 0)

    def test_send_all_then_nothing_twice(self):
        self.assertEqual(self.run_send('--send', '--expect', '3'), 0)
        self.assertEqual([m['To'] for m in FakeSMTP.sent], ['c2@example.com', 'c3@example.com', 'c4@example.com'])
        self.assertEqual(FakeSMTP.sent[0]['From'], f'AHS <{FROM}>')
        self.assertEqual(self.sleeps, [75, 75])
        self.assertEqual([r['result'] for r in self.log_rows()], ['sent'] * 3)
        self.assertEqual(self.run_send('--send', '--expect', '0'), 0)
        self.assertEqual(len(FakeSMTP.sent), 3)

    def test_refused_address_is_logged_and_the_rest_go(self):
        FakeSMTP.refuse = {'c3@example.com'}
        self.assertEqual(self.run_send('--send', '--expect', '3'), 1)
        self.assertEqual([(r['email'], r['result']) for r in self.log_rows()],
                         [('c2@example.com', 'sent'), ('c3@example.com', 'failed'), ('c4@example.com', 'sent')])
        FakeSMTP.refuse = set()
        self.assertEqual(self.run_send('--send', '--expect', '1'), 0)
        self.assertEqual([m['To'] for m in FakeSMTP.sent][-1], 'c3@example.com')

    def test_hourly_limit_stops_the_run(self):
        FakeSMTP.limit_after = 1
        self.assertEqual(self.run_send('--send', '--expect', '3'), 1)
        self.assertEqual([r['result'] for r in self.log_rows()], ['sent', 'failed'])
        FakeSMTP.limit_after = None
        self.assertEqual(self.run_send('--send', '--expect', '2'), 0)
        self.assertEqual(len(FakeSMTP.sent), 3)

    def test_refused_login_stops_before_anything(self):
        self.assertEqual(self.run_send('--send', '--expect', '3', password='wrong'), 1)
        self.assertEqual(FakeSMTP.sent, [])
        self.assertFalse(self.log.exists())
        self.assertFalse(self.dates_log.exists())

    def test_send_records_its_dates_once_per_run(self):
        self.assertEqual(self.run_send('--send', '--expect', '3'), 0)
        rows = self.dates_rows()
        self.assertEqual([(r['due_from'], r['due_to'], r['folder'], r['waiting']) for r in rows],
                         [('2027-11-01', '2027-11-07', 'prepared', '3')])

    def test_test_send_records_no_dates(self):
        self.assertEqual(self.run_send('--test'), 0)
        self.assertFalse(self.dates_log.exists())

    def test_more_than_a_week_is_refused(self):
        self.write_folder(due_to='2027-11-14')
        self.assertEqual(self.run_send('--send', '--expect', '3'), 1)
        self.assertEqual(FakeSMTP.sent, [])

    def test_folder_without_dates_is_refused(self):
        self.write_folder(due_from=None, due_to=None)
        self.assertEqual(self.run_send('--send', '--expect', '3'), 1)
        self.assertEqual(FakeSMTP.sent, [])

    def test_dates_sent_from_another_folder_are_refused(self):
        with open(self.dates_log, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(send.DATES_COLS)
            w.writerow(['2026-12-03T09:00:00', 'tpl', '2027-11-05', '2027-11-11', 'other-folder', '9'])
        self.assertEqual(self.run_send('--send', '--expect', '3'), 1)
        self.assertEqual(FakeSMTP.sent, [])

    def test_override_folder_may_send_dates_sent_before(self):
        self.write_folder(allow_overlap=True)
        with open(self.dates_log, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(send.DATES_COLS)
            w.writerow(['2026-12-03T09:00:00', 'tpl', '2027-11-05', '2027-11-11', 'other-folder', '9'])
        self.assertEqual(self.run_send('--send', '--expect', '3'), 0)
        self.assertEqual(len(FakeSMTP.sent), 3)

    def test_a_second_property_in_a_later_week_still_goes(self):
        msgs = [{'export_line': 2, 'email': 'gil@example.com', 'customer': 'Gil Hart',
                 'job_addresses': ['1 A Road', '2 B Road'], 'due_dates': ['2027-11-02', '2027-11-05'],
                 'subject': 'S', 'body': 'B'}]
        self.write_folder(msgs)
        self.assertEqual(self.run_send('--send', '--expect', '1'), 0)
        self.assertEqual(self.log_rows()[0]['job_addresses'], '1 A Road | 2 B Road')
        self.assertEqual(self.run_send(), 0)  # nothing waiting now
        later = self.tmp / 'later'
        later.mkdir()
        (later / 'messages.json').write_text(json.dumps({
            'template': 'tpl', 'due_from': '2028-02-21', 'due_to': '2028-02-27', 'only_email': False,
            'messages': [{**msgs[0], 'job_addresses': ['3 C Road'], 'due_dates': ['2028-02-22']}]}))
        self.folder = later
        self.assertEqual(self.run_send('--send', '--expect', '1'), 0)
        self.assertEqual(len(FakeSMTP.sent), 2)

    def test_log_keeps_each_propertys_due_date(self):
        self.assertEqual(self.run_send('--send', '--expect', '3'), 0)
        self.assertEqual([(r['job_addresses'], r['due_dates']) for r in self.log_rows()],
                         [('2 Made Up Road', '2027-11-02'), ('3 Made Up Road', '2027-11-03'),
                          ('4 Made Up Road', '2027-11-04')])

    def test_folder_without_due_dates_per_email_is_refused(self):
        msgs = json.loads((self.folder / 'messages.json').read_text())['messages']
        for m in msgs:
            del m['due_dates']
        self.write_folder(msgs)
        self.assertEqual(self.run_send('--send', '--expect', '3'), 1)
        self.assertEqual(FakeSMTP.sent, [])

    def test_log_with_old_columns_stops(self):
        self.log.write_text('time,template,email,subject,result,detail\n', encoding='utf-8')
        self.assertEqual(self.run_send('--send', '--expect', '3'), 1)
        self.assertEqual(FakeSMTP.sent, [])

    def test_rerun_of_the_same_folder_is_allowed(self):
        FakeSMTP.limit_after = 1
        self.assertEqual(self.run_send('--send', '--expect', '3'), 1)
        FakeSMTP.limit_after = None
        self.assertEqual(self.run_send('--send', '--expect', '2'), 0)
        self.assertEqual(len(FakeSMTP.sent), 3)
        self.assertEqual(len(self.dates_rows()), 2)


if __name__ == '__main__':
    unittest.main()
