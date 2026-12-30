"""Keeps the digest to one post per edition, and asks once for an edition that did not come.

python3 gate.py arm                 make this thread the one that delivers
python3 gate.py begin morning       GO, or the reason to stop (also: evening)
python3 gate.py publish KEY         GO exactly once per edition; KEY is e.g. 2027-05-14-morning
python3 gate.py resume KEY          GO once, only after the watch asked for the edition again
python3 gate.py reply MESSAGE_ID    GO once per message of yours, before anything is written
python3 gate.py watch               for a timer outside T3 Code; never writes an edition itself

Times are this computer's local time, the same clock T3 Code schedules by.
"""
from contextlib import closing
import datetime as dt
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys

PRIVATE = Path(__file__).resolve().parent/'private'
HOME = Path(os.environ.get('T3CODE_HOME') or Path.home()/'.t3')
T3 = shutil.which('t3') or str(Path.home()/'.t3/bin/t3')  # timers start with a short PATH
LAST = 23*60+50  # an evening edition is not started after 23:50


def minutes(clock):
    if not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d',clock):
        raise SystemExit(f'config.json: write the time as HH:MM, not {clock}')
    return int(clock[:2])*60+int(clock[3:])


def load(private):
    conf = json.loads((private/'config.json').read_text(encoding='utf-8'))
    morning,evening = (minutes(conf[slot]['time']) for slot in ('morning','evening'))
    if evening-morning<240 or evening>22*60:
        raise SystemExit('config.json: the evening edition comes at least 4 hours after the morning one and by 22:00')
    return conf


def due(now, conf):
    """The edition whose window is open. The morning's closes two hours before the evening edition."""
    clock = now.hour*60+now.minute
    morning,evening = (minutes(conf[slot]['time']) for slot in ('morning','evening'))
    if morning<=clock<evening-120:
        return 'morning'
    if evening<=clock<LAST:
        return 'evening'


def once(path, content=''):
    """Create the file. False if it is already there, also when two processes try at the same moment."""
    try:
        with path.open('x',encoding='utf-8') as out:
            out.write(content+'\n')
        return True
    except FileExistsError:
        return False


def claim(root, step):
    if step=='begin':
        return not (root/'publish').exists() and once(root/'begin')
    if step=='resume':
        return (root/'retry').exists() and not (root/'publish').exists() and once(root/'resume')
    if step=='publish':
        return any((root/k).exists() for k in ('begin','resume')) and once(root/'publish')
    return False


def switched_off(thread, slot, day, db=HOME/'userdata/statev2.sqlite'):
    """True when the edition's scheduled task was disabled, deleted or not meant for this weekday.

    The t3 command cannot list scheduled tasks, so this reads T3 Code's own database, read-only.
    If a later version changes it, the watch goes on without this check.
    """
    try:
        with closing(sqlite3.connect(f'file:{db}?mode=ro',uri=True,timeout=10)) as conn:
            rows = conn.execute('select schedule_json from scheduled_tasks where thread_id=? and enabled=1 and prompt=?',
                                (thread,f'Read RUN.md and run {slot}.')).fetchall()
        days = [json.loads(raw).get('weekdays') for raw, in rows]
    except (sqlite3.Error,ValueError,AttributeError):
        return False
    return not any(not d or day.isoweekday()%7 in d for d in days)  # Sunday is 0


def show(thread):
    return json.loads(subprocess.check_output([T3,'thread','show',thread,'--json','--messages','60'],timeout=25))


def send(thread, message):
    subprocess.run([T3,'thread','send',thread,message,'--fresh','--json'],timeout=25,check=True,stdout=subprocess.DEVNULL)


def watch(root, key, thread, now, conf, info, send=send):
    if (root/'confirmed').exists():
        return 'confirmed'
    slot = key[11:]
    since = now.hour*60+now.minute-minutes(conf[slot]['time'])
    if since<35:
        return 'early'
    t = info['thread']
    if (info.get('error') or t.get('activeRunId') or t.get('archived') or t.get('pendingRequestCount')
        or t.get('status') not in ('idle','completed','failed','interrupted','cancelled')):
        if since>=90:
            once(root/'check-needed','The thread was still busy 90 minutes after the hour. It may be waiting for an approval.')
        return 'busy'
    if (root/'publish').exists():
        first = f"{conf[slot]['title']} · {key[:10]}"
        if any(m.get('role')=='assistant' and (m.get('text') or '').startswith(first) for m in info.get('messages') or []):
            once(root/'confirmed',now.isoformat())
            return 'confirmed'
        once(root/'check-needed','Cleared for posting, but the post is not in the thread. Look before doing anything.')
        return 'check-needed'
    if not once(root/'retry',now.isoformat()):
        if since>=90:
            once(root/'check-needed','The edition was asked for again and still did not come.')
        return 'already asked again'
    try:
        send(thread,f'Read RUN.md and resume {key}.')
    except (FileNotFoundError,PermissionError):
        (root/'retry').unlink()  # t3 never started, so nothing was sent
        return 't3 command not found'
    except (OSError,subprocess.SubprocessError):
        once(root/'check-needed','It is unclear whether the repeated request arrived. Look in the thread first.')
        return 'check-needed'
    return 'asked again'


def main(args, private=PRIVATE, now=None):
    os.umask(0o077)
    if not args or args[0] not in ('arm','begin','resume','publish','reply','watch') or (args[0] not in ('arm','watch') and len(args)!=2):
        raise SystemExit(__doc__)
    step = args[0]
    conf = load(private)
    now = now or dt.datetime.now().astimezone()
    active = private/'active'
    here = os.environ.get('T3CODE_THREAD_ID')
    if step=='arm':
        if not here:
            raise SystemExit('Run this inside the T3 Code thread that will deliver the digest')
        (private/'media').mkdir(exist_ok=True)
        if not once(active,here+' '+now.isoformat()):
            raise SystemExit('A thread already delivers the digest, see private/active')
        return 'armed'
    if not active.exists():
        return 'inactive'
    thread,start = active.read_text(encoding='utf-8').split()
    if step!='watch' and here!=thread:
        return 'wrong thread'
    if step=='reply':
        return 'GO' if once(private/('reply-'+sha256(args[1].encode()).hexdigest())) else 'duplicate'
    if step=='watch':
        # Read the thread every time, so that a watch that cannot reach T3 Code shows it before it is needed.
        try:
            info = show(thread)
            if info['thread']['threadId']!=thread:
                raise ValueError
        except (OSError,subprocess.SubprocessError,ValueError,KeyError,TypeError):
            return 'cannot read the thread, is T3 Code running?'
    slot = due(now,conf)
    if not slot or now.replace(hour=0,minute=0,second=0,microsecond=0)+dt.timedelta(minutes=minutes(conf[slot]['time']))<dt.datetime.fromisoformat(start):
        return 'outside window'
    key = f'{now.date()}-{slot}'
    if step!='watch' and args[1]!=(slot if step=='begin' else key):
        return 'stale'
    if step=='watch' and switched_off(thread,slot,now.date()):
        return 'switched off'
    root = private/key
    root.mkdir(exist_ok=True)
    if step=='watch':
        return watch(root,key,thread,now,conf,info)
    return 'GO '+key if claim(root,step) else 'already claimed'


if __name__=='__main__':
    result = main(sys.argv[1:])
    if sys.argv[1]=='watch':
        result = f'{dt.datetime.now():%Y-%m-%d %H:%M} {result}'
    print(result)
    if sys.argv[1]!='watch' and result!='armed' and not result.startswith('GO'):
        sys.exit(3)
