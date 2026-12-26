# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## GameDevlogMaker

게임의 옛 버전을 꺼내 실제로 플레이하고, 게시판에 **전체 복사해서 붙여넣을 개발일지**를 만드는 저장소입니다. 게임 프로젝트와는 별개의 git입니다.

개발일지를 만들 때는 `/devlog` 스킬(`.claude/skills/devlog/SKILL.md`)의 순서를 따릅니다. `setting.md`가 없으면 `/initGameDevlog` 스킬(`.claude/skills/initGameDevlog/SKILL.md`)로 먼저 설정합니다.

## 응답

사용자 설정: @setting.md

- 사용자에게 보이는 글은 진행 설명, 도구 설명, 질문까지 모두 설정의 `언어`로 씁니다. 설정이 없으면 사용자가 쓴 말로, 알 수 없으면 Windows 언어로 씁니다.
- **글자 수를 최대한 줄입니다.** 결과, 사용자가 할 일, 꼭 알아야 할 것(바꾼 값, 실패, 확인하지 못한 것)만 적고, 배경 설명은 물어볼 때 합니다.

## 꼭 지킬 것

**원본 게임 저장소는 읽기만 합니다.** 사용자가 그 프로젝트를 Unity로 열어 둔 채 작업 중일 수 있습니다. 거기서 버전을 바꾸면 Unity가 에셋을 전부 다시 읽고, 저장하지 않은 작업이 사라질 수 있습니다.
- 기록은 `python scripts/devlog.py git log ...`처럼 이 도구를 거쳐 봅니다. 읽기 명령만 통과합니다.
- 원본 폴더의 파일을 고치거나 원본에서 `checkout`, `reset`, `stash`, `worktree`를 쓰지 않습니다.
- 옛 버전은 `work/`에 복사해서 씁니다. 원본은 처음부터 끝까지 최신 상태 그대로이므로 "되돌리는" 작업이 필요 없습니다.

**그때 있던 것만 보여 줍니다.** 나중에 만든 기능을 섞거나, 없던 이유를 지어내면 개발일지가 거짓말이 됩니다.
- 글에 쓰는 사실은 코드, 씬, 프리팹, 커밋에서 확인한 것만 씁니다.
- "왜 만들었는지", "그때 어떤 기분이었는지"는 기록에 없습니다. 묻지도 지어내지도 말고, 분석으로 확인한 내용만으로 글을 완성합니다. 그때의 생각은 사용자가 올릴 때 떠올려 직접 덧붙입니다.
- 촬영하려고 골드나 적 수를 바꿨다면 사용자에게 알립니다.

**비밀값과 개인정보를 내보내지 않습니다.** 옛 코드에는 웹훅 주소, 키, 내 PC 경로가 들어 있을 수 있습니다. 화면에 출력하지도, 글이나 그림에 넣지도 않습니다. `check` 명령이 글은 검사하지만 그림은 직접 봐야 합니다.

**이 저장소는 공개용입니다.** 커밋하는 파일은 누구나 본다고 생각합니다. 특정 게임의 이름, 시기별 내용, 시나리오는 git에 올라가지 않는 `games/`에만 적고, 이 파일이나 안내서, 코드의 예시에는 넣지 않습니다.

**올리는 일은 사용자가 합니다.** 게시판에 로그인하거나 글을 올리지 않습니다. 이 저장소를 GitHub에 올리는 것도 먼저 물어봅니다.

## 도구를 고칠 때 쓰는 명령

Windows, Python 3.10 이상(표준 라이브러리만 사용), ffmpeg, Unity가 필요합니다. 따로 빌드하는 과정, 린트, 자동 테스트는 없습니다. 고친 부분에 맞는 명령을 직접 돌려 확인합니다.

```
python scripts/devlog.py init                  # Windows 언어, 설치된 프로그램, 게임 폴더 확인 (아무것도 만들지 않음)
python scripts/devlog.py history               # games/<게임>/gitlist.md를 새로 씀
python scripts/devlog.py pick 2026-01-20       # 설정, 원본 읽기, Unity 버전 고르기 확인 (아무것도 만들지 않음)
python scripts/devlog.py build posts/글폴더     # post_html.py나 templates/post.html을 고친 뒤 (post.html을 다시 씀)
python scripts/devlog.py check posts/글폴더     # 문제가 있으면 종료 코드 1
python scripts/devlog.py record 2026-01-20 --scenario games/첫번째게임/2026-01-20.cs --out posts/글폴더/raw   # DevlogRecorder.cs나 촬영 과정을 고친 뒤
```

- `init`을 뺀 모든 명령은 `setting.md`가 있어야 돌아갑니다. `build`와 `check`도 마찬가지입니다.
- `setting.md`에 게임이 여럿이면 `python scripts/devlog.py --game 첫번째게임 pick ...`처럼 **명령보다 앞에** 게임을 적습니다. `sheet`, `gif`, `photo`, `build`에는 필요 없습니다.
- `record`는 먼저 `extract`한 시점에만 됩니다. 같은 `--out`에 다시 찍으면 이름이 같은 영상과 사진을 덮어쓰므로, 시험할 때는 다른 폴더를 씁니다.

## 구조

`pick → extract → record → gif/photo → build → check → clean` 순서로 이어집니다. 하위 명령 `X`는 `devlog.py`의 `cmd_X` 함수가 처리합니다.

**촬영은 Python과 Unity가 나눠 합니다.** `record`가 복사본을 고친 뒤 `DevlogRecorder.cs`와 시나리오를 `Assets/__Devlog/`에 넣고 Unity를 창 없이 켭니다. 둘 사이의 약속은 다음과 같으니 한쪽을 바꾸면 다른 쪽도 맞춥니다.
- Python → Unity: `-executeMethod DevlogBoot.Run`과 `-devlogOut`, `-devlogScene`, `-devlogSize` 같은 `-devlog*` 인자
- Unity → Python: `--out` 폴더의 `result.json`(결과와 오류), `alive`(1초마다 갱신, 90초 멈추면 강제 종료), `unity.log`

**복사본 수정은 두 곳에 나뉩니다.** 모든 게임에 필요한 것(회사 이름 바꾸기, 창 없는 실행 보정)은 `devlog.py`의 `isolate`와 `fix_headless`에, 특정 게임에만 필요한 것은 `games/<게임>.json`의 `patches`와 `remove`에 둡니다. `record`할 때마다 다시 적용되므로 여러 번 적용해도 결과가 같아야 합니다.

**`DevlogRecorder.cs`는 게임 클래스를 쓰지 않습니다.** 그래야 어느 시점의 코드와도 컴파일됩니다. 게임에 맞춘 조작은 시나리오(`DevlogScenario.Play()`)에만 씁니다.

**글은 `post.md`가 원본입니다.** `post.html`은 `build`가 덮어쓰므로 직접 고치지 않습니다. 게시판 편집기가 `<style>`과 class를 지우기 때문에 `post_html.py`는 문단마다 정렬과 크기를 직접 적습니다.

**안전장치는 풀지 않습니다.** 원본에 보낼 수 있는 git 명령 목록(`READ_ONLY_GIT`), 삭제 범위 제한(`remove_tree`, `remove_asset`), 세이브 분리 확인(`isolate`, `ClearSave`), 스팀 연결 검사(`cmd_record`)는 원본 게임과 실제 계정을 지킵니다. 코드의 `필수 주석:`은 그렇게 만든 이유이니, 고치기 전에 읽고 지우지 않습니다.

## 폴더

| 위치 | 내용 |
|---|---|
| `.claude/skills/devlog/` | AI가 따르는 작업 순서와 촬영·글쓰기 안내 |
| `.claude/skills/initGameDevlog/` | 처음 받았을 때 Windows 언어에 맞춰 `setting.md`와 시작 안내를 만드는 순서 |
| `scripts/devlog.py` | 시점 고르기, 꺼내기, 촬영, GIF, 글 만들기, 검사 |
| `scripts/post_html.py` | `post.md`를 `post.html`로 바꾸기, 올리기 전 검사 규칙 |
| `setting.md` | 사용자 설정. `언어`와 `게임 폴더`를 적음. `Unity`, `ffmpeg`, `작업 폴더`는 비워 두면 자동이고, 적으면 그 값을 씀. `글 지시`는 개발일지를 쓸 때 지킬 것이고 항상 맨 아래 칸. 이름은 한국어나 영어로 적고, 다른 언어는 `言語 / Language`처럼 영어를 함께 적음. 틀은 `setting.example.md` (git에 올리지 않음) |
| `README.md`, `README.en.md` | 사람이 보는 시작 안내(한국어, 영어). 한쪽을 고치면 다른 쪽도 맞춤 |
| `README.local.md` | `/initGameDevlog`가 다른 언어로 옮긴 시작 안내 (git에 올리지 않음) |
| `AGENTS.md`, `GEMINI.md` | 다른 AI가 이 파일과 `/devlog` 안내서를 읽게 하는 안내. 규칙은 여기에만 적고 두 파일에는 옮겨 적지 않음 |
| `unity/DevlogRecorder.cs` | 옛 버전 복사본에 넣는 촬영 도구 |
| `templates/post.html` | 복사 버튼이 달린 결과 페이지 틀. 언어가 한국어가 아니면 영어 문구가 나옴 |
| `games/<게임>.md` | `<게임>`은 프로젝트 폴더 이름의 소문자. 그 게임의 시기별 내용과 자동 플레이 요령. `games/`는 통째로 git에 올리지 않음. 새로 만들 때의 틀은 `/devlog` 안내서의 `references/game-notes.md` |
| `games/<게임>.local.md` | 따로 나눠 둔 메모. 있으면 `<게임>.md`와 함께 읽음 |
| `games/<게임>.json` | 복사본에만 적용하는 수정(외부 전송 끄기 등) |
| `games/<게임>/gitlist.md` | 사용자가 날짜를 복사하는 커밋 목록. `history`가 덮어쓰므로 직접 고치지 않음. 길어서 AI는 읽지 않고 `git log`로 필요한 만큼만 봄 |
| `games/<게임>/<날짜>.cs` | 실제로 돌려 본 촬영 시나리오. 새 시나리오의 본보기 |
| `posts/` | 만든 개발일지 (git에 올리지 않음) |
| `work/` | 꺼낸 옛 버전 (git에 올리지 않음, 지워도 됨) |
