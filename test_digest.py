"""python3 -m unittest"""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import check
import gate

CONF = json.loads((Path(__file__).parent/'config.example.json').read_text())
KEY = '2027-01-02-morning'
NOW = dt.datetime(2027,1,2,9).astimezone()
MORNING = '''Morning · 2027-01-02

> [!CAUTION]
> **Send the [captions](https://example.org/captions) by 11:30.** Without them the photos stay out of the show.

| Time | What |
|---|---|
| 11:30 | [Captions](https://example.org/captions) |
| 18:00 | Parcel pickup |

- [ ] **[Notes](FILE)** · to read
- [Editing](t3-thread://v2/here/abc) waits for your yes

```mermaid
flowchart TD
  A["captions"] --> B["show"]
```

<details>
<summary>AI & tools · 1</summary>

- [Compare two drafts](https://example.org/tools)

</details>
'''


class Digest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.sent = []
        self.thread = dict(threadId='t',activeRunId=None,archived=False,status='completed')
        self.info = dict(thread=self.thread,messages=[])

    def watch(self, now=NOW, send=None):
        return gate.watch(self.root,KEY,'t',now,CONF,self.info,send or (lambda t,msg:self.sent.append(msg)))

    def run_gate(self, *args, now=NOW, thread='t'):
        with patch.dict('os.environ',T3CODE_THREAD_ID=thread):
            return gate.main(list(args),self.root,now)

    def test_one_day(self):
        (self.root/'config.json').write_text(json.dumps(CONF))
        self.assertEqual(self.run_gate('begin','morning'),'inactive')
        self.assertEqual(self.run_gate('arm',now=NOW.replace(hour=6)),'armed')
        with self.assertRaises(SystemExit):
            self.run_gate('arm')
        self.assertEqual(self.run_gate('begin','morning',thread='other'),'wrong thread')
        self.assertEqual(self.run_gate('publish',KEY),'already claimed')  # nothing began
        self.assertEqual(self.run_gate('begin','evening'),'stale')
        self.assertEqual(self.run_gate('begin','morning'),'GO '+KEY)
        self.assertEqual(self.run_gate('begin','morning'),'already claimed')
        self.assertEqual(self.run_gate('publish',KEY),'GO '+KEY)
        self.assertEqual(self.run_gate('publish',KEY),'already claimed')
        self.assertEqual(self.run_gate('reply','m1'),'GO')
        self.assertEqual(self.run_gate('reply','m1'),'duplicate')
        self.assertEqual(self.run_gate('begin','evening',now=NOW.replace(hour=19)),'outside window')
        for bad in ((),('publish',),('dance',)):
            with self.assertRaises(SystemExit):
                self.run_gate(*bad)

    def test_armed_after_the_hour(self):
        (self.root/'config.json').write_text(json.dumps(CONF))
        self.run_gate('arm')
        self.assertEqual(self.run_gate('begin','morning'),'outside window')
        self.assertEqual(self.run_gate('begin','evening',now=NOW.replace(hour=20)),'GO 2027-01-02-evening')

    def test_watch_reads_the_thread_first(self):
        (self.root/'config.json').write_text(json.dumps(CONF))
        self.run_gate('arm',now=NOW.replace(hour=6))
        night = NOW.replace(hour=3)
        with patch.object(gate,'show',lambda t:self.info):
            self.assertEqual(self.run_gate('watch',now=night),'outside window')
            self.thread['threadId'] = 'other'
            self.assertTrue(self.run_gate('watch',now=night).startswith('cannot read'))
        with patch.object(gate,'show',side_effect=FileNotFoundError):
            self.assertTrue(self.run_gate('watch',now=night).startswith('cannot read'))

    def test_windows(self):
        for h,m,want in [(6,59,None),(7,0,'morning'),(17,59,'morning'),(18,0,None),(20,0,'evening'),(23,50,None)]:
            self.assertEqual(gate.due(NOW.replace(hour=h,minute=m),CONF),want)
        for slot,time in [('evening','10:00'),('evening','22:30'),('morning','7:00')]:
            (self.root/'config.json').write_text(json.dumps({**CONF,slot:dict(time=time,title='x')}))
            with self.assertRaises(SystemExit):
                gate.load(self.root)

    def test_race(self):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda _:self.watch(),range(20)))
            self.assertEqual(self.sent,[f'Read RUN.md and resume {KEY}.'])
            for step in ('begin','publish'):
                self.assertEqual(sum(pool.map(lambda _:gate.claim(self.root,step),range(20))),1)
        self.assertFalse(gate.claim(self.root,'resume'))
        self.assertEqual(self.watch(),'check-needed')
        self.info['messages'] = [dict(role='assistant',text='Morning · 2027-01-02\nText')]
        self.assertEqual(self.watch(),'confirmed')

    def test_lost_edition(self):
        self.assertTrue(gate.claim(self.root,'begin'))
        self.assertEqual(self.watch(NOW.replace(hour=7,minute=20)),'early')
        self.thread['activeRunId'] = 'slow'
        self.assertEqual(self.watch(),'busy')
        self.assertTrue((self.root/'check-needed').exists())  # still busy after 90 minutes
        self.thread['activeRunId'] = None
        self.assertEqual(self.watch(),'asked again')
        self.assertEqual(self.watch(),'already asked again')
        self.assertTrue(gate.claim(self.root,'resume'))
        self.assertFalse(gate.claim(self.root,'resume'))
        self.assertTrue(gate.claim(self.root,'publish'))

    def test_switched_off(self):
        db = self.root/'t3.sqlite'
        day = dt.date(2027,1,2)  # a Saturday
        self.assertFalse(gate.switched_off('t','morning',day,db))  # unreadable: carry on
        with closing(sqlite3.connect(db)) as c, c:
            c.execute('create table scheduled_tasks(thread_id,enabled,prompt,schedule_json)')
        self.assertTrue(gate.switched_off('t','morning',day,db))
        for days,off in [(None,False),([6],False),([1,2,3,4,5],True)]:
            with closing(sqlite3.connect(db)) as c, c:
                c.execute('delete from scheduled_tasks')
                c.execute('insert into scheduled_tasks values("t",1,"Read RUN.md and run morning.",?)',(json.dumps(dict(weekdays=days)),))
            self.assertEqual(gate.switched_off('t','morning',day,db),off)
            self.assertTrue(gate.switched_off('t','evening',day,db))

    def test_uncertain_send(self):
        def missing(t,msg):
            raise FileNotFoundError
        def slow(t,msg):
            raise subprocess.TimeoutExpired('send',20)
        self.assertEqual(self.watch(send=missing),'t3 command not found')
        self.assertEqual(self.watch(send=slow),'check-needed')
        self.assertEqual(self.watch(),'already asked again')
        self.assertFalse(self.sent)

    def test_morning(self):
        note = self.root/'notes.md'
        note.write_text('x')
        image = self.root/'photo.png'
        image.write_bytes(b'\x89PNG\r\n\x1a\n')
        good = MORNING.replace('FILE',str(note))
        first = 'Morning · 2027-01-02'
        with patch.object(check,'MEDIA',self.root), patch.object(check,'thread_problem',lambda env,thread:None if thread=='abc' else 'no such thread'):
            self.assertEqual(check.problems(good,first),[])
            self.assertEqual(check.problems(good+f'![Poster]({image})\n',first),[])
            for old,new in [('Morning ·','# Morning ·'),(str(note),str(note)+'x'),('here/abc','here/abd'),
                            ('https://example.org/tools','http://localhost:3000/'),('https://example.org/tools','https://100.64.0.1/x'),
                            ('</summary>\n\n','</summary>\n'),('</details>',''),('[!CAUTION]\n>','[!CAUTION]'),('\n```\n','\n'),
                            ('- [Compare two drafts](https://example.org/tools)','https://example.org/tools'),
                            ('waits for','x'*1500),('- [ ]','![](https://example.org/pixel.png)'),(str(note),'/tmp/my notes.md')]:
                self.assertIn(old,good)
                self.assertTrue(check.problems(good.replace(old,new),first),new)

    def test_evening(self):
        first = 'Evening · 2027-01-02'
        evening = f'''{first}

- [x] [Captions](https://example.org/captions) · sent
- [ ] **[Notes](https://example.org/notes)** · moves to tomorrow
'''
        morning = MORNING.replace('FILE','https://example.org/notes')
        self.assertEqual(check.problems(evening,first,morning),[])
        for gone in ('https://example.org/captions','https://example.org/notes'):
            lost = evening.replace(gone,'https://example.org/other').replace('Captions','Other').replace('Notes','Other')
            self.assertIn('answers it',check.problems(lost,first,morning)[0])
        self.assertEqual(check.problems(evening.replace('[Notes](https://example.org/notes)','Notes'),first,morning),[])

    def test_tasks_from_one_file(self):
        first = 'Evening · 2027-01-02'
        morning = '- [ ] **[Call Ana](https://example.org/todo)** · today\n- [ ] **[Pay rent](https://example.org/todo)**\n- [ ] **Water the plants** · dry\n'
        evening = first+'\n\n- [x] [Call Ana](https://example.org/todo) · done\n- [ ] [Pay rent](https://example.org/todo)\n- [x] Water the plants\n'
        self.assertEqual(check.problems(evening,first,morning),[])
        for line in ('- [ ] [Pay rent](https://example.org/todo)\n','- [x] Water the plants\n'):
            self.assertEqual(len(check.problems(evening.replace(line,''),first,morning)),1)

    def test_threads(self):
        def answer(code,text=''):
            return patch.object(subprocess,'run',return_value=subprocess.CompletedProcess([],code,text,''))
        with patch.object(check,'environment',lambda:'here'):
            with answer(0):
                self.assertIsNone(check.link_problem('t3-thread://v2/here/abc'))
            with answer(1,'Thread x was not found.'):
                self.assertEqual(check.link_problem('t3-thread://v2/here/x'),'no such thread')
            with answer(1,'server is not running'):
                self.assertTrue(check.link_problem('t3-thread://v2/here/x').startswith('WARN'))
            self.assertTrue(check.link_problem('t3-thread://v2/elsewhere/x').startswith('WARN'))


if __name__=='__main__':
    unittest.main()
