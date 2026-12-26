---
name: initGameDevlog
description: GameDevlogMaker를 처음 받았을 때 Windows 언어에 맞춰 setting.md와 시작 안내를 만들고, 필요한 프로그램과 게임 폴더를 확인한다. First-time setup in the user's own Windows language. 사용자가 "initGameDevlog", "처음 설정", "초기화", "set up", "setup", "get started"라고 하거나, setting.md가 없을 때 사용한다.
argument-hint: "[언어/language] [게임 폴더/game folder]"
---

# 처음 설정하기

`setting.md`와 시작 안내를 사용자의 언어로 만듭니다. 이 안내서는 한국어지만 **사용자에게 보이는 글은 첫 문장부터 모두 사용자의 언어로** 씁니다. 도구가 내는 한국어 문구도 옮겨서 전합니다. 말은 짧게 합니다.

## 1. 언어와 PC 확인

아래를 실행하기 전에는 아무 말도 하지 않습니다. 아직 어떤 언어로 말할지 모르기 때문입니다.

```
python scripts/devlog.py init
```

언어는 다음 순서로 정합니다. 묻지 않습니다.

1. 사용자가 명령에 적은 언어 (`/initGameDevlog English`)
2. 이미 있는 `setting.md`의 언어
3. `init`이 알려 준 Windows 언어

Python이 없어 실행되지 않으면 PowerShell의 `(Get-UICulture).Name`으로 언어만 알아낸 뒤, Python 3.10 이상을 설치해 달라고 그 언어로 안내하고 멈춥니다.

## 2. 게임 폴더 정하기

- 사용자가 경로를 적었으면 그것을 씁니다.
- 아니면 `init`이 보여 준 것 가운데 "쓸 수 있음"인 폴더를 선택지로 보여 주고 고르게 합니다. 여러 개를 골라도 되고, 목록에 없으면 경로를 직접 적어도 된다고 알립니다. 질문 도구가 있으면(Claude Code는 `AskUserQuestion`) 그것으로 묻습니다. 후보가 하나뿐이어도 짐작하지 말고 묻습니다.
- 직접 적은 경로는 `python scripts/devlog.py init "D:/경로/게임"`으로 확인합니다. 쓸 수 없다고 나오면 이유를 알리고 다시 묻습니다.

게임 폴더는 읽기만 합니다. Input System 패키지를 넣거나 git을 만드는 일을 대신 하지 않습니다.

## 3. setting.md 만들기

`setting.example.md`와 같은 순서로 저장소 맨 위에 `setting.md`를 만듭니다.

- **칸 이름은 `사용자 언어 / 영어`로 적습니다.** 도구는 한국어와 영어 이름만 알아보므로 영어를 빼면 설정을 읽지 못합니다. 한국어나 영어 사용자라면 그 언어만 적습니다.
- 영어 이름은 `Language`, `Games`, `Writing instructions`로 적습니다. `Unity:`와 `ffmpeg:`는 옮기지 않고, 못 찾은 것이 없으면 비워 둡니다.
- `>`로 시작하는 설명도 사용자의 언어로만 적습니다.
- 언어 값은 그 언어의 이름으로 적습니다. 지역에 따라 글이 달라지면 함께 적습니다. 예: `日本語`, `繁體中文`, `Português (Brasil)`
- `글 지시`는 맨 아래에 비워 둡니다.

일본어 예시:

```markdown
# 設定

言語 / Language: 日本語

ゲームフォルダ / Games:
- D:/path/MyGame

> 空欄なら自動。Unityが見つからないときだけ、バージョンフォルダ(6000.3.9f1)が入ったフォルダを書きます。例: D:/Unity/Editor

Unity:
ffmpeg:

> 開発日誌を書くときにいつも守ること。例: 200文字以内で書く

執筆の指示 / Writing instructions:
-
```

**`setting.md`가 이미 있으면 덮어쓰지 않습니다.** 사용자가 적은 글 지시와 경로가 들어 있습니다. 빠진 것만 채우고, 사용자가 언어를 바꿔 달라고 했으면 언어 값만 고칩니다.

만든 뒤 `python scripts/devlog.py init`을 다시 실행해, 고른 게임이 모두 나오고 "쓸 수 있음"인지 확인합니다. "(Unity Hub의 최근 프로젝트)"라고 나오면 게임 칸을 읽지 못한 것이니 칸 이름을 고칩니다.

이어서 게임의 커밋 목록을 `games/<게임>/gitlist.md`에 적습니다. 사용자가 여기서 날짜를 복사해 `/devlog`에 붙여넣습니다. `setting.md`가 이미 있던 경우에도 실행해 목록을 최신으로 바꿉니다.

```
python scripts/devlog.py history
```

사용자가 보는 목록입니다. 직접 쓰거나 고치지 않고, 수백 줄이니 읽거나 출력하지도 않습니다.

## 4. 시작 안내 만들기

- 한국어는 `README.md`, 영어는 `README.en.md`가 이미 있으니 새로 만들지 않습니다.
- 다른 언어는 `README.en.md`를 옮겨 저장소 맨 위에 `README.local.md`로 만듭니다. 명령, 파일 이름, 주소는 그대로 둡니다. 설정은 이미 끝났으니 설정 부분에는 `setting.md`를 고치는 방법만 남깁니다. git에 올라가지 않는 파일이라 새 버전을 받아도 부딪히지 않습니다.

원래 있던 `README.md`, `README.en.md`, `CLAUDE.md`, 안내서는 옮기거나 고치지 않습니다.

## 5. 알리기

사용자의 언어로 다음만 짧게 적습니다.

- 정해진 언어와 게임. 언어가 다르면 `/initGameDevlog English`처럼 다시 실행하면 된다는 것
- 없는 프로그램과 받는 곳: git `https://git-scm.com/`, ffmpeg `https://ffmpeg.org/`, Unity는 Unity Hub에서 게임과 같거나 더 새 버전. 대신 설치하지 않습니다.
- 읽어 볼 시작 안내 파일
- 다음에 할 일: `games/<게임>/gitlist.md`에서 날짜를 복사해 `/devlog 2026-01-20`처럼 요청하거나, `/devlog`만 실행해 고를 수 있다는 것
- 옛 버전을 실제로 실행하므로, 서버나 디스코드로 무언가를 보내는 게임이면 `/devlog`를 요청할 때 알려 달라는 것
- 한국어와 영어가 아니면: 개발일지는 그 언어로 나오지만 `post.html`의 버튼과 `[Image 1]` 표시는 영어로 나온다는 것

여기서 멈춥니다. 개발일지까지 이어서 만들지 않습니다.
