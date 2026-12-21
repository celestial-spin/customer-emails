"""Tests for texts.py. Made-up customers, numbers and mailbox; nothing reaches Zoho, the Keychain or The SMS Works."""
import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import send  # noqa: E402
import texts  # noqa: E402
from test_replies import FakeMailbox, message  # noqa: E402

SUBJECT = 'Your next boiler service: could we move it to May 2027?'
HEADER = ['Gas Service Due Date', 'Job Address', 'Customer', 'Contact Number', 'Email Address']
TEMPLATE = ('Hi {{first_name}}, Jade at Attenborough Heating here. Did you see our email about moving your '
            'boiler service to {{new_month_name}}? To do so, reply to it or ring {{office_phone}}.')
# (email, address, sent on, due now in GES, contact number, first name)
PEOPLE = [('ann@example.com', '1 A Road', '2026-12-06', '02/11/2027', '07700 900001', 'Ann'),     # replied
          ('bob@example.com', '2 B Road', '2026-12-06', '02/11/2027', '+44 7700 900002', 'Bob'),  # text
          ('cy@example.com', '3 C Road', '2026-12-06', '02/05/2027', '07700 900003', 'Cy'),       # moved
          ('di@example.com', '4 D Road', '2026-12-06', '02/11/2027', '0115 900 0004', 'Di'),      # landline
          ('ed@example.com', '5 E Road', '2027-01-03', '02/11/2027', '07700 900005', 'Ed'),       # too soon
          ('fi@example.com', '6 F Road', '2026-12-06', '01/11/2027', '07700 900006', 'Fi'),       # said no
          ('office@example.co.uk', '7 G Road', '2026-12-06', '02/11/2027', '07700 900007', 'Gus')]  # office's own


class FakePost:
    def __init__(self, answers=None):
        self.calls, self.answers = [], list(answers or [])

    def __call__(self, token, body):
        self.calls.append((token, body))
        return self.answers.pop(0) if self.answers else (201, {'messageid': f'm{len(self.calls)}'})


class Texts(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.log = self.tmp / 'sent-log.csv'
        self.texts_log = self.tmp / 'texts-log.csv'
        self.replies_log = self.tmp / 'replies-log.csv'
        self.export = self.tmp / '2027-01-04_gas-service-reports.csv'
        self.settings = self.tmp / 'settings.json'
        self.settings.write_text(json.dumps({
            'office_phone': '0115 000 0000', 'from_address': 'office@example.co.uk', 'from_name': 'AHS',
            'smtp_host': 'smtp.example', 'smtp_port': 465, 'keychain_service': 'test',
            'sms_sender': 'AHSHeating', 'sms_keychain_service': 'test-sms', 'sms_account': 'office',
            'test_mobile': '07700 900999'}), encoding='utf-8')
        (self.tmp / 'templates').mkdir()
        self.out_root = self.tmp / 'out'
        prepared = self.out_root / 'trial'
        prepared.mkdir(parents=True)
        (prepared / 'messages.json').write_text(json.dumps({'messages': [
            {'email': e, 'customer': f'{n} Lee', 'body': f'Dear {n},\n\nText'} for e, _, _, _, _, n in PEOPLE]}),
            encoding='utf-8')
        with open(self.log, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(send.LOG_COLS)
            for e, a, on, _, _, _ in PEOPLE:
                w.writerow([f'{on}T10:47:00', 'service-to-summer', e, a, '2027-11-02', SUBJECT, 'sent', ''])
        with open(self.export, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            for e, a, _, due, num, n in PEOPLE:
                w.writerow([due, a, f'{n} Lee', num, e])
        self.box = FakeMailbox({'INBOX': [message('ann@example.com', 'Re: ' + SUBJECT, 'Yes please',
                                                  when='Mon, 07 Dec 2026 09:00:00 +0000'),
                                          message('office@example.co.uk', 'Re: Your invoice', 'See you Thursday',
                                                  when='Fri, 11 Dec 2026 08:27:00 +0000')]})
        self.template_dir = texts.TEMPLATES
        texts.TEMPLATES = self.tmp / 'templates'
        (texts.TEMPLATES / 'service-to-summer.txt').write_text(TEMPLATE, encoding='utf-8')

    def tearDown(self):
        texts.TEMPLATES = self.template_dir

    def run_it(self, *args, post=None, today=date(2027, 1, 5)):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = texts.main(['--settings', str(self.settings), '--texts-log', str(self.texts_log),
                               '--replies-log', str(self.replies_log), *args],
                              imap_factory=lambda s, p: self.box, password_reader=lambda s, a: 'token',
                              post=post or FakePost(), sleep=lambda s: None,
                              now=lambda: datetime(2027, 1, 5, 10, 0), today=today)
        return code, out.getvalue(), err.getvalue()

    def prepare(self, **kw):
        return self.run_it('prepare', '--export', str(self.export), '--log', str(self.log),
                           '--out-root', str(self.out_root), '--replies-out', str(self.tmp / 'replies'),
                           '--earlier-export', 'none', '--out', str(self.tmp / 'texts'), **kw)

    def test_counting_and_numbers(self):
        self.assertEqual(texts.gsm_length('Hi Ann, ok?'), 11)
        self.assertEqual(texts.gsm_length('a€'), 3)                 # € takes two
        self.assertIsNone(texts.gsm_length('it’s'))            # a curly apostrophe is not GSM
        self.assertEqual((texts.credits(160), texts.credits(161), texts.credits(307)), (1, 2, 3))
        self.assertEqual(texts.uk_mobile('+44 (0)7700 900002'), '07700900002')
        self.assertEqual(texts.uk_mobile('+44 7700 900002'), '07700900002')
        self.assertEqual(texts.uk_mobile('0044 7700-900002'), '07700900002')
        self.assertIsNone(texts.uk_mobile('0115 900 0004'))
        self.assertIsNone(texts.uk_mobile(''))
        self.assertEqual(texts.auth_header('eyJabc'), 'JWT eyJabc')
        self.assertEqual(texts.auth_header('JWT eyJabc'), 'JWT eyJabc')

    def test_prepare_texts_only_the_kept_who_did_not_reply(self):
        code, out, err = self.prepare()
        self.assertEqual(code, 0, err)
        data = json.loads((self.tmp / 'texts' / 'texts.json').read_text(encoding='utf-8'))
        self.assertEqual([t['mobile'] for t in data['texts']], ['07700900002'])
        t = data['texts'][0]
        self.assertTrue(t['content'].startswith('Hi Bob, Jade at Attenborough Heating here.'))
        self.assertIn('service to May?', t['content'])
        self.assertEqual(t['credits'], 1)
        with open(self.tmp / 'texts' / 'check.csv', newline='', encoding='utf-8') as f:
            reasons = {r['job_address']: r['reason'] for r in csv.DictReader(f)}
        self.assertIn('moved', reasons['3 C Road'])
        self.assertIn('no UK mobile', reasons['4 D Road'])
        self.assertIn('a no by phone', reasons['6 F Road'])
        self.assertIn("no email of their own", reasons['7 G Road'])   # its own message is not a reply
        self.assertNotIn('1 A Road', reasons)                     # replied: no text, not a problem
        self.assertIn('Emailed less than 3 days ago (no text yet): 1, the first ready on 6 January 2027', out)

    def test_a_record_whose_text_fails_the_check_is_not_texted_and_not_shown(self):
        rows = self.export.read_text(encoding='utf-8').replace('Bob Lee', '=HYPERLINK(x)')
        self.export.write_text(rows, encoding='utf-8')
        code, out, err = self.prepare()
        self.assertEqual(code, 0, err)
        data = json.loads((self.tmp / 'texts' / 'texts.json').read_text(encoding='utf-8'))
        self.assertEqual(data['texts'], [])
        with open(self.tmp / 'texts' / 'check.csv', newline='', encoding='utf-8') as f:
            reasons = {r['job_address']: r['reason'] for r in csv.DictReader(f)}
        self.assertIn('Customer: starts with = + - @ or a tab', reasons['2 B Road'])
        self.assertIn("look at this customer's record in GES", reasons['2 B Road'])
        for name in ('check.csv', 'summary.txt', 'previews.txt'):
            self.assertNotIn('HYPERLINK', (self.tmp / 'texts' / name).read_text(encoding='utf-8'), name)

    def test_an_old_export_is_refused(self):
        code, _, err = self.prepare(today=date(2027, 1, 9))
        self.assertEqual(code, 1)
        self.assertIn('more than 2 days old', err)

    def test_a_curly_quote_stops_it(self):
        (texts.TEMPLATES / 'service-to-summer.txt').write_text('Hi {{first_name}}, it’s Jade.', encoding='utf-8')
        code, _, err = self.prepare()
        self.assertEqual(code, 1)
        self.assertIn('outside the GSM alphabet', err)

    def test_send_test_then_send_once_only(self):
        self.prepare()
        folder = str(self.tmp / 'texts')
        post = FakePost()
        code, out, _ = self.run_it('send', folder, '--test', post=post)
        self.assertEqual(code, 0)
        self.assertEqual(post.calls[0][1]['destination'], '07700900999')
        self.assertEqual(post.calls[0][1]['sender'], 'AHSHeating')
        self.assertFalse(self.texts_log.exists())
        code, _, err = self.run_it('send', folder, '--send', '--expect', '2', post=post)
        self.assertEqual(code, 1)
        self.assertIn('1 are waiting', err)
        code, out, _ = self.run_it('send', folder, '--send', '--expect', '1', post=post)
        self.assertEqual(code, 0)
        with open(self.texts_log, newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([(r['mobile'], r['result'], r['message_id']) for r in rows], [('07700900002', 'sent', 'm2')])
        jade = (self.tmp / 'texts' / 'for-jade.txt').read_text(encoding='utf-8')
        self.assertIn('07700 900002  Bob Lee, 2 B Road', jade)
        self.assertIn('"Hi Bob, Jade at Attenborough Heating here.', jade)
        code, out, _ = self.run_it('send', folder, post=post)
        self.assertIn('1 already sent, 0 waiting', out)

    def test_who_replied_is_recorded_once_and_who_was_texted_shows(self):
        self.prepare()
        with open(self.replies_log, newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([(r['email'], r['reply_text'], r['texted']) for r in rows],
                         [('ann@example.com', 'Yes please', '')])
        self.run_it('send', str(self.tmp / 'texts'), '--send', '--expect', '1')
        import replies
        lines = replies.run(self.box, self.log, 'service-to-summer', self.export, self.tmp / 'replies2',
                            self.out_root, today=date(2027, 1, 6), own='office@example.co.uk',
                            replies_log=self.replies_log,
                            texts_log=self.texts_log)
        self.assertIn('New replies added to replies-log.csv: 0', lines)   # Ann's reply not recorded twice
        self.assertTrue(any('2 B Road' in x and 'texted 05/01/2027' in x for x in lines))
        self.assertTrue(any('properties texted: 1' in x for x in lines))
        self.assertIn("EMAILED AT THE OFFICE'S OWN ADDRESS", '\n'.join(lines))
        self.assertNotIn('See you Thursday', '\n'.join(lines))

    def test_first_only_then_the_rest_and_a_reply_number_as_sender(self):
        s = json.loads(self.settings.read_text(encoding='utf-8'))
        s['sms_sender'] = '447700900500'
        self.settings.write_text(json.dumps(s), encoding='utf-8')
        self.people_two_texts()
        folder = str(self.tmp / 'texts')
        post = FakePost()
        code, out, _ = self.run_it('send', folder, '--send', '--first', post=post)
        self.assertEqual(code, 0)
        self.assertEqual(len(post.calls), 1)
        self.assertEqual(post.calls[0][1]['sender'], '447700900500')
        with open(self.texts_log, newline='', encoding='utf-8') as f:
            row = next(csv.DictReader(f))
        self.assertEqual(row['content'], post.calls[0][1]['content'])
        self.assertIn('sent to Bob Lee', out)
        code, out, _ = self.run_it('send', folder, '--send', '--expect', '1', post=post)
        self.assertEqual((code, len(post.calls)), (0, 2))

    def people_two_texts(self):
        with open(self.export, 'a', newline='', encoding='utf-8') as f:
            csv.writer(f).writerow(['02/11/2027', '8 H Road', 'Hu Lee', '07700 900008', 'hu@example.com'])
        with open(self.log, 'a', newline='', encoding='utf-8') as f:
            csv.writer(f).writerow(['2026-12-06T10:47:00', 'service-to-summer', 'hu@example.com', '8 H Road',
                                    '2027-11-02', SUBJECT, 'sent', ''])
        data = json.loads((self.out_root / 'trial' / 'messages.json').read_text(encoding='utf-8'))
        data['messages'].append({'email': 'hu@example.com', 'customer': 'Hu Lee', 'body': 'Dear Hu,\n\nText'})
        (self.out_root / 'trial' / 'messages.json').write_text(json.dumps(data), encoding='utf-8')
        code, _, err = self.prepare()
        self.assertEqual(code, 0, err)

    def test_the_balance_is_kept_and_shown_with_a_warning(self):
        self.prepare()
        folder = str(self.tmp / 'texts')
        post = FakePost([(201, {'messageid': 't', 'credits': 5}), (201, {'messageid': 'm', 'credits': 0})])
        code, out, _ = self.run_it('send', folder, '--test', post=post)
        self.assertEqual(code, 0)
        self.assertNotIn('Credits left', out)                       # nothing known before the first answer
        _, out, _ = self.run_it('send', folder, post=post)
        self.assertIn('Credits left: about 5', out)
        self.assertNotIn('WARNING', out)
        _, out, _ = self.run_it('send', folder, '--send', '--expect', '1', post=post)
        self.assertIn('Done: 1 sent', out)
        self.assertTrue(out.rstrip().splitlines()[-2].startswith('Credits left: about 0'), out)
        with open(self.tmp / 'sms-credits.csv', newline='', encoding='utf-8') as f:
            self.assertEqual([(r['kind'], r['credits']) for r in csv.DictReader(f)], [('test', '5'), ('send', '0')])
        (self.tmp / 'sms-credits.csv').write_text('time,kind,credits\n2027-01-05T10:00:00,send,0\n', encoding='utf-8')
        self.texts_log.unlink()
        _, out, _ = self.run_it('send', folder, post=post)
        self.assertIn('WARNING: 1 waiting but about 0 credits', out)

    def test_no_credit_stops_the_run(self):
        self.prepare()
        code, _, err = self.run_it('send', str(self.tmp / 'texts'), '--send', '--expect', '1',
                                   post=FakePost([(402, {'message': 'insufficient credit'})]))
        self.assertEqual(code, 1)
        self.assertIn('HTTP 402', err)
        with open(self.texts_log, newline='', encoding='utf-8') as f:
            self.assertEqual(next(csv.DictReader(f))['result'], 'failed')


if __name__ == '__main__':
    unittest.main()
