#!/usr/bin/env python3
"""Answer a customer who said yes: booked, date not available, or a reminder.

  python3 respond.py --address "17 A Road" --reminder                 # shows the email; sends nothing
  python3 respond.py --address "17 A Road" --reminder --send
  python3 respond.py --address "17 A Road" --reminder --test          # to the office mailbox only
  python3 respond.py --address "2 B Road" --booked 2027-05-12 --time "in the morning" --send
  python3 respond.py --address "2 B Road" --not-available "Wednesday 12 May" --send
  python3 respond.py --address "2 B Road" --email-changed new.address@example.com --send

Phil, 7 December 2026: a customer who says yes either asks to book a date or asks
for a reminder. Once Phil says the diary or the due date has been changed in GES
(the due date on the property's address page: Job Addresses, the property), the
customer is told, by email, from the office mailbox:
  --booked DATE [--time TEXT]   booked for the date they asked for
  --not-available TEXT          the date they asked for is taken; they are asked
                                to ring the office to choose another (Phil,
                                7 December 2026: no dates offered by email)
  --reminder [--new-due DATE]   no date asked for: the due date is moved, and
                                GES's automated reminder comes a set number of
                                days before it (prepare.GES_REMINDER_DAYS: 50,
                                then 40 from March 2027), said as early, mid or
                                late in a month ("late March 2027"). The new due date is
                                --new-due, the date Jade set, or else the date the
                                first email gave (its folder's new_due_dates,
                                from 17 December 2026), or else the old due date
                                six months earlier.
  --email-changed NEW           the customer asked for their email address to be
                                changed, and Jade has changed it in GES: they are
                                told so, with NEW copied in (Phil, 8 December 2026)
The wording is in templates/responses/ (booked.txt, not-available.txt,
reminder.txt, email-changed.txt); a slot with no value stops it.

1. Finds the property among those emailed (sent-log.csv) by --address (part of
   the job address, capitals and spacing ignored) or --email; it must match one.
2. The greeting is the one the first email used ("Dear John,"), from the
   prepared folder's messages.json.
3. Reads the office mailbox read-only for the customer's latest reply
   (replies.py's rules) and answers it: to the address they replied from (a
   customer emailed at gmail.com may reply from googlemail.com), as a reply in
   the same thread. No reply (they rang): to the address emailed.
4. Without --send it only shows the email. With --send it sends it through Zoho
   and records it in responses-log.csv (kept out of git; never delete it). The
   same kind of answer is not sent twice for one property unless --again.
Sent only on Phil's word that the diary or the due date has been changed.
"""
import argparse
import csv
import email
import json
import re
import smtplib
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import conversion
import prepare
import replies
import send
from prepare import Stop

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / 'templates' / 'responses'
LOG_COLS = ['time', 'kind', 'email', 'to', 'job_address', 'detail', 'subject', 'result', 'error']
# The first email named part of the month ("late April 2027", prepare.py --days-later): the
# answer says the same, not just "April 2027" (Phil, 21 December 2026).
PART_NAMED = re.compile(r'\b(early|mid|late) (' + '|'.join(prepare.MONTHS) + r') \d{4}')


def long_date(d):
    return f'{d:%A} {d.day} {d:%B %Y}'


part_of_month, six_months_earlier, reminder_when = (prepare.part_of_month, prepare.six_months_earlier,
                                                    prepare.reminder_when)


def find_property(log_path, template, address=None, email_=None):
    sent, _ = conversion.read_sent(log_path, template)
    if address:
        want = conversion.key(address)
        found = [p for p in sent if want in conversion.key(p['job_address'])]
    else:
        want = replies.mailbox_key(email_)
        found = [p for p in sent if replies.mailbox_key(p['email']) == want]
    if len(found) != 1:
        listed = '; '.join(p['job_address'] for p in found) or 'none'
        raise Stop(f'{len(found)} properties emailed match {address or email_!r} ({listed}): give one')
    p = found[0]
    with open(log_path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['template'] == template and r['result'] == 'sent' and p['job_address'] in r['job_addresses'].split(' | '):
                p['subject'], p['sent_at'] = r['subject'], datetime.fromisoformat(r['time'])
                break
    return p


def greeting(out_root, email_):
    """The greeting the email sent used. Superseded and test folders are skipped: an early
    superseded folder greeted a surgery "Dear Manor" before Phil gave its greeting by hand
    (found 10 December 2026)."""
    key = replies.mailbox_key(email_)
    paths = [p for p in sorted(Path(out_root).glob('*/messages.json'))
             if not p.parent.name.startswith(('superseded', 'test-'))]
    for path in paths:
        for m in json.loads(path.read_text(encoding='utf-8')).get('messages', []):
            if replies.mailbox_key(m.get('email')) == key:
                first = m['body'].splitlines()[0]
                if first.startswith('Dear ') and first.endswith(','):
                    return first[len('Dear '):-1]
    raise Stop(f'no prepared email to {email_} in {out_root}, so no greeting')


def prepared_new_due(out_root, email_, job_address):
    """The new due date the first email gave, from its prepared folder (new_due_dates, written
    from 17 December 2026), or None for an older folder (then six months earlier)."""
    key, want = replies.mailbox_key(email_), conversion.key(job_address)
    for path in sorted(Path(out_root).glob('*/messages.json')):
        if path.parent.name.startswith(('superseded', 'test-')):
            continue
        for m in json.loads(path.read_text(encoding='utf-8')).get('messages', []):
            if replies.mailbox_key(m.get('email')) != key or not m.get('new_due_dates'):
                continue
            for a, d in zip(m.get('job_addresses', []), m['new_due_dates']):
                if conversion.key(a) == want:
                    return date.fromisoformat(d)
    return None


def latest_reply(imap, prop):
    """(address replied from, Message-ID, References) of the customer's latest reply, or None."""
    messages = replies.read_mailbox(imap, prop['sent_at'].date())
    by_sender, _ = replies.match(messages, [prop], set())
    found = by_sender.get(replies.mailbox_key(prop['email']), [])
    if not found:
        return None
    m = max(found, key=lambda m: replies.local(m['when']) if m['when'] else datetime.min)
    imap.select(f'"{m["folder"]}"', readonly=True)
    h = email.message_from_bytes(replies.fetch_part(imap, m['id'], 'HEADER.FIELDS (MESSAGE-ID REFERENCES)'))
    return m['from'], (h['Message-ID'] or '').strip(), ' '.join((h['References'] or '').split())


def compose(kind, values):
    text = (TEMPLATES / f'{kind}.txt').read_text(encoding='utf-8')
    subject_t, body_t = prepare.split_template(text)
    return prepare.render(subject_t, values), prepare.render(body_t, values)


def already_answered(log_path, kind, job_address):
    if not Path(log_path).exists():
        return False
    with open(log_path, newline='', encoding='utf-8') as f:
        return any(r['kind'] == kind and r['job_address'] == job_address and r['result'] == 'sent'
                   for r in csv.DictReader(f))


def append_log(log_path, row):
    new = not Path(log_path).exists()
    with open(log_path, 'a', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=LOG_COLS, extrasaction='ignore')
        if new:
            w.writeheader()
        w.writerow(row)


def values_for(a, prop, settings, first, prepared_due=None):
    original = prop['original']
    new_due = (datetime.strptime(a.new_due, '%Y-%m-%d').date() if a.new_due
               else prepared_due or six_months_earlier(original))
    values = {**settings, 'first_name': first, 'job_address': ' '.join(prop['job_address'].split()),
              'original_subject': replies.bare_subject_text(prop['subject']),
              'new_month': (part_of_month(new_due) if PART_NAMED.search(prop.get('subject') or '')
                            else f'{new_due:%B %Y}'),
              'new_month_name': f'{new_due:%B}'}
    if a.booked:
        d = datetime.strptime(a.booked, '%Y-%m-%d').date()
        values['booked'] = long_date(d) + (f', {a.time.strip()}' if a.time else '')
        return 'booked', values, values['booked']
    if a.not_available:
        values['requested'] = a.not_available.strip()
        return 'not-available', values, values['requested']
    if a.email_changed:
        values['new_email'] = a.email_changed.strip()
        return 'email-changed', values, f'email changed to {values["new_email"]}'
    values['reminder_when'] = reminder_when(new_due)
    return 'reminder', values, f'new due {new_due:%d/%m/%Y}; reminder {values["reminder_when"]}'


def main(argv=None, smtp_factory=smtplib.SMTP_SSL, imap_factory=replies.connect,
         password_reader=send.keychain_password, now=datetime.now):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    who = p.add_mutually_exclusive_group(required=True)
    who.add_argument('--address', help='part of the job address')
    who.add_argument('--email', help='the address the first email went to')
    kind = p.add_mutually_exclusive_group(required=True)
    kind.add_argument('--booked', metavar='YYYY-MM-DD', help='booked for this date')
    kind.add_argument('--not-available', metavar='TEXT', help='the date asked for, as the customer put it')
    kind.add_argument('--reminder', action='store_true', help='no date asked for: tell them when the reminder comes')
    kind.add_argument('--email-changed', metavar='NEW', help='their email address is changed in GES to NEW; NEW is copied in')
    p.add_argument('--time', help='with --booked: "in the morning", say')
    p.add_argument('--new-due', metavar='YYYY-MM-DD',
                   help='the new due date Jade set (default: the date the first email gave, else six months earlier)')
    p.add_argument('--send', action='store_true', help='send it (without, it is only shown)')
    p.add_argument('--test', action='store_true',
                   help='send it to the office mailbox only, "[TEST]" in the subject; nothing recorded')
    p.add_argument('--again', action='store_true', help='send even if this answer was sent before')
    p.add_argument('--template', default='service-to-summer')
    p.add_argument('--log', default=str(HERE / 'sent-log.csv'))
    p.add_argument('--responses-log', default=str(HERE / 'responses-log.csv'))
    p.add_argument('--out-root', default=str(HERE / 'out'))
    p.add_argument('--settings', default=str(HERE / 'settings.local.json'))
    a = p.parse_args(argv)
    if a.time and not a.booked:
        p.error('--time goes with --booked')
    if a.test and a.send:
        p.error('--test or --send, not both')
    try:
        settings = send.load_settings(a.settings)
        if 'office_phone' not in settings:
            raise Stop('settings.local.json has no office_phone')
        prop = find_property(a.log, a.template, a.address, a.email)
        first = greeting(a.out_root, prop['email'])
        kind_, values, detail = values_for(a, prop, settings, first,
                                           prepared_new_due(a.out_root, prop['email'], prop['job_address']))
        subject, body = compose(kind_, values)
        if a.send and already_answered(a.responses_log, kind_, prop['job_address']) and not a.again:
            raise Stop(f'a {kind_} answer was already sent for {prop["job_address"]} (responses-log.csv); '
                       'add --again to send another')
        password = password_reader(settings['keychain_service'], settings['from_address'])
        imap = imap_factory(settings, password)
        try:
            reply = latest_reply(imap, prop)
        finally:
            try:
                imap.logout()
            except Exception:  # noqa: BLE001 - logging out is a courtesy
                pass
        to = reply[0] if reply else prop['email']
        cc = values.get('new_email', '')
        print(f'To: {to}' + ('  (the address they replied from)' if reply and to != prop['email'] else '')
              + ('' if reply else '  (no email reply found: a new email, not a reply)'))
        if cc:
            print(f'Cc: {cc}')
        print(f'Subject: {subject}\n')
        print(body)
        if a.test:
            server = send.connect(settings, password, smtp_factory)
            try:
                server.send_message(send.build(settings, settings['from_address'], '[TEST] ' + subject, body))
            finally:
                send.quit_quietly(server)
            print(f'Test sent to {settings["from_address"]}. Nothing recorded.')
            return 0
        if not a.send:
            print('Nothing sent. Add --send once the diary or the due date has been changed in GES.')
            return 0
        msg = send.build(settings, to, subject, body)
        if cc:
            msg['Cc'] = cc
        if reply and reply[1]:
            msg['In-Reply-To'] = reply[1]
            msg['References'] = (reply[2] + ' ' + reply[1]).strip()
        row = {'time': now().isoformat(timespec='seconds'), 'kind': kind_, 'email': prop['email'],
               'to': to + (f'; cc {cc}' if cc else ''),
               'job_address': prop['job_address'], 'detail': detail, 'subject': subject}
        server = send.connect(settings, password, smtp_factory)
        try:
            server.send_message(msg)
        except smtplib.SMTPException as e:
            append_log(a.responses_log, {**row, 'result': 'failed', 'error': str(e)})
            raise Stop(f'Zoho did not accept it: {e}')
        finally:
            send.quit_quietly(server)
        append_log(a.responses_log, {**row, 'result': 'sent'})
        print(f'Sent to {to}; recorded in {a.responses_log}.')
        return 0
    except (Stop, send.Stop) as e:
        print(f'STOPPED: {e}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
