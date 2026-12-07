#!/usr/bin/env python3
"""Send the emails prepare.py made, from AHS's Zoho Mail mailbox.

Three ways to run it, from this folder:

  python3 send.py out/<folder>
      Sends nothing. Says how many emails the folder holds, how many have
      already been sent, and how many a real send would send now.

  python3 send.py out/<folder> --test
      Sends the folder's first email to the From address only (the office
      mailbox), its subject starting "[TEST]", to see it as a customer will.
      Nothing is written to the sent log. Add --test-to ADDRESS to send it to
      that address instead (Phil's own, say, to see it in another mail app).

  python3 send.py out/<folder> --send --expect 39
      Sends every email in the folder that the sent log does not already hold,
      one at a time, pausing between them: Zoho limits a mailbox to between 50
      and 500 emails an hour to outside addresses, the figure set by Zoho
      (its limits page, read 28 November 2026). --expect must equal the number
      waiting to be sent, so the set sent is the set that was read.

Before a real send, the folder's due dates are checked: they must span at most
7 days (Phil, 2 December 2026, so Jade is not swamped with calls), and must not
overlap dates another folder has already sent with the same template, unless
the folder was prepared with --allow-overlap (the override). When the
send starts, the range is written to dates-log.csv (kept out of git; never
delete it), which is how prepare.py knows which due dates are done. A folder
prepared before 2 December 2026 holds no dates and must be prepared again.

Each email in the folder also carries its properties' due dates as the export
gave them when it was prepared (due_dates), and the sent log keeps them: they
are the dates conversion.py counts a reschedule against. A folder prepared
before 6 December 2026 has none and must be prepared again before a real send.

Each email is written to sent-log.csv (kept out of git) the moment Zoho accepts
it, with the properties it was about (job_addresses), so a customer with a
second property due in a later week still gets an email for that one. An email
counts as sent once every property it names is in the log under that address.
It is written so a run that stops part way can be run again and nobody gets it twice.
An address Zoho refuses is logged as failed and the run carries on. Any other
refusal, such as Zoho's hourly limit, logs that email as failed and stops the
run; running it again later sends the rest. A refused login stops it at once.
The progress lines name no customer. The password is read from the macOS
Keychain, never from a file. Settings come from settings.local.json (kept out
of git): from_address, from_name, smtp_host, smtp_port, keychain_service.
"""
import argparse
import csv
import json
import os
import smtplib
import ssl
import subprocess
import sys
import time
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG_COLS = ['time', 'template', 'email', 'job_addresses', 'due_dates', 'subject', 'result', 'detail']
DATES_COLS = ['time', 'template', 'due_from', 'due_to', 'folder', 'waiting']
MAX_DAYS = 7
NEEDED = ['from_address', 'from_name', 'smtp_host', 'smtp_port', 'keychain_service']


class Stop(Exception):
    """A failed precondition or a refusal: the run stops with exit code 1."""


def load_settings(path):
    path = Path(path)
    if not path.exists():
        raise Stop(f'no settings file at {path}')
    settings = json.loads(path.read_text(encoding='utf-8'))
    missing = [k for k in NEEDED if not settings.get(k)]
    if missing:
        raise Stop('the settings file has no ' + ', '.join(missing))
    return settings


def load_messages(folder):
    path = Path(folder) / 'messages.json'
    if not path.exists():
        raise Stop(f'{path} not found; run prepare.py first')
    data = json.loads(path.read_text(encoding='utf-8'))
    return data['template'], data['messages'], data


def check_dates(data, folder, dates_log):
    """Stop unless the folder's due dates are one week at most and not sent from another folder."""
    if data.get('only_email'):
        return
    if not data.get('due_from') or not data.get('due_to'):
        raise Stop(f'{folder} does not record its due dates (prepared before 2 December 2026); '
                   'prepare it again')
    short = [m['export_line'] for m in data['messages']
             if len(m.get('due_dates') or []) != len(m.get('job_addresses') or [])]
    if short:
        raise Stop(f'{folder} has emails without each property\'s due date (export lines {short[:5]}; '
                   'prepared before 6 December 2026); prepare it again')
    d_from = datetime.strptime(data['due_from'], '%Y-%m-%d').date()
    d_to = datetime.strptime(data['due_to'], '%Y-%m-%d').date()
    days = (d_to - d_from).days + 1
    if days > MAX_DAYS:
        raise Stop(f'{folder} covers {days} days of due dates; one send covers at most {MAX_DAYS}')
    if not dates_log.exists():
        return
    here = Path(folder).resolve().name
    with open(dates_log, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['template'] != data['template'] or r['folder'] == here or data.get('allow_overlap'):
                continue
            a = datetime.strptime(r['due_from'], '%Y-%m-%d').date()
            b = datetime.strptime(r['due_to'], '%Y-%m-%d').date()
            if a <= d_to and d_from <= b:
                raise Stop(f'due dates {a:%d %B %Y} to {b:%d %B %Y} were already sent from {r["folder"]} '
                           f'on {r["time"][:10]}; nothing sent')


def append_dates(dates_log, data, folder, waiting):
    new = not dates_log.exists()
    with open(dates_log, 'a', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=DATES_COLS)
        if new:
            w.writeheader()
        w.writerow({'time': datetime.now().isoformat(timespec='seconds'), 'template': data['template'],
                    'due_from': data.get('due_from', ''), 'due_to': data.get('due_to', ''),
                    'folder': Path(folder).resolve().name, 'waiting': waiting})
        f.flush()
        os.fsync(f.fileno())


def already_sent(log_path, template):
    """The (email, property) pairs sent with this template."""
    if not log_path.exists():
        return set()
    with open(log_path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != LOG_COLS:
            raise Stop(f'{log_path} has columns {reader.fieldnames}, not {LOG_COLS}; nothing sent')
        return {(r['email'].lower(), a) for r in reader
                if r['template'] == template and r['result'] == 'sent'
                for a in r['job_addresses'].split(' | ')}


def is_sent(m, done):
    return all((m['email'].lower(), a) in done for a in m.get('job_addresses') or [''])


def append_log(log_path, row):
    new = not log_path.exists()
    with open(log_path, 'a', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=LOG_COLS)
        if new:
            w.writeheader()
        w.writerow(row)
        f.flush()
        os.fsync(f.fileno())


def keychain_password(service, account):
    r = subprocess.run(['security', 'find-generic-password', '-s', service, '-a', account, '-w'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise Stop(f'no password in the Keychain under the name "{service}" for {account}')
    return r.stdout.rstrip('\n')


def build(settings, to, subject, body):
    m = EmailMessage()
    m['From'] = formataddr((settings['from_name'], settings['from_address']))
    m['To'] = to
    m['Subject'] = subject
    m['Date'] = formatdate(localtime=True)
    m['Message-ID'] = make_msgid(domain=settings['from_address'].split('@')[1])
    m.set_content(body)
    return m


def connect(settings, password, smtp_factory):
    server = smtp_factory(settings['smtp_host'], int(settings['smtp_port']),
                          context=ssl.create_default_context(), timeout=60)
    try:
        server.login(settings['from_address'], password)
    except smtplib.SMTPAuthenticationError as e:
        server.close()
        raise Stop(f'Zoho refused the login: {e}')
    return server


def quit_quietly(server):
    try:
        server.quit()
    except smtplib.SMTPException:
        pass


def send_all(todo, template, settings, password, log, pause, smtp_factory, sleep, started=None):
    """Send each waiting email; return the number that failed. started() runs once Zoho accepts the login."""
    server = connect(settings, password, smtp_factory)
    if started:
        started()
    failed = 0
    try:
        for i, m in enumerate(todo, start=1):
            if i > 1:
                sleep(pause)
            msg = build(settings, m['email'], m['subject'], m['body'])
            stop_after = None
            try:
                try:
                    server.send_message(msg)
                except smtplib.SMTPServerDisconnected:
                    quit_quietly(server)
                    server = connect(settings, password, smtp_factory)
                    server.send_message(msg)
                result, detail = 'sent', ''
            except smtplib.SMTPRecipientsRefused as e:
                result, detail = 'failed', f'address refused: {e}'[:300]
            except smtplib.SMTPException as e:
                result, detail = 'failed', f'{type(e).__name__}: {e}'[:300]
                stop_after = f'Zoho refused email {i} of {len(todo)} ({detail}); the rest were not sent. Run again later to send them.'
            append_log(log, {'time': datetime.now().isoformat(timespec='seconds'),
                             'template': template, 'email': m['email'],
                             'job_addresses': ' | '.join(m.get('job_addresses') or ['']),
                             'due_dates': ' | '.join(m.get('due_dates') or []),
                             'subject': m['subject'],
                             'result': result, 'detail': detail})
            print(f'{i} of {len(todo)}: {result}', flush=True)
            if result == 'failed':
                failed += 1
            if stop_after:
                raise Stop(stop_after)
    finally:
        quit_quietly(server)
    return failed


def main(argv=None, smtp_factory=smtplib.SMTP_SSL, password_reader=keychain_password,
         sleep=time.sleep):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('folder', help='the folder prepare.py wrote')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--test', action='store_true', help='send the first email to the From address only')
    mode.add_argument('--send', action='store_true', help='send to the customers')
    p.add_argument('--test-to', help='with --test: send it to this address instead of the office mailbox')
    p.add_argument('--expect', type=int, help='with --send: the number waiting to be sent')
    p.add_argument('--pause', type=float, default=75, help='seconds between emails (default 75)')
    p.add_argument('--settings', default=str(HERE / 'settings.local.json'))
    p.add_argument('--log', default=str(HERE / 'sent-log.csv'))
    p.add_argument('--dates-log', default=str(HERE / 'dates-log.csv'))
    a = p.parse_args(argv)
    if a.test_to and not a.test:
        p.error('--test-to goes with --test')
    try:
        settings = load_settings(a.settings)
        template, messages, data = load_messages(a.folder)
        log = Path(a.log)
        done = already_sent(log, template)
        todo = [m for m in messages if not is_sent(m, done)]
        print(f'{len(messages)} emails in {a.folder}: {len(messages) - len(todo)} already sent, '
              f'{len(todo)} waiting.')
        if a.test:
            if not messages:
                raise Stop('the folder holds no emails')
            m = messages[0]
            to = a.test_to or settings['from_address']
            server = connect(settings, password_reader(settings['keychain_service'], settings['from_address']),
                             smtp_factory)
            try:
                server.send_message(build(settings, to, '[TEST] ' + m['subject'], m['body']))
            finally:
                quit_quietly(server)
            print(f'Test sent to {to}: the email made from line '
                  f'{m["export_line"]} of the export. Nothing logged.')
            return 0
        if not a.send:
            print('Nothing sent. Add --test to send one to the office mailbox, or --send --expect N.')
            return 0
        if a.expect is None:
            raise Stop('--send needs --expect N, the number you expect to send')
        if a.expect != len(todo):
            raise Stop(f'--expect {a.expect}, but {len(todo)} are waiting; nothing sent')
        if not todo:
            print('Nothing to send.')
            return 0
        dates_log = Path(a.dates_log)
        check_dates(data, a.folder, dates_log)
        password = password_reader(settings['keychain_service'], settings['from_address'])
        started = None if data.get('only_email') else lambda: append_dates(dates_log, data, a.folder, len(todo))
        failed = send_all(todo, template, settings, password, log, a.pause, smtp_factory, sleep, started)
        print(f'Done: {len(todo) - failed} sent, {failed} failed. The log is {log}.')
        return 1 if failed else 0
    except Stop as e:
        print(f'STOPPED: {e}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
