"""Tests for replies.py. Made-up customers, addresses and a made-up mailbox; nothing reaches Zoho."""
import csv
import json
import sys
import tempfile
import unittest
from datetime import date
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import replies  # noqa: E402
import send  # noqa: E402

HEADER = ['Gas Service Due Date', 'Job Address', 'Customer', 'Contact Number', 'Email Address']
SUBJECT = 'Your next boiler service: could we move it to May 2027?'


def message(sender, subject, body, when='Sun, 06 Dec 2026 15:00:00 +0000'):
    m = EmailMessage()
    m['From'], m['Subject'], m['Date'] = sender, subject, when
    m.set_content(body)
    return m.as_bytes()


class FakeMailbox:
    """Answers the IMAP calls replies.py makes; records how folders were opened and what was fetched."""

    def __init__(self, folders):
        self.folders = folders  # {name: [raw message bytes]}
        self.current = None
        self.opened, self.fetched = [], []

    def list(self):
        return 'OK', [f'(\\HasNoChildren) "/" "{f}"'.encode() for f in self.folders]

    def select(self, name, readonly=False):
        self.current = name.strip('"')
        self.opened.append((self.current, readonly))
        return 'OK', [str(len(self.folders[self.current])).encode()]

    def search(self, charset, *criteria):
        return 'OK', [' '.join(str(i + 1) for i in range(len(self.folders[self.current]))).encode()]

    def fetch(self, msg_id, what):
        self.fetched.append(what)
        raw = self.folders[self.current][int(msg_id) - 1]
        if 'HEADER.FIELDS' in what:
            raw = raw.split(b'\n\n', 1)[0] + b'\n\n'
        return 'OK', [(b'1 (BODY[] {1})', raw), b')']


class Replies(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.log = self.tmp / 'sent-log.csv'
        self.export = self.tmp / 'export.csv'
        self.out_root = self.tmp / 'out'
        prepared = self.out_root / 'trial'
        prepared.mkdir(parents=True)
        (prepared / 'messages.json').write_text(json.dumps({'messages': [
            {'email': 'made.up.ann@gmail.com', 'customer': 'Ann Lee'},
            {'email': 'bob@example.com', 'customer': 'Bob Ray'},
            {'email': 'cy@example.com', 'customer': 'Cy Moe'}]}), encoding='utf-8')
        with open(self.log, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(send.LOG_COLS)
            for e, a in (('made.up.ann@gmail.com', '1 A Road'), ('bob@example.com', '2 B Road'),
                         ('cy@example.com', '3 C Road')):
                w.writerow(['2026-12-06T10:47:00', 'service-to-summer', e, a, '2027-11-02', SUBJECT, 'sent', ''])
        with open(self.export, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            w.writerows([['02/11/2027', '1 A Road', 'Ann Lee', '', 'made.up.ann@gmail.com'],
                         ['02/05/2027', '2 B Road', 'Bob Ray', '', 'bob@example.com'],
                         ['02/11/2027', '3 C Road', 'Cy Moe', '', 'cy@example.com']])

    def run_it(self, mailbox):
        return replies.run(mailbox, self.log, 'service-to-summer', self.export, self.tmp / 'replies',
                           self.out_root, today=date(2026, 12, 7), own='office@example.co.uk')

    def read(self):
        with open(self.tmp / 'replies' / 'replies.csv', newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def test_mailbox_key_makes_gmail_aliases_one(self):
        k = replies.mailbox_key
        self.assertEqual(k('Made.Up.Ann@googlemail.com'), k('madeupann@gmail.com'))
        self.assertEqual(k('madeupann+boiler@gmail.com'), 'madeupann@gmail.com')
        self.assertNotEqual(k('made.up.ann@example.com'), k('madeupann@example.com'))  # dots count elsewhere

    def test_what_the_customer_wrote_stops_at_the_quoted_email(self):
        gmail = 'Yes, please go ahead.\n\nOn Sun, 6 Dec 2026, 10:48 Attenborough Heating, <\noffice@x.co.uk> wrote:\n\n> Dear'
        self.assertEqual(replies.new_text(gmail), 'Yes, please go ahead.')
        self.assertEqual(replies.new_text('On balance, yes.\nThanks\n\n> Dear'), 'On balance, yes. / Thanks')
        self.assertEqual(replies.new_text('No thanks\n-----Original Message-----\nDear'), 'No thanks')

    def test_replies_listed_with_the_record_and_whether_ges_moved(self):
        box = FakeMailbox({
            'INBOX': [message('Ann <madeupann@googlemail.com>', 'Re: ' + SUBJECT, 'Yes please\n\n> Dear Ann'),
                      message('Someone <other@example.com>', 'Boiler broken', 'Help')],
            'Archive': [message('Bob <bob@example.com>', 'RE: ' + SUBJECT, 'Done, rang Jade')],
            'Sent': [message('office@example.co.uk', SUBJECT, 'Dear Ann')],
        })
        lines = self.run_it(box)
        rows = {r['job_address'] or r['reply_from']: r for r in self.read()}
        self.assertEqual(rows['1 A Road']['part'], 'replied, not changed')        # a yes to enter
        self.assertEqual(rows['1 A Road']['customer'], 'Ann Lee')
        self.assertEqual(rows['1 A Road']['serviced'], 'Mon 02/11/2026')
        self.assertEqual(rows['1 A Road']['reply_text'], 'Yes please')
        self.assertEqual(rows['2 B Road']['part'], 'replied, changed')            # found in Archive
        self.assertEqual(rows['3 C Road']['part'], 'no reply yet')
        self.assertEqual(len(rows), 3)                                            # the other email is not a reply
        self.assertIn('customers who replied: 2', '\n'.join(lines))

    def test_mailbox_only_read(self):
        box = FakeMailbox({'INBOX': [message('bob@example.com', 'Re: ' + SUBJECT, 'Yes')],
                           'Sent': [], 'Drafts': [], 'Templates': [], 'Trash': []})
        self.run_it(box)
        self.assertTrue(all(readonly for _, readonly in box.opened))
        self.assertTrue(all('PEEK' in f for f in box.fetched))
        self.assertNotIn('Sent', {name for name, _ in box.opened})
        self.assertIn('Trash', {name for name, _ in box.opened})

    def test_reply_from_an_address_not_emailed_is_listed_by_subject(self):
        box = FakeMailbox({'INBOX': [message('Partner <partner@example.org>', 'Re: ' + SUBJECT, 'Yes from us'),
                                     message('office@example.co.uk', SUBJECT, 'the office test')]})
        self.run_it(box)
        unmatched = [r for r in self.read() if r['part'] == 'reply from an address not emailed']
        self.assertEqual([r['reply_text'] for r in unmatched], ['Yes from us'])  # the office's own is not a reply

    def test_a_message_from_before_the_email_is_not_a_reply(self):
        box = FakeMailbox({'INBOX': [message('bob@example.com', 'Invoice query', 'Hi',
                                             when='Sun, 06 Dec 2026 09:00:00 +0000')]})
        self.run_it(box)
        self.assertEqual(next(r for r in self.read() if r['job_address'] == '2 B Road')['part'], 'no reply yet')


if __name__ == '__main__':
    unittest.main()
