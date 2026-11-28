#!/usr/bin/env python3
"""Send the emails prepare.py made, from AHS's Zoho Mail mailbox.

Three ways to run it, from this folder:

  python3 send.py out/<folder>
      Sends nothing. Says how many emails the folder holds, how many have
      already been sent, and how many a real send would send now.

  python3 send.py out/<folder> --test
      Sends the folder's first email to the From address only (the office
      mailbox), its subject starting "[TEST]", to see it as a customer will.
      Nothing is written to the sent log.

  python3 send.py out/<folder> --send --expect 39
      Sends every email in the folder that the sent log does not already hold,
      one at a time, pausing between them: Zoho limits a mailbox to between 50
      and 500 emails an hour to outside addresses, the figure set by Zoho
      (its limits page, read 28 November 2026). --expect must equal the number
      waiting to be sent, so the set sent is the set that was read.

Each email is written to sent-log.csv (kept out of git) the moment Zoho accepts
it, so a run that stops part way can be run again and nobody gets it twice.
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
LOG_COLS = ['time', 'template', 'email', 'subject', 'result', 'detail']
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
    return data['template'], data['messages']


def already_sent(log_path, template):
    if not log_path.exists():
        return set()
    with open(log_path, newline='', encoding='utf-8') as f:
        return {r['email'].lower() for r in csv.DictReader(f)
                if r['template'] == template and r['result'] == 'sent'}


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


def send_all(todo, template, settings, password, log, pause, smtp_factory, sleep):
    """Send each waiting email; return the number that failed."""
    server = connect(settings, password, smtp_factory)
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
                             'template': template, 'email': m['email'], 'subject': m['subject'],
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
    p.add_argument('--expect', type=int, help='with --send: the number waiting to be sent')
    p.add_argument('--pause', type=float, default=75, help='seconds between emails (default 75)')
    p.add_argument('--settings', default=str(HERE / 'settings.local.json'))
    p.add_argument('--log', default=str(HERE / 'sent-log.csv'))
    a = p.parse_args(argv)
    try:
        settings = load_settings(a.settings)
        template, messages = load_messages(a.folder)
        log = Path(a.log)
        done = already_sent(log, template)
        todo = [m for m in messages if m['email'].lower() not in done]
        print(f'{len(messages)} emails in {a.folder}: {len(messages) - len(todo)} already sent, '
              f'{len(todo)} waiting.')
        if a.test:
            if not messages:
                raise Stop('the folder holds no emails')
            m = messages[0]
            server = connect(settings, password_reader(settings['keychain_service'], settings['from_address']),
                             smtp_factory)
            try:
                server.send_message(build(settings, settings['from_address'], '[TEST] ' + m['subject'], m['body']))
            finally:
                quit_quietly(server)
            print(f'Test sent to {settings["from_address"]}: the email made from line '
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
        password = password_reader(settings['keychain_service'], settings['from_address'])
        failed = send_all(todo, template, settings, password, log, a.pause, smtp_factory, sleep)
        print(f'Done: {len(todo) - failed} sent, {failed} failed. The log is {log}.')
        return 1 if failed else 0
    except Stop as e:
        print(f'STOPPED: {e}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
