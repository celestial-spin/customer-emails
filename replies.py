#!/usr/bin/env python3
"""Who has replied to the emails, with what GES needs to find each record.

  python3 replies.py                 # reads the office mailbox; changes nothing in it

Phil, 7 December 2026: a reply shows Jade only the customer's email address,
and GES cannot be searched by email address; a name alone can be ambiguous.
So this lists each reply with the customer's name, job address, service date
and due date. It also says whether the due date in the newest export has
moved, so a yes that was missed shows up, and a reply that said no is known
(the reminder texts, later, leave out everyone who replied).

1. Reads sent-log.csv: every property emailed with the template (as
   conversion.py does: each property once, from its first email).
2. Logs in to the office mailbox by IMAP (Zoho; IMAP Access turned on by Phil,
   6 December 2026) with the same address and Keychain password send.py uses.
   Every folder is opened read-only and messages are read with BODY.PEEK, so
   nothing is marked as read, moved or deleted. Every folder is searched except
   Sent, Drafts and Templates: Zoho files some mail into Notification and
   Newsletter by itself, and Jade may archive, snooze or delete a reply.
3. Takes every message since the first email was sent and matches it:
   - by sender, to a customer emailed. Google's gmail.com and googlemail.com are
     the same mailbox, and Gmail ignores dots and anything after a + in the name
     (a customer emailed at one replied from the other, 6 December 2026). A
     message from a customer before their email was sent is not a reply.
   - otherwise by subject: a message whose subject, less Re:/Fwd:, is one the
     tool sent, from an address it did not email (a partner's, a work address).
     Listed for Phil or Jade to match by hand.
4. For each reply: the first lines the customer wrote (above the quoted
   email), and each property's name, job address, service date and due date,
   and its due date in the newest export (with the stop-gap for GES's bug, as
   conversion.py reads it).
5. Writes out/replies/ (kept out of git): replies.csv (one row per reply and
   property) and summary.txt, in four parts: replied, due date not changed
   (to do: a yes to enter, or a no or question to answer); replied, changed;
   replies from addresses not emailed; and no reply yet. Each property shows
   the day it was texted, if it was (texts-log.csv, written by texts.py).
   A property whose email in GES is the office's own address is listed apart:
   the email went to the office, and the office's own messages are never a
   reply (11 December 2026: one was, and was taken for the customer's).
6. Adds every reply not recorded before to replies-log.csv (kept out of git;
   never delete it): a lasting record of who replied, when and what they said,
   kept even if the email is later deleted from the mailbox (Phil, 10 December
   2026: keep a record of who has been texted and who has replied).
"""
import argparse
import csv
import email
import imaplib
import json
import re
import sys
from datetime import date, datetime
from email.header import decode_header, make_header
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path

import conversion
import prepare
import send
from prepare import Stop

HERE = Path(__file__).resolve().parent
SKIPPED = {'sent', 'drafts', 'templates'}
IMAP_HOST, IMAP_PORT = 'imappro.zoho.eu', 993
GMAIL = ('gmail.com', 'googlemail.com')
COLS = ['part', 'reply_date', 'folder', 'reply_from', 'reply_subject', 'reply_text', 'customer', 'email',
        'job_address', 'serviced', 'original_due', 'new_month', 'ges_due_now', 'ges_kind', 'texted']
OFFICE_ITSELF = "emailed at the office's own address"
REPLIES_LOG_COLS = ['recorded', 'part', 'reply_date', 'reply_from', 'reply_subject', 'reply_text', 'customer',
                    'email', 'job_address', 'texted']


def mailbox_key(address):
    """The mailbox an address delivers to: Gmail's aliases made one."""
    a = (address or '').strip().lower()
    local, _, domain = a.rpartition('@')
    if domain in GMAIL:
        local, domain = local.split('+')[0].replace('.', ''), 'gmail.com'
    return f'{local}@{domain}'


def bare_subject_text(subject):
    """The subject less any Re:, Fwd: in front, as written."""
    s = ' '.join((subject or '').split())
    while True:
        cut = re.sub(r'^(re|fwd?|aw)\s*:\s*', '', s, flags=re.I)
        if cut == s:
            return s
        s = cut


def bare_subject(subject):
    return bare_subject_text(subject).lower()


def text_of(header):
    return str(make_header(decode_header(header or '')))


def plain_text(msg):
    for kind in ('text/plain', 'text/html'):
        for part in msg.walk():
            if part.get_content_type() == kind and not part.get_filename():
                raw = part.get_payload(decode=True) or b''
                text = raw.decode(part.get_content_charset() or 'utf-8', 'replace')
                if kind == 'text/html':
                    text = re.sub(r'<br\s*/?>|</p>|</div>', '\n', text, flags=re.I)
                    text = re.sub(r'<[^>]+>', '', text)
                return text
    return ''


def new_text(body, limit=300):
    """What the customer wrote, above the email they are replying to."""
    lines = body.splitlines()
    kept = []
    for i, line in enumerate(lines):
        s = line.strip()
        ahead = []  # Gmail splits "On <date>, <name> wrote:" over lines, but not over a blank one
        for x in lines[i:i + 4]:
            if not x.strip():
                break
            ahead.append(x.strip())
        ahead = ' '.join(ahead)
        ahead = ahead if re.search(r'\d.*wrote', ahead) else ''
        if (s.startswith('>') or s.startswith('-----Original Message') or s.startswith('From:')
                or set(s) == {'_'} or (s.startswith('On ') and 'wrote' in ahead)):
            break
        if s:
            kept.append(s)
    text = ' / '.join(kept)
    return text if len(text) <= limit else text[:limit - 1] + '…'


def folders(imap):
    names = []
    for line in imap.list()[1]:
        line = line.decode() if isinstance(line, bytes) else line
        m = re.search(r'"([^"]*)"\s*$', line) or re.search(r'(\S+)\s*$', line)
        if m and m.group(1).lower() not in SKIPPED:
            names.append(m.group(1))
    return names


def fetch_part(imap, msg_id, what):
    data = imap.fetch(msg_id, f'(BODY.PEEK[{what}])')[1]
    return next(x[1] for x in data if isinstance(x, tuple))


def read_mailbox(imap, since):
    """Every message since the date, every folder but the skipped: header fields and a way to the body."""
    out = []
    for folder in folders(imap):
        imap.select(f'"{folder}"', readonly=True)
        ids = imap.search(None, 'SINCE', since.strftime('%d-%b-%Y'))[1][0].split()
        for i in ids:
            h = email.message_from_bytes(fetch_part(imap, i, 'HEADER.FIELDS (FROM DATE SUBJECT)'))
            try:
                when = parsedate_to_datetime(h['Date'])
            except (TypeError, ValueError):
                when = None
            out.append({'folder': folder, 'id': i, 'from': parseaddr(text_of(h['From']))[1],
                        'from_shown': text_of(h['From']), 'subject': text_of(h['Subject']), 'when': when})
    return out


def customers_by_email(out_root):
    """Customer names from the prepared folders' messages.json, by mailbox."""
    names = {}
    for path in sorted(Path(out_root).glob('*/messages.json')):
        try:
            msgs = json.loads(path.read_text(encoding='utf-8')).get('messages', [])
        except (OSError, ValueError):
            continue
        for m in msgs:
            names.setdefault(mailbox_key(m.get('email')), m.get('customer', ''))
    return names


def match(messages, props, subjects, own=''):
    """(replies by mailbox, replies from addresses not emailed). own: the office address, never a reply."""
    first_sent = {}
    for p in props:
        k = mailbox_key(p['email'])
        first_sent[k] = min(first_sent.get(k, p['sent_at']), p['sent_at'])
    by_sender, by_subject = {}, []
    for m in messages:
        k = mailbox_key(m['from'])
        if own and k == mailbox_key(own):
            continue  # the office's own email is never a customer's reply (11 December 2026)
        if k in first_sent:
            if m['when'] is None or local(m['when']) >= first_sent[k]:
                by_sender.setdefault(k, []).append(m)
        elif bare_subject(m['subject']) in subjects and k != mailbox_key(own):
            by_subject.append(m)
    return by_sender, by_subject


def local(when):
    """A dated header's time as this Mac's local time, as sent-log.csv records it."""
    return when.astimezone().replace(tzinfo=None) if when.tzinfo else when


def texted_on(log_path, template):
    """Job address key -> when it was texted (texts-log.csv, written by texts.py)."""
    on = {}
    if log_path and Path(log_path).exists():
        with open(log_path, newline='', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if r['template'] == template and r['result'] == 'sent':
                    for a in r['job_addresses'].split(' | '):
                        on.setdefault(conversion.key(a), datetime.fromisoformat(r['time']))
    return on


def record_replies(log_path, rows, recorded):
    """Adds each reply not already in replies-log.csv to it; returns how many were added."""
    def key(r):
        return r['reply_from'], r['reply_date'], r['reply_subject'], r.get('job_address', '')
    seen = set()
    if Path(log_path).exists():
        with open(log_path, newline='', encoding='utf-8') as f:
            seen = {key(r) for r in csv.DictReader(f)}
    new = [r for r in rows if r['part'].startswith('repl') and key(r) not in seen]
    if new:
        first = not Path(log_path).exists()
        with open(log_path, 'a', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=REPLIES_LOG_COLS, extrasaction='ignore')
            if first:
                w.writeheader()
            w.writerows({**r, 'recorded': recorded} for r in new)
    return len(new)


def run(imap, log_path, template, export, out_dir, out_root, earlier_export=None, today=None, own='',
        replies_log=None, texts_log=None):
    """replies_log and texts_log: None in tests, so nothing is read or written outside them."""
    today = today or date.today()
    texted = texted_on(texts_log, template)
    sent, _ = conversion.read_sent(log_path, template)
    times, subjects = {}, set()
    with open(log_path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['template'] == template and r['result'] == 'sent':
                subjects.add(bare_subject(r['subject']))
                for a in r['job_addresses'].split(' | '):
                    times.setdefault(conversion.key(a), datetime.fromisoformat(r['time']))
    for p in sent:
        p['sent_at'] = times[conversion.key(p['job_address'])]
    rows = prepare.read_export(export)
    fixes = prepare.stopgap_dates(rows, prepare.read_earlier(earlier_export), today)[0] if earlier_export else {}
    props = conversion.classify(sent, rows, fixes)
    names = customers_by_email(out_root)

    since = min((p['sent_at'] for p in props), default=datetime.combine(today, datetime.min.time())).date()
    messages = read_mailbox(imap, since) if props else []
    by_sender, by_subject = match(messages, props, subjects, own)
    for m in [x for v in by_sender.values() for x in v] + by_subject:
        imap.select(f'"{m["folder"]}"', readonly=True)
        m['text'] = new_text(plain_text(email.message_from_bytes(fetch_part(imap, m['id'], ''))))

    def prop_row(p):
        return {'customer': names.get(mailbox_key(p['email']), ''), 'email': p['email'],
                'job_address': p['job_address'],
                'serviced': prepare.serviced(p['original'].strftime('%d/%m/%Y')),
                'original_due': f"{p['original']:%a %d/%m/%Y}", 'new_month': p['new_month'],
                'ges_due_now': (datetime.strptime(p['now'], '%Y-%m-%d').strftime('%d/%m/%Y') if p['now'] else '-')
                + (' (stop-gap)' if p.get('stopgap') else ''),
                'ges_kind': p['kind'],
                'texted': (f"{texted[conversion.key(p['job_address'])]:%d/%m/%Y}"
                           if conversion.key(p['job_address']) in texted else '')}

    def reply_row(m):
        return {'reply_date': f"{local(m['when']):%a %d/%m/%Y %H:%M}" if m['when'] else '?', 'folder': m['folder'],
                'reply_from': m['from_shown'], 'reply_subject': m['subject'], 'reply_text': m['text']}

    out = []
    for p in props:
        for m in sorted(by_sender.get(mailbox_key(p['email']), []), key=lambda m: m['when'] or datetime.min):
            part = 'replied, changed' if p['kind'] in conversion.COUNTED else 'replied, not changed'
            out.append({'part': part, **reply_row(m), **prop_row(p)})
    for m in by_subject:
        out.append({'part': 'reply from an address not emailed', **reply_row(m)})
    for p in props:
        if own and mailbox_key(p['email']) == mailbox_key(own):
            out.append({'part': OFFICE_ITSELF, **prop_row(p)})
        elif mailbox_key(p['email']) not in by_sender:
            out.append({'part': 'no reply yet', **prop_row(p)})

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / 'replies.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore')
        w.writeheader()
        w.writerows(out)

    added = record_replies(replies_log, out, f'{today:%Y-%m-%d}') if replies_log else 0
    n_texted = sum(conversion.key(p['job_address']) in texted for p in props)
    lines = [f'Replies, read {today:%d %B %Y} (template {template}); due dates in GES from {Path(export).name}',
             f'Properties emailed: {len(props)}; customers who replied: {len(by_sender)}; '
             f'replies from addresses not emailed: {len(by_subject)}; properties texted: {n_texted}']
    if replies_log:
        lines.append(f'New replies added to {Path(replies_log).name}: {added}')
    lines.append('')
    heads = {'replied, not changed': 'REPLIED, DUE DATE NOT CHANGED IN GES: a yes to enter, or a no or question to answer',
             'replied, changed': 'REPLIED, DUE DATE ALREADY CHANGED',
             'reply from an address not emailed': 'REPLIES FROM AN ADDRESS NOT EMAILED: match by hand',
             'no reply yet': 'NO REPLY YET',
             OFFICE_ITSELF: "EMAILED AT THE OFFICE'S OWN ADDRESS (in GES as the customer's): they did not get it; "
                            "Jade puts their own address in GES, then they are emailed again"}
    for part, head in heads.items():
        rows_ = [r for r in out if r['part'] == part]
        lines.append(f'{head}: {len(rows_) or "none"}')
        for r in rows_:
            if part != 'reply from an address not emailed':
                lines.append(f"  {r['customer'] or '?'} | {r['job_address']} | serviced {r['serviced']} | "
                             f"due {r['original_due']} | in GES now {r['ges_due_now']} | move to {r['new_month']}"
                             + (f" | texted {r['texted']}" if r.get('texted') else ''))
            if part not in ('no reply yet', OFFICE_ITSELF):
                lines.append(f"    {r['reply_date']}, {r['folder']}, from {r['reply_from']}: {r['reply_subject']}")
                lines.append(f"    \"{r['reply_text']}\"")
        lines.append('')
    (out_dir / 'summary.txt').write_text('\n'.join(lines), encoding='utf-8')
    return lines


def connect(settings, password):
    imap = imaplib.IMAP4_SSL(settings.get('imap_host', IMAP_HOST), int(settings.get('imap_port', IMAP_PORT)),
                             timeout=60)
    try:
        imap.login(settings['from_address'], password)
    except imaplib.IMAP4.error as e:
        raise Stop(f'Zoho refused the mailbox login ({e}). If it says IMAP is not enabled: Zoho Mail, '
                   'Settings, Mail Accounts, the office address, IMAP, tick IMAP Access, Save.')
    return imap


def main(argv=None, imap_factory=connect, password_reader=send.keychain_password):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--export', help='a Gas Service Due export (default: the newest)')
    p.add_argument('--template', default='service-to-summer')
    p.add_argument('--log', default=str(HERE / 'sent-log.csv'))
    p.add_argument('--out', default=str(HERE / 'out' / 'replies'))
    p.add_argument('--settings', default=str(HERE / 'settings.local.json'))
    p.add_argument('--replies-log', default=str(HERE / 'replies-log.csv'))
    p.add_argument('--texts-log', default=str(HERE / 'texts-log.csv'))
    p.add_argument('--earlier-export', default=str(prepare.STOPGAP_EXPORT),
                   help="the stop-gap for GES's due-date bug; none to stop it")
    a = p.parse_args(argv)
    earlier = None if a.earlier_export.lower() == 'none' else a.earlier_export
    try:
        if not Path(a.log).exists():
            raise Stop(f'no sent log at {a.log}: nothing has been sent')
        settings = json.loads(Path(a.settings).read_text(encoding='utf-8'))
        export = Path(a.export) if a.export else conversion.newest_export(prepare.EXPORTS)
        imap = imap_factory(settings, password_reader(settings['keychain_service'], settings['from_address']))
        try:
            lines = run(imap, a.log, a.template, export, a.out, HERE / 'out', earlier_export=earlier,
                        own=settings['from_address'], replies_log=a.replies_log, texts_log=a.texts_log)
        finally:
            try:
                imap.logout()
            except Exception:  # noqa: BLE001 - logging out is a courtesy
                pass
    except Stop as e:
        print(f'STOPPED: {e}', file=sys.stderr)
        return 1
    print('\n'.join(lines))
    print(f'Saved: {Path(a.out) / "summary.txt"} and replies.csv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
