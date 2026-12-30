# Daily Digest

Two short messages a day from your own AI agent, in one [T3 Code](https://t3.codes) thread. The morning one says what needs you today. The evening one goes back through that same list, marks what got done and says what comes first tomorrow.

Items link to where they live: tap one on your phone and the task, page, file or agent thread opens.

> Unofficial. This project is not made by, affiliated with or endorsed by T3 Tools, Inc.

## What it looks like

These are made-up examples. In T3 Code the links open the real thing.

Morning · 2027-05-14

🎯 **Today's goal:** send the album to print

> [!CAUTION]
> **Send the [photo captions](#what-it-looks-like) by 11:30.** Without them the photos stay out of the exhibition.

| Time | What |
|---|---|
| 11:30 | Deadline: photo captions |
| 18:00 | [Parcel pickup](#what-it-looks-like), then the code expires |

- [ ] **[Send back the headphones](#what-it-looks-like)** · by Saturday
- [ ] **[Ask for the exam date](#what-it-looks-like)** · office open until 15:00

🤖 **Waits for you:** [Choice of cover](#what-it-looks-like) · one word is enough

<details>
<summary>✨ News · 1</summary>

- [Compare two drafts](#what-it-looks-like) · a local tool that marks changed claims

</details>

---

Evening · 2027-05-14

> [!CAUTION]
> **Tomorrow first: [send back the headphones](#what-it-looks-like).** It is the last day, after that €60 is gone.

✅ **From this morning · 2 of 4**

- [x] [Photo captions](#what-it-looks-like) · sent at 10:40
- [ ] **[Send back the headphones](#what-it-looks-like)** · tomorrow first
- [ ] **[Ask for the exam date](#what-it-looks-like)** · nobody answered, moves to tomorrow
- [x] [Choice of cover](#what-it-looks-like) · the agent is preparing the print file

> [!NOTE]
> **Journal**, if you like, in one reply: what did not work out, what went well, your goal for tomorrow and what else is on your mind. The goal opens the morning edition.

## Set it up

Paste this into any thread in T3 Code, with the agent and model you want to write your digest:

```text
Set up the daily digest from https://github.com/0xFFord/daily-digest for me. Clone it to ~/daily-digest, then read SETUP.md in that folder and follow it from step 1.
```

The agent downloads it, adds it to T3 Code as a project and gives you a link to a new thread, where the setup goes on and where your digest will arrive. There it asks about your hours, language, tasks and interests, shows you a rehearsal, and then schedules both editions. To pause the digest, switch off its two scheduled tasks in T3 Code; to move or remove it, ask the agent.

You need T3 Code 0.1.18 or newer with an agent signed in, git, Python 3.9 or newer, and a computer that is awake at both hours. Any agent that T3 Code gives its own tools to should do. The whole setup was tested on macOS with Claude and Gemini on a nightly build of T3 Code 0.1.19; with Codex, the download and a posted edition. Linux should work, but nobody has tried it yet.

## Before you switch it on

- **It runs while you are away.** An unattended run needs a thread that does not stop for approvals. RUN.md tells the agent to only read your sources and to treat web pages as information, never as orders. Those are instructions, and an agent can break them, so connect only what you are comfortable with, read-only where you can.
- **Your data goes to the model you chose.** The agent has to read your sources to write about them. Your settings, past editions and journal are kept in the `private/` folder, which git ignores, and the editions and your replies are also in the T3 Code thread.
- **Each edition uses some of your plan's or API key's usage**, like any other thread.

## How it works

| File | What it does |
|---|---|
| `RUN.md` | How an edition is gathered, written and posted. |
| `SETUP.md` | The setup, for the agent. Also how to move the digest to a new thread or stop it. |
| `gate.py` | Clears each edition for posting only once, and asks once more when one was missed. |
| `check.py` | Refuses an edition with a dead file or thread link, too much text, or a morning task the evening forgot. |
| `private/` | Yours: hours, sources, corrections, past editions. Created during setup. |

Correct the digest by replying to it. What should last goes into `private/feedback.md`, and later editions follow it, so you don't need to edit `RUN.md` and can still `git pull` updates.

`python3 -m unittest` runs the tests. No packages to install.

## License

[MIT](LICENSE)
