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
                 'subject': f'Subject {n}', 'body': f'Dear C{n},\nBody.\n'} for n in (2, 3, 4)]
        (self.folder / 'messages.json').write_text(json.dumps({'template': 'tpl', 'messages': msgs}))
        self.settings = self.tmp / 's.json'
        self.settings.write_text(json.dumps({'from_address': FROM, 'from_name': 'AHS',
                                             'smtp_host': 'h', 'smtp_port': 465,
                                             'keychain_service': 'k'}))
        self.log = self.tmp / 'log.csv'
        self.sleeps = []

    def run_send(self, *args, password='pw'):
        return send.main([str(self.folder), '--settings', str(self.settings), '--log', str(self.log), *args],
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


if __name__ == '__main__':
    unittest.main()
