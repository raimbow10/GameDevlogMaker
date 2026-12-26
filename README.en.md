# GameDevlogMaker

[한국어](README.md) · Any other language: follow Setup below, and AI translates this guide for you.

Pick a past date, and AI plays that version of your Unity game and writes a devlog with GIFs. Your game project is only read, never changed.

## Setup

1. On Windows, install Python 3.10+, [ffmpeg](https://ffmpeg.org/), Claude Code, and the Unity version your game used (or newer).
2. Run `git clone https://github.com/raimbow10/GameDevlogMaker.git`.
3. Open the folder in Claude Code and run `/initGameDevlog`. It creates `setting.md` in your Windows language, lets you pick your game from Unity Hub's recent projects, and tells you if a program is missing. For another language, add it: `/initGameDevlog Français`.

You can edit `setting.md` at any time, or create it yourself from `setting.example.md`:

```markdown
Language: English

Games:
- D:/path/MyGame

Writing instructions:
- Keep it under 200 words
```

`Writing instructions` apply to every devlog. Leave them blank if you have none.

`games/<game>/gitlist.md` lists your game's commits, so you can copy a date from there into your request. To add new commits, or if you wrote `setting.md` yourself, run `python scripts/devlog.py history`.

Your game must be a Unity project in git that uses the Input System package. Only committed versions can be used.

**Before the first run:** old versions really run on your PC. Saves are kept separate, and recording stops if Steam code is still active. Code that sends data to servers or Discord is found and disabled by the AI, which can miss some. If your game has any, say so when you ask.

## Make a devlog

1. Open this folder in Claude Code and run `/devlog`. It asks which date to write about. You can also give one: `/devlog 2026-01-20`, or `/devlog MyGame 2026-01-20` if you have several games.
2. Read the result in `posts/` and add your own story. Why you built something isn't in git, so it isn't in the post.
3. Open `post.html`, copy the title and the post, and paste them into your forum. Add each image on the blank line above its caption, starting with `[Image 1]`.

To change something, just ask: "Change the title" or "Make image 3 longer".

## Good to know

- `setting.md`, `README.local.md`, `posts/`, `work/` and `games/` are not committed. Back up `posts/` and `games/` yourself.
- Codex, Copilot CLI and Gemini CLI read the same guide. Ask "Make a devlog for MyGame 2026-01-20". Only Claude Code has been tested.
- Devlogs are written in your language. The buttons in `post.html` and the `[Image 1]` labels are in Korean or English only.
- The tool's own error messages are in Korean. The AI explains them in your language.

[MIT](LICENSE)
