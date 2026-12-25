# AGENTS.md

이 저장소의 규칙은 [CLAUDE.md](CLAUDE.md)에 있습니다. 파일 이름과 상관없이 어떤 AI든 그대로 따릅니다.

1. 작업을 시작하기 전에 `CLAUDE.md`를 끝까지 읽습니다. 읽지 못했으면 작업하지 않습니다.
2. 개발일지를 만들거나 고칠 때는 `.claude/skills/devlog/SKILL.md`를 읽고 그 순서대로 합니다. 거기서 가리키는 `references/`의 안내도 그 단계에서 읽습니다. `CLAUDE.md`에 나오는 `/devlog`는 이 안내서를 가리킵니다.
3. `setting.md`가 없거나 사용자가 `initGameDevlog`라고 하면 `.claude/skills/initGameDevlog/SKILL.md`를 읽고 먼저 설정합니다.

가장 중요한 규칙: **원본 게임 저장소는 읽기만 합니다.** 파일을 고치거나 `checkout`, `reset`, `stash`를 하지 않습니다. 기록은 `python scripts/devlog.py git log ...`로 봅니다.
