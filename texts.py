#!/usr/bin/env python3
"""Text the customers emailed who have not answered: prepare a folder, then send it.

  python3 texts.py prepare                               # writes out/texts-<date>/; sends nothing
  python3 texts.py send out/texts-<date>                 # sends nothing; counts what is waiting
  python3 texts.py send out/texts-<date> --test          # the first text, to the office mobile only
  python3 texts.py send out/texts-<date> --send --first   # the first customer only
  python3 texts.py send out/texts-<date> --send --expect <N>

Phil, 6 and 9 December 2026: a short text to each customer emailed who has not
answered, so the trial measures the email alone first; sent through The SMS Works
(a UK text service) by this code, from a sender name, with no reply number: the
text asks them to reply to the email or ring the office, where Jade and
replies.py already look. A service message only: no offer or discount (PECR).

prepare
1. Reads the office mailbox read-only and the newest Gas Service Due export, as
   replies.py does (it writes out/replies/ and adds any new reply to
   replies-log.csv too), so the answers are today's.
   The export must be at most --max-export-age days old (default 2): a yes that
   Jade has entered shows only in a fresh export.
2. A property emailed gets a text only if all of these hold:
     no email reply from the customer (any reply: a yes, a no, a question);
     its due date in GES is still in the old month ("kept" in conversion.py):
       not moved (a yes entered, or a booking), not the one-day mark of a no
       by phone, and found in the export;
     the email went at least --days days ago (default 3: Phil, 15 December
       2026; it was 14, then 5 from 10 December 2026);
     not texted before for this template (texts-log.csv);
     the fresh export's row passes prepare.py's check of GES's text (Job
       Address, Customer, Email Address; the console's request, 16 December
       2026); a row that fails is named with the field and the test, not the
       text;
     a UK mobile number in the export's Contact Number (07..., or +44 7...).
   One text per mobile number: a landlord emailed about several properties
   gets one.
3. Each text is the template (templates/texts/<template>.txt) with the greeting
   the email used, the new month and the office phone. Its length is counted in
   the GSM alphabet: up to 160 characters is one credit, longer is split into
   153-character parts; a character outside GSM (a curly quote, an emoji) makes
   the whole text Unicode, 70 characters a credit, and stops the run.
4. Writes texts.json, previews.txt, check.csv (each property not texted and why)
   and summary.txt into a new folder. After a send, for-jade.txt lists every text
   sent from it by mobile number, with the words, so Jade can match a reply on
   the office mobile (she does not see the texts sent).

send
Sends exactly what previews.txt shows, through The SMS Works's web address
(POST https://api.thesmsworks.co.uk/v1/message/send, "JWT " and the account's
JSON Web Token in the Authorization header, as its API Key page shows it: a bare
token is refused; nothing installed). The token is in the
Keychain under settings sms_keychain_service and sms_account; the sender name
is settings sms_sender: a name (4 to 11 letters or digits, no spaces; generic
words such as Reminder, Reply, Info, Alert are blocked by the networks), which
cannot be replied to, or a reply number rented from The SMS Works (digits),
whose replies it forwards (Phil, 11 December 2026: the 7-day free trial).
texts-log.csv records each text's exact words.
  --test             the first text to settings test_mobile only; not logged
  --send --first     only the first text waiting, to that customer, logged
                     (Phil, 11 December 2026: one customer first, then review)
  --send --expect N  to the customers, N the number waiting, one a second;
                     each recorded in texts-log.csv (kept out of git; never
                     delete it). Refused credit or login stops the run; a
                     refused number is logged as failed and the run goes on.
Each answer's balance ("credits") is kept in sms-credits.csv beside texts-log.csv (out of
git), and every send step opens with "Credits left: about N", warning when fewer than the
texts waiting (Phil, 21 December 2026; it costs nothing).
Sent to customers only on Phil's word for that folder.
"""
import argparse
import csv
import json
import math
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

import conversion
import prepare
import replies
import respond
import send
from prepare import Stop

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / 'templates' / 'texts'
SEND_URL = 'https://api.thesmsworks.co.uk/v1/message/send'
LOG_COLS = ['time', 'template', 'mobile', 'email', 'job_addresses', 'result', 'message_id', 'detail', 'customer',
            'content']
SMS_NEEDED = ['sms_sender', 'sms_keychain_service', 'sms_account', 'test_mobile']

GSM = set('@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !"#¤%&\'()*+,-./0123456789:;<=>?¡'
          'ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà')
GSM_EXTRA = set('^{}\\[~]|€\f')  # two characters' room each


def gsm_length(text):
    """Characters as the networks count them in the GSM alphabet, or None if any is outside it."""
    n = 0
    for c in text:
        if c in GSM:
            n += 1
        elif c in GSM_EXTRA:
            n += 2
        else:
            return None
    return n


def credits(length):
    return 1 if length <= 160 else math.ceil(length / 153)


def uk_mobile(number):
    """07... from a UK mobile number as GES holds it (spaces, +44, 0044 allowed), else None."""
    digits = re.sub(r'\D', '', number or '')
    if digits.startswith('0044'):
        digits = digits[2:]
    if digits.startswith('4407') and len(digits) == 13:  # +44 (0)7...
        digits = digits[2:]
    elif digits.startswith('44'):
        digits = '0' + digits[2:]
    return digits if re.fullmatch(r'07\d{9}', digits) else None


def texted(log_path, template):
    """Job addresses already texted for this template (keys)."""
    done = set()
    if Path(log_path).exists():
        with open(log_path, newline='', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if r['template'] == template and r['result'] == 'sent':
                    done.update(conversion.key(a) for a in r['job_addresses'].split(' | '))
    return done


def append_log(log_path, row):
    new = not Path(log_path).exists()
    with open(log_path, 'a', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=LOG_COLS, extrasaction='ignore')
        if new:
            w.writeheader()
        w.writerow(row)


def export_date(export):
    m = re.match(r'(\d{4}-\d{2}-\d{2})', Path(export).name)
    return datetime.strptime(m.group(1), '%Y-%m-%d').date() if m else None


def choose(reply_rows, sent, export_rows, texts_log, template, today, days):
    """(to text: {mobile: [property rows]}, not texted: [(row, reason)], counts)."""
    sent_on = {conversion.key(p['job_address']): date.fromisoformat(p['sent_on']) for p in sent}
    numbers, text_fails = {}, {}
    for r in export_rows:
        at = (conversion.key(r.get(prepare.COL_ADDRESS) or ''), (r.get(prepare.COL_EMAIL) or '').strip().lower())
        numbers.setdefault(at, []).append(r.get('Contact Number') or '')
        text_fails.setdefault(at, []).extend(prepare.ges_text_fails(r))
    done = texted(texts_log, template)
    replied = {conversion.key(r['job_address']) for r in reply_rows
               if r['part'].startswith('replied') and r['job_address']}
    to_text, not_texted = {}, []
    counts = {'replied': len(replied), 'too soon': 0, 'texted before': 0}
    first_due = None
    for r in reply_rows:
        if r['part'] == replies.OFFICE_ITSELF:
            not_texted.append((r, "no email of their own (GES has the office's address in its place), so the email "
                                  "went to the office: no text, which would ask about an email they never got"))
            continue
        if r['part'] != 'no reply yet':
            continue
        k = conversion.key(r['job_address'])
        if k in done:
            counts['texted before'] += 1
            continue
        if r['ges_kind'] != 'kept':
            why = {'rescheduled': 'due date moved in GES (a yes entered, or booked): no text',
                   'rescheduled, serviced': 'due date moved in GES: no text',
                   'said no': 'due date one day from the original: a no by phone, no text',
                   'not found': 'no single row for the address in the export: check by hand'}
            not_texted.append((r, why.get(r['ges_kind'], f'due date in GES moved to {r["ges_due_now"]}: '
                                                          'check by hand')))
            continue
        ready = sent_on[k] + timedelta(days=days)
        if ready > today:
            counts['too soon'] += 1
            first_due = min(first_due or ready, ready)
            continue
        fails = text_fails.get((k, r['email'].strip().lower()))
        if fails:  # the fresh export's row (prepare.ges_text_fails); the text itself is not shown
            shown = {**r, **{prepare.FIELD_KEYS[col]: prepare.NOT_SHOWN for col, _ in fails}}
            not_texted.append((shown, prepare.text_check_reason(fails) + ": look at this customer's record in GES"))
            continue
        mobiles = {m for m in (uk_mobile(n) for n in numbers.get((k, r['email'].strip().lower()), [])) if m}
        if len(mobiles) != 1:
            not_texted.append((r, 'no UK mobile number in GES' if not mobiles else
                               f'{len(mobiles)} mobile numbers in GES for one property: check by hand'))
            continue
        to_text.setdefault(mobiles.pop(), []).append(r)
    counts['first due'] = first_due
    return to_text, not_texted, counts


def compose(template_text, values):
    content = prepare.render(template_text.strip(), values)
    length = gsm_length(content)
    if length is None:
        bad = sorted({c for c in content if c not in GSM and c not in GSM_EXTRA})
        raise Stop(f'the text has characters outside the GSM alphabet ({" ".join(map(repr, bad))}), '
                   'which would make it Unicode at 70 characters a credit; change the template')
    return content, length


def run_prepare(imap, a, settings, today):
    export = Path(a.export) if a.export else conversion.newest_export(prepare.EXPORTS)
    made = export_date(export)
    if made is None or (today - made).days > a.max_export_age:
        raise Stop(f'the newest export, {export.name}, is more than {a.max_export_age} days old: a yes Jade '
                   'has entered would not show, and that customer would be texted. Export a fresh Gas Service '
                   'Due report first (or give --max-export-age)')
    replies.run(imap, a.log, a.template, export, a.replies_out, a.out_root, earlier_export=a.earlier_export,
                today=today, own=settings['from_address'], replies_log=a.replies_log, texts_log=a.texts_log)
    with open(Path(a.replies_out) / 'replies.csv', newline='', encoding='utf-8') as f:
        reply_rows = list(csv.DictReader(f))
    sent, _ = conversion.read_sent(a.log, a.template)
    to_text, not_texted, counts = choose(reply_rows, sent, prepare.read_export(export), a.texts_log,
                                         a.template, today, a.days)
    template_text = (TEMPLATES / f'{a.template}.txt').read_text(encoding='utf-8')
    texts = []
    for mobile, props in to_text.items():
        p = props[0]
        values = {**settings, 'first_name': respond.greeting(a.out_root, p['email']),
                  'new_month_name': p['new_month'].split()[0], 'new_month': p['new_month']}
        content, length = compose(template_text, values)
        texts.append({'mobile': mobile, 'email': p['email'], 'customer': p['customer'],
                      'job_addresses': [x['job_address'] for x in props], 'content': content,
                      'length': length, 'credits': credits(length)})

    out = Path(a.out or HERE / 'out' / f'texts-{today:%Y-%m-%d}')
    if out.exists():
        raise Stop(f'{out} already exists: give --out a new folder')
    out.mkdir(parents=True)
    (out / 'texts.json').write_text(json.dumps({'template': a.template, 'made': today.isoformat(),
                                                'export': export.name, 'texts': texts}, indent=1),
                                    encoding='utf-8')
    with open(out / 'check.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['customer', 'job_address', 'serviced', 'ges_due_now', 'reason'])
        for r, why in not_texted:
            w.writerow([r['customer'], r['job_address'], r['serviced'], r['ges_due_now'], why])
    (out / 'previews.txt').write_text(''.join(
        f'===== {i} of {len(texts)} =====\nTo: {t["mobile"]} ({t["customer"]}, {" | ".join(t["job_addresses"])})\n'
        f'{t["length"]} characters, {t["credits"]} credit{"s" if t["credits"] > 1 else ""}\n\n{t["content"]}\n\n'
        for i, t in enumerate(texts, 1)), encoding='utf-8')
    lines = [f'Texts prepared {today.day} {today:%B %Y} (template {a.template}); answers from the mailbox today and '
             f'{export.name}',
             f'NOT TEXTED, for Phil to look at: {len(not_texted)}']
    lines += [f'  {r["customer"]} | {r["job_address"]} | serviced {r["serviced"]} | {why}' for r, why in not_texted]
    lines += ['', f'Texts ready: {len(texts)}, {sum(t["credits"] for t in texts)} credits',
              f'Customers who replied by email (no text): {counts["replied"]}',
              f'Emailed less than {a.days} days ago (no text yet): {counts["too soon"]}'
              + (f', the first ready on {counts["first due"].day} {counts["first due"]:%B %Y}' if counts['first due'] else ''),
              f'Texted before: {counts["texted before"]}']
    long = [t for t in texts if t['credits'] > 1]
    if long:
        lines.append(f'Over 160 characters (more than one credit): {len(long)}')
    lines += ['', 'Greetings: ' + ', '.join(f'{t["customer"]} -> {t["content"].split(",")[0]}' for t in texts),
              f'Folder: {out}']
    (out / 'summary.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return lines


def auth_header(token):
    """The Authorization header: "JWT " and the token, as the account's API Key page shows it
    (a bare token was refused, HTTP 401, 11 December 2026)."""
    token = token.strip()
    return token if token.startswith('JWT ') else 'JWT ' + token


def post_text(token, body, url=SEND_URL, timeout=30):
    """POST one text; (HTTP status, the JSON answered or the text of it)."""
    req = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'), method='POST',
                                 headers={'Content-Type': 'application/json', 'Authorization': auth_header(token)})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, raw = r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read().decode('utf-8', 'replace')
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw


def spaced(mobile):
    return f'{mobile[:5]} {mobile[5:]}' if len(mobile) == 11 else mobile


def write_for_jade(folder, texts_log, texts):
    """for-jade.txt: every text sent from this folder, by mobile number, so a reply such as
    "YES" on the office mobile can be matched (Phil, 11 December 2026: Jade does not see the
    texts sent, only the replies)."""
    sent = {}
    if Path(texts_log).exists():
        with open(texts_log, newline='', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if r['result'] == 'sent':
                    sent[r['mobile']] = datetime.fromisoformat(r['time'])
    done = sorted((t for t in texts if t['mobile'] in sent), key=lambda t: t['customer'])
    lines = ['Texts sent from the office mobile, for matching a reply to the customer.',
             'A yes: move the due date in GES. A no: the one-day mark. Anything else: ring them.', '']
    for t in done:
        lines += [f'{spaced(t["mobile"])}  {t["customer"]}, {" | ".join(t["job_addresses"])}',
                  f'    texted {sent[t["mobile"]]:%a %d %b %Y %H:%M}: "{t["content"]}"', '']
    (Path(folder) / 'for-jade.txt').write_text('\n'.join(lines), encoding='utf-8')
    return len(done)


def note_credits(path, answer, kind, stamp):
    """Keeps the balance The SMS Works gives in each answer ("credits"), tests included, in
    sms-credits.csv beside texts-log.csv (Phil, 21 December 2026: know the balance without
    logging in; it costs nothing, being read from answers already received)."""
    if isinstance(answer, dict) and isinstance(answer.get('credits'), (int, float)):
        new = not Path(path).exists()
        with open(path, 'a', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            if new:
                w.writerow(['time', 'kind', 'credits'])
            w.writerow([stamp, kind, int(answer['credits'])])


def last_credits(path):
    """(when, credits) from the latest answer, or None. The SMS Works's figure seems to lag by
    a text at times (two texts in a row both gave 40, 11 December 2026), hence "about"."""
    if not Path(path).exists():
        return None
    with open(path, newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    return (rows[-1]['time'], int(rows[-1]['credits'])) if rows else None


def say_credits(path, waiting=None):
    known = last_credits(path)
    if not known:
        return
    print(f'Credits left: about {known[1]} (The SMS Works, {known[0][:16].replace("T", " ")}).')
    if waiting and known[1] < waiting:
        print(f'WARNING: {waiting} waiting but about {known[1]} credits: the run will stop when they '
              'run out. Top up first, or send now and run the same command again after a top-up.')


def run_send(a, settings, token, post, sleep, now):
    data = json.loads((Path(a.folder) / 'texts.json').read_text(encoding='utf-8'))
    template, texts = data['template'], data['texts']
    done = texted(a.texts_log, template)
    waiting = [t for t in texts if not all(conversion.key(x) in done for x in t['job_addresses'])]
    print(f'{len(texts)} texts in {a.folder}: {len(texts) - len(waiting)} already sent, {len(waiting)} waiting.')
    credits_log = Path(a.texts_log).parent / 'sms-credits.csv'
    say_credits(credits_log, len(waiting) + (1 if a.test else 0))
    sender = a.sender or settings['sms_sender']
    if not (re.fullmatch(r'[A-Za-z0-9]{4,11}', sender) or re.fullmatch(r'\d{10,15}', sender)):
        raise Stop(f'the sender {sender!r} must be a name of 4 to 11 letters or digits, no spaces, '
                   'or a reply number of 10 to 15 digits')
    if a.test:
        if not waiting:
            raise Stop('nothing waiting to test')
        status, answer = post(token, {'sender': sender, 'destination': uk_mobile(settings['test_mobile']),
                                      'content': waiting[0]['content']})
        if status not in (200, 201):
            raise Stop(f'The SMS Works refused the test: HTTP {status}: {answer}')
        note_credits(credits_log, answer, 'test', now().isoformat(timespec='seconds'))
        print(f'Test sent to {settings["test_mobile"]}: the text to {waiting[0]["customer"]}. Nothing logged.')
        print(f'The SMS Works answered (HTTP {status}): {answer}')
        return 0
    if not a.send:
        print('Nothing sent. --test sends the first to the office mobile; --send --expect N sends them all.')
        return 0
    if a.first:
        waiting = waiting[:1]
        print(f'--first: only the first, to {waiting[0]["customer"]}' if waiting else 'nothing waiting')
    elif a.expect != len(waiting):
        raise Stop(f'--expect {a.expect}, but {len(waiting)} are waiting: check the folder, then give that number')
    sent = failed = 0
    for t in waiting:
        row = {'template': template, 'mobile': t['mobile'], 'email': t['email'],
               'job_addresses': ' | '.join(t['job_addresses']), 'customer': t['customer'], 'content': t['content']}
        status, answer = post(token, {'sender': sender, 'destination': t['mobile'], 'content': t['content']})
        stamp = now().isoformat(timespec='seconds')
        if status in (200, 201):
            mid = (answer.get('messageid') or answer.get('messageId') or '') if isinstance(answer, dict) else ''
            append_log(a.texts_log, {**row, 'time': stamp, 'result': 'sent', 'message_id': mid,
                                     'detail': json.dumps(answer)[:300]})
            note_credits(credits_log, answer, 'send', stamp)
            sent += 1
            print(f'{sent + failed} of {len(waiting)}: sent to {t["customer"]}, {t["mobile"]}')
        else:
            append_log(a.texts_log, {**row, 'time': stamp, 'result': 'failed', 'detail': f'HTTP {status}: {answer}'[:300]})
            failed += 1
            print(f'{sent + failed} of {len(waiting)}: FAILED, HTTP {status}: {answer}')
            if status in (401, 402, 403):
                raise Stop(f'The SMS Works refused the account (HTTP {status}): stopped after {sent} sent. '
                           'Nothing more was tried; run the same command again once it is put right')
        sleep(1)
    print(f'Done: {sent} sent, {failed} failed. The log is {a.texts_log}.')
    say_credits(credits_log)
    n = write_for_jade(a.folder, a.texts_log, texts)
    print(f'For Jade, the {n} texted by mobile number: {Path(a.folder) / "for-jade.txt"}')
    return 0


def main(argv=None, imap_factory=replies.connect, password_reader=send.keychain_password, post=post_text,
         sleep=time.sleep, now=datetime.now, today=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--settings', default=str(HERE / 'settings.local.json'))
    p.add_argument('--texts-log', default=str(HERE / 'texts-log.csv'))
    p.add_argument('--replies-log', default=str(HERE / 'replies-log.csv'))
    sub = p.add_subparsers(dest='stage', required=True)
    pp = sub.add_parser('prepare', help='write a folder of texts; sends nothing')
    pp.add_argument('--export', help='a Gas Service Due export (default: the newest)')
    pp.add_argument('--max-export-age', type=int, default=2, metavar='DAYS')
    pp.add_argument('--days', type=int, default=3, help='days after the email before a text (default 3)')
    pp.add_argument('--template', default='service-to-summer')
    pp.add_argument('--log', default=str(HERE / 'sent-log.csv'))
    pp.add_argument('--out', help='the new folder (default out/texts-<today>)')
    pp.add_argument('--out-root', default=str(HERE / 'out'))
    pp.add_argument('--replies-out', default=str(HERE / 'out' / 'replies'))
    pp.add_argument('--earlier-export', default=str(prepare.STOPGAP_EXPORT))
    sp = sub.add_parser('send', help='send a prepared folder')
    sp.add_argument('folder')
    sp.add_argument('--test', action='store_true')
    sp.add_argument('--send', action='store_true')
    sp.add_argument('--expect', type=int)
    sp.add_argument('--sender', help='in place of settings sms_sender, for this run only')
    sp.add_argument('--first', action='store_true', help='with --send: only the first text waiting, logged')
    a = p.parse_args(argv)
    today = today or date.today()
    try:
        settings = send.load_settings(a.settings)
        if a.stage == 'prepare':
            a.earlier_export = None if a.earlier_export.lower() == 'none' else a.earlier_export
            imap = imap_factory(settings, password_reader(settings['keychain_service'], settings['from_address']))
            try:
                lines = run_prepare(imap, a, settings, today)
            finally:
                try:
                    imap.logout()
                except Exception:  # noqa: BLE001 - logging out is a courtesy
                    pass
            print('\n'.join(lines))
            return 0
        if a.test and a.send:
            p.error('--test or --send, not both')
        if a.first and not a.send:
            p.error('--first goes with --send')
        if a.send and a.expect is None and not a.first:
            p.error('--send needs --expect N, the number waiting (or --first, for the first one only)')
        missing = [k for k in SMS_NEEDED if not settings.get(k)]
        if missing:
            raise Stop('settings.local.json has no ' + ', '.join(missing))
        token = '' if not (a.test or a.send) else password_reader(settings['sms_keychain_service'],
                                                                  settings['sms_account'])
        return run_send(a, settings, token, post, sleep, now)
    except (Stop, send.Stop) as e:
        print(f'STOPPED: {e}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
