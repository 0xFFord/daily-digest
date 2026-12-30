"""Checks an edition before it is posted: python3 check.py private/KEY/message.md

Prints OK, or one line per problem and exits 1. WARN lines do not block.
Web pages are checked by form only: nothing here goes online.
"""
import ipaddress
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit
import gate

MEDIA = gate.PRIVATE/'media'
SCREEN = 1500  # characters outside folds, link targets not counted: about one phone screen and a half
LINK = re.compile(r'(!?)\[((?:\\.|[^\]\\])*)\]\(<?([^)\s>]+)>?\)')
FOLD = re.compile(r'<details>.*?</details>',re.S)
FENCE = re.compile(r'^```.*?^```[ \t]*$',re.S|re.M)


def environment():
    """Id of this computer's T3 Code, the first part of a thread link."""
    try:
        return (gate.HOME/'userdata/environment-id').read_text().strip()
    except OSError:
        return ''


def thread_problem(env, thread):
    if env!=environment():
        return 'WARN thread on another computer, confirm it with t3_thread_read'
    try:
        done = subprocess.run([gate.T3,'thread','show',thread,'--json','--messages','1'],timeout=25,capture_output=True,text=True)
    except (OSError,subprocess.SubprocessError):
        return 'WARN thread not checked, confirm it with t3_thread_read'
    if done.returncode==0:
        return None
    return 'no such thread' if 'not found' in (done.stdout+done.stderr).lower() else 'WARN thread not checked, confirm it with t3_thread_read'


def link_problem(url):
    if url.startswith('t3-thread://v2/'):
        env,_,thread = url[15:].partition('/')
        return thread_problem(unquote(env),unquote(thread))
    if url.startswith('/'):
        path = Path(re.sub(r':\d+$','',unquote(url)))
        return None if path.is_file() else 'no such file'
    parts = urlsplit(url)
    host = parts.hostname or ''
    if parts.scheme!='https' or parts.username is not None or '.' not in host or host.endswith(('.local','.ts.net')):
        return 'expected a public https page, an absolute file path or a t3-thread link'
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return None
    return 'expected a public https page, not an IP address'


def image_problem(alt, url):
    path = Path(unquote(url))
    if path.parent.resolve()!=MEDIA or path.is_symlink() or not path.is_file():
        return f'an image must be a file in {MEDIA}'
    if path.stat().st_size>350000 or not path.read_bytes()[:8].startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff')):
        return 'an image must be a PNG or JPEG under 350 KB'
    return None if alt.strip() else 'an image needs alt text'


def given(morning):
    """Label and link of the lead alert and of each open task: what the evening has to answer."""
    lines = re.findall(r'^- \[ \] .*$',morning,re.M)+re.findall(r'^> \[!(?:CAUTION|IMPORTANT)\]\s*\n(> .*)$',morning,re.M)
    out = []
    for line in lines:
        found = LINK.search(line)
        text = re.sub(r'^(?:- \[ \]|>) ','',line).split(' · ')[0].replace('**','').strip()
        out.append((found[2],found[3]) if found else (text,''))
    return out


def problems(text, first, morning=''):
    out = []
    if text.split('\n',1)[0].rstrip()!=first:
        out.append(f'the first line must be exactly: {first}')
    boxes = re.findall(r'^- \[[ x]\] .*$',text,re.M)
    asked = given(morning)
    # The words alone will do, since a link can die during the day. The link alone will not when tasks share it.
    out += [f'the morning gave this and no task line of the evening answers it: {label}' for label,url in asked
            if not any(label.lower() in line.lower() or (url and len({l for l,u in asked if u==url})==1 and f']({url})' in line) for line in boxes)]
    if len(re.findall('^```',text,re.M))%2:
        out.append('an unclosed ``` block')
    prose = FENCE.sub('',text)
    for bang,label,url in LINK.findall(prose):
        issue = image_problem(label,url) if bang else link_problem(url)
        if issue:
            out.append(f'WARN {label}: {issue[5:]}' if issue.startswith('WARN ') else f'{label}: {issue} ({url})')
    if re.search(r'https?://|t3-thread://',LINK.sub('',prose)):
        out.append('a bare address: write it as [label](address)')
    if '](' in LINK.sub('',prose):
        out.append('a link that will not open: write a space in the address as %20')
    if re.search(r'<(?:a|img)\b',prose,re.I):
        out.append('write links and images in Markdown, not HTML')
    if FOLD.sub('',prose).count('<details') or len(FOLD.findall(prose))!=len(re.findall(r'^<details>\n<summary>[^\n]+</summary>\n\n',prose,re.M)):
        out.append('a fold is <details>, <summary>...</summary> on the next line, a blank line, the content, </details>')
    marks = re.findall(r'^.*\[!\w+\].*$',prose,re.M)
    if any(not re.fullmatch(r'> \[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*',m) for m in marks):
        out.append('an alert opens with its marker alone on the line, e.g. > [!TIP]')
    if len(marks)>3 or sum('CAUTION' in m for m in marks)>1:
        out.append('at most three alerts, one of them CAUTION')
    size = len(LINK.sub(r'\2',FOLD.sub('',prose)))
    if size>SCREEN:
        out.append(f'{size} characters outside folds, at most {SCREEN}: cut, or fold what can wait')
    return out


if __name__=='__main__':
    if len(sys.argv)!=2:
        sys.exit(__doc__)
    file = Path(sys.argv[1]).resolve()
    date,slot = file.parent.name[:10],file.parent.name[11:]
    if slot not in ('morning','evening'):
        sys.exit('Save the edition as private/YYYY-MM-DD-morning/message.md or the same with evening')
    earlier = file.parent.parent/f'{date}-morning'/'message.md'
    sent = (earlier.parent/'publish').exists()  # a draft that never went out leaves nothing to answer
    conf = gate.load(gate.PRIVATE)
    found = problems(file.read_text(encoding='utf-8'),f"{conf[slot]['title']} · {date}",
                     earlier.read_text(encoding='utf-8') if slot=='evening' and sent and earlier.is_file() else '')
    print('\n'.join(found) or 'OK')
    if any(not p.startswith('WARN ') for p in found):
        sys.exit(1)
    if found:
        print('OK apart from the warnings')
