# Setting up the digest

For the agent, whichever one the user chose in T3 Code. Do the steps in order and ask the questions of step 3 together. Before step 5, tell the user in plain words what will be installed: two scheduled tasks in T3 Code and one background job on this computer.

## 1. Get into the digest's own thread

The digest is set up and delivered in one thread of its own, in a T3 Code project whose folder is this one. If your thread already is that, because the user or another agent opened it here for the setup, go to step 2.

If you were asked from any other thread:

1. You need T3 Code's own tools, such as `t3_thread_launch` and `schedule_task`; some agents load them only when searched for. Without them you are probably running outside T3 Code: say so, ask the user to send the same request in a T3 Code thread, and stop.
2. Find this folder in `t3_project_list`, or add it with `t3_project_create`: title `Daily Digest`, its absolute path as `workspaceRoot`.
3. Open one thread there with `t3_thread_launch`: that `projectId`, title `Daily Digest`, `workspaceStrategy: {"type": "root"}`, message `The user asked for this in another thread and answers your questions here. Read SETUP.md and set up the digest with them.` It takes over this thread's agent, model and permission mode.
4. Give the user the link it returned, say that the setup goes on there, and stop. Do nothing else from this file here.

## 2. Check the ground

- `t3 --version` is 0.1.18 or newer (`~/.t3/bin/t3` when it is not on PATH) and `python3 --version` is 3.9 or newer. `python3 -m unittest` in this folder passes.
- This thread runs in this folder itself, not in a git worktree, and `$T3CODE_THREAD_ID` is set.
- On macOS the folder is outside Documents, Desktop and Downloads, which background jobs cannot read.
- The computer has to be awake with T3 Code running at both hours. Look at its sleep settings (`pmset -g` on macOS) and say what you found; changing them is the user's decision.
- **The thread's model and permission mode carry every later run.** With approvals on, an unattended run stops and waits at the first request. With full access nothing but the instructions in RUN.md holds the agent back. Explain this and let the user choose; both are changed under the message box of this thread.

## 3. Ask, then write the private files

Create `private/` readable by the user alone (`mkdir -m 700 private`). Copy `config.example.json` to `private/config.json` and `SOURCES.example.md` to `private/SOURCES.md`, then fill them from the user's answers:

- the hour of each edition in this computer's local time, the evening one by 22:00 and at least four hours after the morning one;
- the language of the digest, with a title for each edition;
- where their tasks and calendar are, how you reach them from here, and which time zone the calendar uses if not this one;
- which T3 Code projects may appear in the digest. Name them one by one: threads can hold anything, so "all" is only for a user who says so;
- what news, events or places they care about, if any. Someone with no task app you can reach can start with one plain text file of tasks;
- what is off limits, and where journal answers go.

Try each source once, read-only. One you cannot reach comes out, or the user connects it first. `git status` must not list anything from `private/`.

## 4. Rehearse

Write the next edition as RUN.md "Rehearsal" describes and show it. Put what the user corrects into `private/feedback.md` or `private/SOURCES.md`.

## 5. Schedule

Create two tasks with `schedule_task`: every day at the times in the config, `bindToCurrentThread: true`, `freshSession: true`, `sendMode: "queue"`. The prompts are exactly `Read RUN.md and run morning.` and `Read RUN.md and run evening.`

Then run `python3 gate.py arm`, which prints `armed`. The first edition is the next one due; an hour that has already passed today is skipped.

## 6. Install the watch

A computer that slept through the hour skips that edition. `python3 gate.py watch` notices: 35 minutes after the hour it asks this thread once for an edition that never got as far as posting. If one was cleared for posting but is not in the thread, it leaves a `check-needed` note for the next edition instead, since asking again could post twice. It runs outside T3 Code every 20 minutes. Use absolute paths, and the full path of the `python3` you tested.

macOS: save as `~/Library/LaunchAgents/local.daily-digest.plist` (another name if that one is taken by a second digest), then `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.daily-digest.plist`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>local.daily-digest</string>
  <key>ProgramArguments</key>
  <array><string>/PATH/TO/python3</string><string>/PATH/TO/daily-digest/gate.py</string><string>watch</string></array>
  <key>StartInterval</key><integer>1200</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>/PATH/TO/daily-digest/private/watch.log</string>
  <key>StandardErrorPath</key><string>/PATH/TO/daily-digest/private/watch.log</string>
</dict>
</plist>
```

Linux: a crontab line, `*/20 * * * * "/PATH/TO/python3" "/PATH/TO/daily-digest/gate.py" watch >> "/PATH/TO/daily-digest/private/watch.log" 2>&1`.

## 7. Verify and report

`list_scheduled_tasks` shows both tasks enabled, bound to this thread, with a fresh session and the right next run. `private/watch.log`, written by the background job itself and not by you, ends in `outside window`, `early` or `busy`, which means the job runs and can read this thread. `cannot read the thread` means it cannot: fix that before you call the setup done.

Last, prove that a run works with nobody there. Queue `t3 thread send "$T3CODE_THREAD_ID" "Read RUN.md and rehearse morning." --fresh` and end your turn with a report: when the first edition comes, how to pause or stop the digest, and that a rehearsal follows now and has to appear without the user approving anything. If it stops for an approval or cannot reach a source, that has to be solved before the first real edition.

## Later

- **A pause**: switch off the scheduled tasks in T3 Code. The watch notices and asks for nothing until they are on again. Tasks limited to some weekdays work the same way.
- **Another hour**: change `private/config.json` and the scheduled task together.
- **A new thread**: at least 30 minutes before the next edition, and with no edition running, disable the two tasks of the old thread and rename `private/active` to `private/active-until-YYYY-MM-DD`. Do steps 5 and 7 in the new thread, then delete the old tasks. The editions in `private/` carry over.
- **Stopping**: disable or delete both tasks, rename `private/active` to `private/active-until-YYYY-MM-DD`, and unload the watch: `launchctl bootout gui/$(id -u)/local.daily-digest` and remove the plist, or take the line out of the crontab.
