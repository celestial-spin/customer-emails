"""Tests for respond.py. Made-up customers and a made-up mailbox; nothing reaches Zoho or the Keychain."""
import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import respond  # noqa: E402
import send  # noqa: E402
from test_replies import FakeMailbox  # noqa: E402

SUBJECT = 'Your next boiler service: could we move it to May 2027?'


def reply(sender, msg_id, body='Yes please'):
    m = EmailMessage()
    m['From'], m['Subject'], m['Date'] = sender, 'Re: ' + SUBJECT, 'Sun, 06 Dec 2026 15:00:00 +0000'
    m['Message-ID'] = msg_id
    m.set_content(body)
    return m.as_bytes()


class FakeSMTP:
    sent = []

    def __init__(self, *a, **k):
        pass

    def login(self, *a):
        pass

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)

    def quit(self):
        pass

    def close(self):
        pass


class Respond(unittest.TestCase):
    def setUp(self):
        FakeSMTP.sent = []
        self.tmp = Path(tempfile.mkdtemp())
        self.log = self.tmp / 'sent-log.csv'
        self.responses = self.tmp / 'responses-log.csv'
        self.settings = self.tmp / 'settings.json'
        self.settings.write_text(json.dumps({
            'office_phone': '0115 000 0000', 'from_address': 'office@example.co.uk', 'from_name': 'AHS',
            'smtp_host': 'smtp.example', 'smtp_port': 465, 'keychain_service': 'test'}), encoding='utf-8')
        folder = self.tmp / 'out' / 'trial'
        folder.mkdir(parents=True)
        (folder / 'messages.json').write_text(json.dumps({'messages': [
            {'email': 'made.up.ann@gmail.com', 'body': 'Dear Ann,\n\nText'},
            {'email': 'bob@example.com', 'body': 'Dear Bob,\n\nText'}]}), encoding='utf-8')
        with open(self.log, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(send.LOG_COLS)
            w.writerow(['2026-12-06T10:47:00', 'service-to-summer', 'made.up.ann@gmail.com', '1 A Road NG1 1AA',
                        '2027-11-02', SUBJECT, 'sent', ''])
            w.writerow(['2026-12-06T10:48:00', 'service-to-summer', 'bob@example.com', '2 B Road',
                        '2027-11-30', SUBJECT, 'sent', ''])
        self.box = FakeMailbox({'INBOX': [reply('Ann <madeupann@googlemail.com>', '<r1@mail.example>')]})

    def run_it(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = respond.main(['--log', str(self.log), '--responses-log', str(self.responses),
                                 '--out-root', str(self.tmp / 'out'), '--settings', str(self.settings), *args],
                                smtp_factory=FakeSMTP, imap_factory=lambda s, p: self.box,
                                password_reader=lambda s, a: 'pw', now=lambda: datetime(2026, 12, 7, 9, 0))
        return code, out.getvalue(), err.getvalue()

    def test_dates(self):
        self.assertEqual(respond.reminder_when(date(2027, 5, 2)), 'late March 2027')    # 40 days from March: 23 March
        self.assertEqual(respond.reminder_when(date(2027, 5, 31)), 'late April 2027')   # 21 April
        self.assertEqual(respond.reminder_when(date(2027, 4, 1)), 'early February 2027')  # 50 days: 10 Feb, before March
        self.assertEqual(respond.reminder_when(date(2027, 4, 15)), 'late February 2027')  # 50 days: 24 Feb, before March
        self.assertEqual(respond.six_months_earlier(date(2027, 8, 31)), date(2027, 2, 28))
        self.assertEqual(respond.six_months_earlier(date(2027, 11, 2)), date(2027, 5, 2))
        self.assertEqual(respond.long_date(date(2027, 5, 12)), 'Wednesday 12 May 2027')

    def test_reminder_shown_not_sent(self):
        code, out, _ = self.run_it('--address', '1 a road', '--reminder')
        self.assertEqual(code, 0)
        self.assertIn('Dear Ann,', out)
        self.assertIn('to May 2027', out)
        self.assertIn('reminder from us in late March 2027', out)
        self.assertIn('1 A Road NG1 1AA', out)
        self.assertEqual(FakeSMTP.sent, [])
        self.assertFalse(self.responses.exists())

    def test_sent_as_a_reply_to_the_address_they_replied_from_and_not_twice(self):
        code, out, _ = self.run_it('--address', '1 A Road', '--reminder', '--send')
        self.assertEqual(code, 0)
        msg = FakeSMTP.sent[0]
        self.assertEqual(msg['To'], 'madeupann@googlemail.com')
        self.assertEqual(msg['In-Reply-To'], '<r1@mail.example>')
        self.assertEqual(msg['Subject'], 'Re: ' + SUBJECT)
        with open(self.responses, newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual((rows[0]['kind'], rows[0]['result']), ('reminder', 'sent'))
        code, _, err = self.run_it('--address', '1 A Road', '--reminder', '--send')
        self.assertEqual(code, 1)
        self.assertIn('already sent', err)
        self.assertEqual(self.run_it('--address', '1 A Road', '--reminder', '--send', '--again')[0], 0)
        self.assertEqual(len(FakeSMTP.sent), 2)

    def test_no_reply_found_goes_to_the_address_emailed(self):
        code, out, _ = self.run_it('--email', 'bob@example.com', '--booked', '2027-05-28', '--time', 'in the morning',
                                   '--send')
        self.assertEqual(code, 0)
        msg = FakeSMTP.sent[0]
        self.assertEqual(msg['To'], 'bob@example.com')
        self.assertIsNone(msg['In-Reply-To'])
        self.assertIn('for Friday 28 May 2027, in the morning.', msg.get_content())
        self.assertIn('a new email, not a reply', out)

    def test_not_available_asks_them_to_ring(self):
        _, out, _ = self.run_it('--address', '2 B Road', '--not-available', 'Friday 28 May')
        self.assertIn('we cannot do Friday 28 May', out)
        self.assertIn('Please ring the office on 0115 000 0000 to choose another date in May.', out)
        self.assertNotIn('reply', out.split('Friday 28 May', 1)[1].split('Kind regards')[0])

    def test_test_goes_to_the_office_only_and_is_not_recorded(self):
        code, out, _ = self.run_it('--address', '1 A Road', '--reminder', '--test')
        self.assertEqual(code, 0)
        msg = FakeSMTP.sent[0]
        self.assertEqual(msg['To'], 'office@example.co.uk')
        self.assertTrue(msg['Subject'].startswith('[TEST] Re: '))
        self.assertFalse(self.responses.exists())

    def test_the_new_due_date_the_first_email_gave_is_used(self):
        path = self.tmp / 'out' / 'trial' / 'messages.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        data['messages'][1].update({'job_addresses': ['2 B Road'], 'new_due_dates': ['2027-05-12']})
        path.write_text(json.dumps(data), encoding='utf-8')
        _, out, _ = self.run_it('--address', '2 B Road', '--reminder')
        self.assertIn('early April 2027', out)  # 40 days before 12 May; six months earlier would be mid April
        _, out, _ = self.run_it('--address', '2 B Road', '--reminder', '--new-due', '2027-05-01')
        self.assertIn('late March 2027', out)                   # --new-due still wins

    def test_a_first_email_naming_late_april_is_answered_with_late_april(self):
        rows = self.log.read_text(encoding='utf-8').replace(
            '2 B Road,2027-11-30,Your next boiler service: could we move it to May 2027?',
            '2 B Road,2027-10-30,Your next boiler service: could we move it to late April 2027?')
        self.log.write_text(rows, encoding='utf-8')
        _, out, _ = self.run_it('--address', '2 B Road', '--reminder', '--new-due', '2027-04-28')
        self.assertIn('to late April 2027, and it will stay in April each year', out)
        _, out, _ = self.run_it('--address', '1 A Road', '--reminder')
        self.assertIn('to May 2027, and it will stay in May', out)   # a plain month stays plain

    def test_new_due_given(self):
        _, out, _ = self.run_it('--address', '2 B Road', '--reminder', '--new-due', '2027-05-31')
        self.assertIn('late April 2027', out)

    def test_email_changed_copies_in_the_new_address(self):
        code, out, _ = self.run_it('--address', '1 A Road', '--email-changed', 'ann.new@example.com', '--send')
        self.assertEqual(code, 0)
        msg = FakeSMTP.sent[0]
        self.assertEqual((msg['To'], msg['Cc']), ('madeupann@googlemail.com', 'ann.new@example.com'))
        self.assertEqual(msg['In-Reply-To'], '<r1@mail.example>')
        self.assertIn('we will email you at ann.new@example.com', msg.get_content())
        with open(self.responses, newline='', encoding='utf-8') as f:
            row = next(csv.DictReader(f))
        self.assertEqual((row['kind'], row['to']), ('email-changed', 'madeupann@googlemail.com; cc ann.new@example.com'))

    def test_greeting_skips_superseded_folders(self):
        old = self.tmp / 'out' / 'superseded-2026-12-04_trial'
        old.mkdir()
        (old / 'messages.json').write_text(json.dumps({'messages': [
            {'email': 'bob@example.com', 'body': 'Dear Wrong,\n\nText'}]}), encoding='utf-8')
        self.assertEqual(respond.greeting(self.tmp / 'out', 'bob@example.com'), 'Bob')

    def test_address_must_match_one(self):
        code, _, err = self.run_it('--address', 'Road', '--reminder')
        self.assertEqual(code, 1)
        self.assertIn('2 properties emailed match', err)


if __name__ == '__main__':
    unittest.main()
