#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""개발일지 제작 도구.

원본 게임 저장소는 읽기만 합니다. 옛 버전은 작업 폴더(work)에 복사해서 쓰고,
결과물은 posts 폴더에 만듭니다.

  python scripts/devlog.py init                     처음 설정할 때 PC와 게임 확인
  python scripts/devlog.py history                  games/게임이름/gitlist.md에 커밋 목록 적기
  python scripts/devlog.py pick 2026-01-20          시점 고르기
  python scripts/devlog.py git log --oneline -20    원본 기록 살펴보기 (읽기 전용)
  python scripts/devlog.py extract 1a2b3c4d         옛 버전 꺼내기
  python scripts/devlog.py record 1a2b3c4d ...      플레이하며 촬영
  python scripts/devlog.py sheet clip.mp4           장면 모아 보기
  python scripts/devlog.py gif clip.mp4 ...         GIF 만들기
  python scripts/devlog.py photo full.png ...       사진 자르고 줄이기
  python scripts/devlog.py build posts/글폴더        post.md -> post.html
  python scripts/devlog.py check posts/글폴더        올리기 전 검사
  python scripts/devlog.py clean 1a2b3c4d           꺼낸 옛 버전 지우기

setting.md에 게임이 여럿이면 명령 앞에 게임 이름(프로젝트 폴더 이름)을 붙입니다.
  python scripts/devlog.py --game 첫번째게임 pick 2026-01-20
"""
import argparse
import ctypes
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIDTH, HEIGHT, FPS = 1920, 1080, 30  # 촬영 크기와 초당 장면 수
FROZEN = 90  # 게임이 이 시간(초) 넘게 한 장면도 못 넘기면 멈춘 것으로 봅니다

# 필수 주석: 원본 저장소에는 이 목록의 읽기 명령만 보냅니다. 쓰기 명령을 추가하지 마세요.
READ_ONLY_GIT = {"archive", "log", "show", "diff", "grep", "rev-parse", "rev-list", "status", "ls-tree", "for-each-ref"}


def fail(msg):
    print("오류: " + msg, file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------- 설정

# setting.md에 적는 이름. 이 낱말이 들어 있으면 그 설정으로 보고, 여럿이면 앞의 것을 씁니다.
SETTING_NAMES = [("지시", "notes"), ("instruction", "notes"), ("언어", "language"), ("language", "language"),
                 ("게임", "projects"), ("game", "projects"), ("unity", "unity_root"), ("ffmpeg", "ffmpeg"),
                 ("작업", "work_dir"), ("work", "work_dir")]


def read_setting():
    """setting.md를 읽습니다. '이름: 값'으로 한 줄에 적거나, 이름 아래에 '- 값'을 여러 줄 적습니다. '>'로 시작하는 줄은 설명입니다."""
    path = ROOT / "setting.md"
    if not path.is_file():
        fail("setting.md가 없습니다. Claude Code에서 /initGameDevlog를 실행해 주세요. / setting.md is missing. Run /initGameDevlog in Claude Code.")
    cfg, key = {"projects": []}, None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line.startswith(">"):
            continue
        # 앞의 '- '를 빠뜨리고 경로만 적어도 목록으로 봅니다.
        item = re.fullmatch(r"[-*]\s*([^-*\s].*)|([\"'`]?[A-Za-z]:[\\/].*)", line)
        if item:
            value = item[1] or item[2]
        else:
            name, *rest = re.split(r"[:：]", line, maxsplit=1)
            if not rest and not line.startswith("#"):
                continue
            key = next((k for word, k in SETTING_NAMES if word in name.lower()), None)
            value = rest[0] if rest else ""
            # 글 지시는 AI가 읽는 자유로운 글입니다. 그 안의 "게임 이름: ..." 같은 줄을 설정으로 읽지 않도록 여기서 멈춥니다.
            if key == "notes":
                break
        # 탐색기에서 복사한 경로는 따옴표가 붙고 \로 나뉘어 있습니다.
        value = value.strip().strip("\"'`").replace("\\", "/")
        if value and key == "projects":
            cfg["projects"].append(value)
        elif value and key:
            cfg[key] = value
    return cfg


def choose_project(paths, game):
    """setting.md에 적힌 게임 가운데 하나를 고릅니다. 이름은 프로젝트 폴더 이름이고 대소문자는 구분하지 않습니다."""
    if not paths:
        fail("setting.md의 '게임 폴더' 아래에 경로를 적어 주세요. 예: - D:/경로/첫번째게임")
    names = [Path(p).name.lower() for p in paths]
    if len(set(names)) < len(names):
        fail("setting.md에 폴더 이름이 같은 게임이 있어 구분할 수 없습니다: " + ", ".join(names))
    if game is None and len(names) > 1:
        fail(f"게임이 여럿입니다. 명령 앞에 --game을 붙여 주세요: {', '.join(names)}")
    if game is not None and game.lower() not in names:
        fail(f"setting.md에 없는 게임입니다: {game}. 적혀 있는 게임: {', '.join(names)}")
    i = 0 if game is None else names.index(game.lower())
    if not (Path(paths[i]) / ".git").exists():
        fail(f"setting.md에 적은 경로가 git 저장소가 아닙니다: {paths[i]}")
    return paths[i], names[i]


def load_config(game=None, need_game=True, need_setting=True):
    cfg = read_setting() if need_setting or (ROOT / "setting.md").is_file() else {"projects": []}
    if need_game:
        cfg["project"], cfg["game"] = choose_project(cfg["projects"], game)
    # 게임 경로만 있으면 나머지는 알아서 정합니다. 적어 두면 그 값을 씁니다.
    cfg["ffmpeg"] = cfg.get("ffmpeg") or shutil.which("ffmpeg") or "C:/ffmpeg/bin/ffmpeg.exe"
    return cfg


def unity_roots(cfg):
    """Unity가 설치된 폴더들. 적어 두지 않으면 Unity Hub의 기본 위치와 Hub에서 따로 정한 위치를 봅니다."""
    if cfg.get("unity_root"):
        roots = [cfg["unity_root"]]
    else:
        roots = [Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Unity/Hub/Editor"]
        custom = Path(os.environ.get("APPDATA", "")) / "UnityHub" / "secondaryInstallPath.json"
        if custom.is_file():
            roots.append(json.loads(custom.read_text(encoding="utf-8-sig") or '""'))
    return [Path(r) for r in roots if r and Path(r).is_dir()]


def work_dir(cfg):
    p = Path(cfg.get("work_dir") or "work")
    return p if p.is_absolute() else ROOT / p


def load_game(cfg):
    """games/게임이름.json: 옛 버전 복사본에만 적용할 수정(patches)과 지울 에셋(remove) 목록."""
    path = ROOT / "games" / (cfg.get("game", "") + ".json")
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


# ---------------------------------------------------------------- 원본 git (읽기 전용)

def git_cmd(cfg, *args):
    if args[0] not in READ_ONLY_GIT:
        fail(f"원본 저장소에는 읽기 명령만 쓸 수 있습니다: git {args[0]}")
    return ["git", "-C", cfg["project"], "-c", "core.quotepath=off", *args]


def git_env():
    # 필수 주석: git status도 기본값으로는 .git/index를 고쳐 씁니다. 이 값을 0으로 두면 원본 폴더에 아무것도 쓰지 않습니다.
    return {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}


def git(cfg, *args, check=True):
    r = subprocess.run(git_cmd(cfg, *args), capture_output=True, env=git_env())
    if check and r.returncode != 0:
        fail(r.stderr.decode("utf-8", "replace").strip())
    return r.stdout.decode("utf-8", "replace").strip()


def resolve(cfg, when):
    """날짜(YYYY-MM-DD)면 그날까지의 마지막 커밋, 아니면 커밋 번호로 봅니다."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", when):
        full = git(cfg, "log", "-1", "--until", f"{when} 23:59:59", "--format=%H")
        if not full:
            fail(f"{when} 이전의 커밋이 없습니다.")
    else:
        full = git(cfg, "rev-parse", "--verify", when + "^{commit}")
    date, subject = git(cfg, "log", "-1", "--format=%ad%x09%s", "--date=short", full).split("\t", 1)
    m = re.search(r"m_EditorVersion:\s*(\S+)", git(cfg, "show", f"{full}:ProjectSettings/ProjectVersion.txt", check=False))
    return {"commit": full, "short": full[:8], "date": date, "subject": subject, "unity": m.group(1) if m else ""}


def source_state(cfg):
    """원본이 그대로인지 비교할 때 쓰는 값."""
    return {
        "head": git(cfg, "rev-parse", "HEAD"),
        "refs": git(cfg, "for-each-ref", "--format=%(refname) %(objectname)"),
        "status": git(cfg, "status", "--porcelain"),
    }


# ---------------------------------------------------------------- Unity 버전 고르기

VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)([abfp])(\d+)$")


def version_key(v):
    m = VERSION.match(v)
    return (int(m[1]), int(m[2]), int(m[3]), "abfp".index(m[4]), int(m[5]))


def installed_editors(cfg):
    """설치된 Unity 버전과 실행 파일.

    필수 주석: Hub에서 지운 버전도 폴더나 Unity.exe만 남아 있을 수 있어, 실행에 꼭 필요한 내용물까지 있는지 봅니다.
    """
    return {d.name: d / "Editor" / "Unity.exe" for root in unity_roots(cfg) for d in root.iterdir()
            if VERSION.match(d.name) and (d / "Editor" / "Unity.exe").is_file()
            and (d / "Editor" / "Data" / "Managed" / "UnityEngine").is_dir()}


def choose_editor(cfg, version):
    """같은 버전 -> 같은 계열의 더 새 버전 -> 그보다 새 버전 순서로 고릅니다.

    필수 주석: 프로젝트보다 낮은 버전으로 여는 것은 Unity가 지원하지 않으므로 고르지 않습니다.
    """
    editors = installed_editors(cfg)
    if not editors:
        fail("설치된 Unity를 찾지 못했습니다. setting.md의 'Unity:' 뒤에 폴더를 적어 주세요. 예: D:/Unity/Editor")
    if version in editors:
        return version, editors[version]
    if not VERSION.match(version or ""):
        fail(f"이 시점의 Unity 버전을 알 수 없습니다: '{version}'")
    want = version_key(version)
    newer = sorted((v for v in editors if version_key(v) > want), key=version_key)
    same = [v for v in newer if version_key(v)[:2] == want[:2]]
    if not newer:
        fail(f"Unity {version} 또는 더 새 버전이 필요합니다. 설치된 버전: {', '.join(sorted(editors))}")
    pick = (same or newer)[0]
    return pick, editors[pick]


# ---------------------------------------------------------------- init (처음 설정)

def windows_language():
    """Windows 화면 언어. 예: ('ja-JP', '日本語 (日本)')"""
    lang = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    out = []
    for kind in (0x5C, 0x73):  # LOCALE_SNAME, LOCALE_SNATIVEDISPLAYNAME
        buf = ctypes.create_unicode_buffer(200)
        ctypes.windll.kernel32.GetLocaleInfoW(lang, kind, buf, len(buf))
        out.append(buf.value)
    return tuple(out)


def hub_projects():
    """Unity Hub의 최근 프로젝트 가운데 git으로 관리하는 폴더. 목록을 읽지 못하면 비웁니다."""
    try:
        path = Path(os.environ.get("APPDATA", "")) / "UnityHub" / "projects-v1.json"
        items = json.loads(path.read_text(encoding="utf-8-sig"))["data"].values()
        items = sorted(items, key=lambda x: x.get("lastModified") or 0, reverse=True)
        return [x["path"].replace("\\", "/") for x in items if (Path(x["path"]) / ".git").exists()]
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return []


def project_problems(path, editors):
    """이 도구로 쓸 수 없는 이유. 없으면 빈 목록입니다."""
    p = Path(path)
    version = p / "ProjectSettings" / "ProjectVersion.txt"
    if not version.is_file():
        return ["Unity 프로젝트 폴더가 아닙니다 (ProjectSettings 폴더가 바로 안에 있어야 합니다)"]
    problems = []
    if not (p / ".git").exists():
        problems.append("git 저장소가 아닙니다 (.git이 바로 안에 있어야 합니다)")
    manifest = p / "Packages" / "manifest.json"
    if not manifest.is_file() or "com.unity.inputsystem" not in manifest.read_text(encoding="utf-8-sig", errors="replace"):
        problems.append("Input System 패키지가 없습니다")
    m = re.search(r"m_EditorVersion:\s*(\S+)", version.read_text(encoding="utf-8-sig", errors="replace"))
    if m and VERSION.match(m[1]) and not any(version_key(v) >= version_key(m[1]) for v in editors):
        problems.append(f"Unity {m[1]} 또는 더 새 버전을 설치해야 합니다")
    return problems


def cmd_init(cfg, a):
    """PC와 게임 폴더를 살펴보고 알려 주기만 합니다. setting.md는 AI가 /initGameDevlog 안내에 따라 만듭니다."""
    editors = installed_editors(cfg)
    print("언어      " + "  ".join(windows_language()))
    print("설정      " + ("setting.md가 이미 있습니다" if (ROOT / "setting.md").is_file() else "setting.md 없음"))
    print("git       " + ("있음" if shutil.which("git") else "없음"))
    print("ffmpeg    " + ("있음" if shutil.which(cfg["ffmpeg"]) else "없음"))
    print("Unity     " + (", ".join(sorted(editors, key=version_key)) or "없음"))
    paths = a.paths or cfg["projects"] or hub_projects()
    print("게임 폴더" + ("" if a.paths or cfg["projects"] else " (Unity Hub의 최근 프로젝트)") + ("" if paths else "  없음"))
    for path in paths:
        print(f"  {path}  " + (" / ".join(project_problems(path, editors)) or "쓸 수 있음"))


# ---------------------------------------------------------------- history (커밋 목록)

def cmd_history(cfg, a):
    """setting.md에 적힌 모든 게임의 커밋을 최신순으로 games/게임이름/gitlist.md에 적습니다. 이미 있으면 새로 씁니다."""
    for project in cfg["projects"]:
        name = Path(project).name
        # 날짜로 시점을 찾는 --until이 커밋한 시각을 PC 시간대로 보므로 목록도 같은 시각을 적습니다.
        log = git({"project": project}, "log", "--date=format-local:%Y-%m-%d %H:%M:%S", "--format=%cd  %h  %s",
                  "--abbrev=8", check=False) if (Path(project) / ".git").exists() else ""
        if not log:
            print(f"{name}  커밋을 읽지 못했습니다")
            continue
        path = ROOT / "games" / name.lower() / "gitlist.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        # 미리보기에서도 줄이 합쳐지지 않게 코드 칸에 넣습니다.
        path.write_text(f"# {name} ({len(log.splitlines())})\n\n```\n{log}\n```\n", encoding="utf-8")
        print(f"{name}  커밋 {len(log.splitlines())}개  {path.relative_to(ROOT).as_posix()}")


# ---------------------------------------------------------------- pick / extract / clean

def cmd_pick(cfg, a):
    c = resolve(cfg, a.when)
    editor, _ = choose_editor(cfg, c["unity"])
    print(f"커밋      {c['short']}  {c['date']}  {c['subject']}")
    print(f"Unity     {c['unity']}" + ("" if editor == c["unity"] else f"  (설치돼 있지 않아 {editor}로 엽니다)"))
    sizes = [int(l.split()[3]) for l in git(cfg, "ls-tree", "-r", "-l", c["commit"]).splitlines() if l.split()[3].isdigit()]
    print(f"용량      {sum(sizes) / 1048576:.0f} MB, 파일 {len(sizes)}개")
    scenes = re.findall(r"path:\s*(\S.*\.unity)", git(cfg, "show", f"{c['commit']}:ProjectSettings/EditorBuildSettings.asset", check=False))
    print(f"빌드 씬   {', '.join(scenes) or '없음'}")
    print("직전 커밋 5개")
    for line in git(cfg, "log", "-6", "--format=%h %ad %s", "--date=short", c["commit"]).splitlines()[1:]:
        print("  " + line)


def cmd_git(cfg, a):
    # archive와 --output은 파일을 만들 수 있어 여기서는 받지 않습니다.
    if not a.args or a.args[0] == "archive" or any(x.startswith("--output") for x in a.args):
        fail("기록을 읽는 명령만 쓸 수 있습니다. 예: python scripts/devlog.py git log --oneline -20")
    sys.exit(subprocess.run(git_cmd(cfg, *a.args), env=git_env()).returncode)


def info_path(cfg, short):
    return work_dir(cfg) / f"{short}.json"


def rename_when_free(src, dest):
    # 필수 주석: 파일을 막 만든 직후에는 백신이나 편집기(VS Code)가 폴더를 잠깐 붙잡고 있어 이름 바꾸기가 거부될 수 있습니다.
    for left in range(60, -1, -1):
        try:
            return src.rename(dest)
        except PermissionError:
            if left == 0:
                fail(f"다른 프로그램이 폴더를 쓰고 있어 마무리하지 못했습니다: {src}")
            time.sleep(1)


def cmd_extract(cfg, a):
    c = resolve(cfg, a.when)
    dest = work_dir(cfg) / c["short"]
    if (dest / "ProjectSettings").is_dir():
        print(f"이미 꺼내 둔 버전입니다: {dest}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(c["short"] + ".tmp")
    if tmp.exists():
        remove_tree(cfg, tmp)
    print(f"{c['date']} 버전({c['short']})을 꺼내는 중...")
    t = time.time()
    p = subprocess.Popen(git_cmd(cfg, "archive", "--format=tar", c["commit"]), stdout=subprocess.PIPE, env=git_env())
    n = 0
    with tarfile.open(fileobj=p.stdout, mode="r|") as tar:
        for member in tar:
            tar.extract(member, tmp)
            n += member.isfile()
    # 필수 주석: tar 끝에 남은 채움 바이트를 읽어 주지 않으면 크기에 따라 git이 끝나지 못하고 멈춥니다.
    while p.stdout.read(1 << 20):
        pass
    if p.wait() != 0:
        fail("git archive가 실패했습니다.")
    rename_when_free(tmp, dest)
    c["editor"] = choose_editor(cfg, c["unity"])[0]
    c["project"] = cfg["project"]
    c["source"] = source_state(cfg)
    info_path(cfg, c["short"]).write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"파일 {n}개를 {time.time() - t:.0f}초 만에 꺼냈습니다: {dest}")


# 필수 주석: 유니티를 창 없이 실행하면 세 가지가 실제 게임과 달라집니다. 그대로 찍으면 그때 게임에 없던 문제가 찍히므로 복사본의 코드를 바꿉니다.
#  1) WaitForEndOfFrame이 영원히 끝나지 않아 그 뒤의 게임 코드가 빠집니다 -> 다음 프레임까지 기다리기로 바꿉니다.
#  2) Screen.width/height가 640x480으로 고정되어 화면 크기로 위치를 정하는 UI가 어긋납니다 -> 촬영 크기를 넣습니다.
#  3) 화면에 바로 그리는 UI(Overlay)는 찍히지 않아 DevlogRecorder가 월드 캔버스로 바꿉니다. 게임 코드가 캔버스 종류를 검사하면 다른 길로 빠져
#     UI에서 시작하는 선이나 UI로 날아가는 그림이 화면 밖으로 나갑니다 -> 바꾼 캔버스는 Overlay라고 답하게 합니다.
#     바꾼 자리에는 /*devlog*/를 넣어, 다시 적용해도 두 번 바뀌지 않게 합니다.
def ask_canvas(m):
    canvas, op, mode = m.groups()
    ours = b'(%s.worldCamera != null && %s.worldCamera.name == "DevlogUICamera")' % (canvas, canvas)
    test = b"%s.renderMode == RenderMode./*devlog*/%s" % (canvas, mode)
    answer = b"(%s || %s)" % (test, ours) if mode == b"ScreenSpaceOverlay" else b"(%s && !%s)" % (test, ours)
    return answer if op == b"==" else b"!" + answer


HEADLESS_FIXES = [
    (re.compile(rb"\bnew\s+((?:UnityEngine\s*\.\s*)?WaitForEndOfFrame)\s*\(\s*\)"), rb"(\1)null"),
    (re.compile(rb"(?<![\w.])(?:UnityEngine\s*\.\s*)?Screen\s*\.\s*width\b"), b"(%d)" % WIDTH),
    (re.compile(rb"(?<![\w.])(?:UnityEngine\s*\.\s*)?Screen\s*\.\s*height\b"), b"(%d)" % HEIGHT),
    (re.compile(rb"(?<![\w.)\]])([A-Za-z_][\w.]*)\.renderMode\s*(==|!=)\s*(?:UnityEngine\s*\.\s*)?RenderMode\s*\.\s*(ScreenSpaceOverlay|WorldSpace)\b"), ask_canvas),
]


def read_sources(project):
    """복사본의 C# 코드를 모두 읽습니다. 방금 꺼낸 파일은 백신 검사 때문에 처음 읽을 때 느려서 여러 개를 동시에 읽습니다."""
    files = [f for d in ("Assets", "Packages") for f in (project / d).rglob("*.cs") if f.parent.name != "__Devlog"]
    with ThreadPoolExecutor(16) as pool:
        return list(zip(files, pool.map(Path.read_bytes, files)))


def fix_headless(sources):
    total = 0
    for f, body in sources:
        if not any(word in body for word in (b"WaitForEndOfFrame", b"Screen", b"renderMode")):
            continue
        n = 0
        for pattern, new in HEADLESS_FIXES:
            body, k = pattern.subn(new, body)
            n += k
        if n:
            f.write_bytes(body)
            total += n
    if total:
        print(f"복사본 수정: 창 없이도 실제 게임과 똑같이 돌도록 {total}곳을 바꿈")


def isolate(cfg, project):
    """복사본이 사용자의 실제 세이브나 외부 서비스를 건드리지 않게 합니다."""
    # 필수 주석: 유니티의 세이브 폴더와 PlayerPrefs는 '회사 이름/제품 이름'으로 정해집니다.
    # 옛 버전의 이름이 지금 게임과 같으면 실제 세이브를 덮어쓰므로, 복사본의 회사 이름을 바꿔 완전히 분리합니다.
    settings = project / "ProjectSettings" / "ProjectSettings.asset"
    text = settings.read_bytes()
    text, n = re.subn(rb"(?m)^  companyName: .*$", b"  companyName: DevlogMaker", text, count=1)
    if not n:
        fail("복사본의 회사 이름을 바꾸지 못했습니다. 실제 세이브를 덮어쓸 수 있어 멈춥니다.")
    settings.write_bytes(text)
    for item in load_game(cfg).get("remove", []):
        gone = [p for p in item["paths"] if remove_asset(project, p)]
        if gone:
            print(f"복사본에서 뺌: {', '.join(gone)} ({item['why']})")
    for patch in load_game(cfg).get("patches", []):
        f = project / patch["file"]
        if not f.is_file():
            continue
        body = f.read_bytes()
        find, replace = patch["find"].encode("utf-8"), patch["replace"].encode("utf-8")
        if find in body:
            f.write_bytes(body.replace(find, replace))
            print(f"복사본 수정: {patch['why']}")
        elif replace not in body:
            fail(f"복사본 수정 실패 - {patch['file']}에서 바꿀 내용을 찾지 못했습니다({patch['why']}). games/{cfg['game']}.json을 이 시점에 맞게 고치세요.")


def remove_asset(project, path):
    """복사본의 Assets 안에 있는 에셋 하나를 지웁니다."""
    assets, target = (project / "Assets").resolve(), (project / path).resolve()
    if assets not in target.parents:
        fail(f"복사본의 Assets 밖은 지우지 않습니다: {path}")
    if not target.exists():
        return False
    delete_folder(target) if target.is_dir() else target.unlink()
    target.with_name(target.name + ".meta").unlink(missing_ok=True)
    return True


def delete_folder(path):
    def writable(func, target, _):
        os.chmod(target, stat.S_IWRITE)
        func(target)
    # 파이썬 3.12부터 인자 이름이 바뀌었습니다.
    shutil.rmtree(path, **{"onexc" if sys.version_info >= (3, 12) else "onerror": writable})


def remove_tree(cfg, path):
    # 필수 주석: 작업 폴더 바로 아래의 '커밋 번호' 폴더만 지웁니다. 경로 실수로 다른 폴더를 지우지 않게 하는 안전장치입니다.
    path = Path(path).resolve()
    if path.parent != work_dir(cfg).resolve() or not re.fullmatch(r"[0-9a-f]{8}(\.tmp)?", path.name):
        fail(f"작업 폴더 밖은 지우지 않습니다: {path}")
    delete_folder(path)


def cmd_clean(cfg, a):
    # setting.md를 다른 게임으로 바꾼 뒤에도 폴더 이름(커밋 번호 8자리)으로 지울 수 있게 합니다.
    known = re.fullmatch(r"[0-9a-f]{8}", a.when) and (work_dir(cfg) / a.when).is_dir()
    short = a.when if known else resolve(cfg, a.when)["short"]
    dest = work_dir(cfg) / short
    if dest.exists():
        remove_tree(cfg, dest)
        print(f"지웠습니다: {dest}")
    else:
        print("지울 폴더가 없습니다.")
    info_path(cfg, short).unlink(missing_ok=True)


# ---------------------------------------------------------------- record

def free_memory_gb():
    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (k, ctypes.c_ulonglong) for k in ("total", "avail", "tpage", "apage", "tvirt", "avirt", "ext")]
    s = Status()
    s.length = ctypes.sizeof(s)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.avail / 1024 ** 3


def cmd_record(cfg, a):
    c = resolve(cfg, a.when)
    project = work_dir(cfg) / c["short"]
    if not (project / "ProjectSettings").is_dir():
        fail(f"먼저 꺼내 주세요: python scripts/devlog.py extract {c['short']}")
    if free_memory_gb() < 3 and not a.force:
        fail(f"남은 메모리가 {free_memory_gb():.1f}GB라 Unity를 하나 더 켜기 어렵습니다. 다른 프로그램을 닫거나 --force를 붙이세요.")
    editor, exe = choose_editor(cfg, c["unity"])
    isolate(cfg, project)
    sources = read_sources(project)
    if any(b"SteamAPI.Init" in body for _, body in sources):
        fail(f"이 버전은 실행하면 스팀에 연결되어 업적이 실제 계정에 기록될 수 있습니다. games/{cfg['game']}.json에 연결을 막는 수정을 추가하세요.")
    fix_headless(sources)

    inject = project / "Assets" / "__Devlog"
    if inject.exists():
        shutil.rmtree(inject)
    inject.mkdir(parents=True)
    shutil.copy(ROOT / "unity" / "DevlogRecorder.cs", inject)
    if a.scenario:
        scenario = Path(a.scenario)
        if not scenario.is_file():
            fail(f"시나리오 파일이 없습니다: {scenario}")
        shutil.copy(scenario, inject / "DevlogScenario.cs")

    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = out / "result.json"
    result.unlink(missing_ok=True)
    log = out / "unity.log"
    log.unlink(missing_ok=True)
    alive = out / "alive"  # 게임이 돌아가는 동안 1초마다 새로 써지는 파일
    alive.unlink(missing_ok=True)

    # 필수 주석: -disableaudio로 소리를 끕니다. 창이 없는데 게임 소리만 스피커로 나가기 때문이고, 영상에는 원래 소리가 들어가지 않습니다.
    # 게임 뷰의 음소거 버튼(EditorUtility.audioMasterMute)은 이 PC의 모든 유니티가 함께 쓰는 설정이라, 쓰면 사용자의 유니티까지 조용해집니다.
    args = [str(exe), "-batchmode", "-disableaudio", "-projectPath", str(project), "-logFile", str(log), "-accept-apiupdate",
            "-executeMethod", "DevlogBoot.Run", "-devlogOut", str(out), "-devlogFfmpeg", cfg["ffmpeg"],
            "-devlogSize", f"{WIDTH}x{HEIGHT}", "-devlogFps", str(FPS)]
    if a.scene:
        args += ["-devlogScene", a.scene]

    print(f"Unity {editor}로 {c['date']} 버전을 창 없이 실행합니다. 첫 실행은 에셋을 모두 읽어 몇 분 걸립니다.")
    t = time.time()
    # 필수 주석: 사용자가 같은 PC로 작업 중일 수 있어 우선순위를 낮춥니다.
    p = subprocess.Popen(args, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    pos, code = 0, None
    try:
        while True:
            code = p.poll()
            pos = print_progress(log, pos)
            if code is not None:
                break
            if time.time() - t > a.timeout:
                print(f"{a.timeout}초가 지나 멈춥니다.")
                break
            if alive.exists() and time.time() - alive.stat().st_mtime > FROZEN:
                print(f"게임이 {FROZEN}초 넘게 멈춰 있어 끕니다. 마지막으로 하던 일은 로그 끝에 있습니다.")
                break
            time.sleep(1)
    finally:
        if p.poll() is None:
            # 방금 직접 켠 Unity와 그 자식 프로세스만 끕니다.
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        alive.unlink(missing_ok=True)
    print(f"걸린 시간 {time.time() - t:.0f}초, 종료 코드 {code}")

    if result.exists():
        r = json.loads(result.read_text(encoding="utf-8"))
        for clip in r["clips"]:
            print(f"  영상 {clip['name']}.mp4  {clip['frames'] / FPS:.1f}초")
        for photo in r["photos"]:
            print(f"  사진 {photo}.png")
        if r["gameErrors"]:
            print(f"  게임 오류 로그 {r['gameErrors']}개. 처음 몇 개:")
            for e in r["errorSamples"]:
                print("    " + e)
        if r["error"]:
            print("촬영이 중간에 멈췄습니다: " + r["error"])
            sys.exit(1)
        return
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    compile_errors = sorted(set(re.findall(r"^.*error CS\d+.*$", text, re.M)))
    if compile_errors:
        print("컴파일 오류:")
        print("\n".join("  " + e for e in compile_errors[:15]))
    fail(f"촬영 결과가 없습니다. 로그를 확인하세요: {log}")


def print_progress(log, pos):
    if not log.exists():
        return pos
    with open(log, "rb") as f:
        f.seek(pos)
        chunk = f.read()
    cut = chunk.rfind(b"\n") + 1
    for line in chunk[:cut].decode("utf-8", "replace").splitlines():
        if line.startswith("[DEVLOG]"):
            print("  " + line[8:].strip(), flush=True)
    return pos + cut


# ---------------------------------------------------------------- 영상 -> 모아 보기, GIF

def ffmpeg(cfg, *args):
    r = subprocess.run([cfg["ffmpeg"], "-y", "-loglevel", "error", *map(str, args)], capture_output=True)
    if r.returncode != 0:
        fail("ffmpeg: " + r.stderr.decode("utf-8", "replace").strip()[-600:])


def duration(cfg, src):
    probe = Path(cfg["ffmpeg"]).with_name("ffprobe.exe")
    r = subprocess.run([str(probe), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)], capture_output=True)
    return float(r.stdout or 0)


def cmd_sheet(cfg, a):
    out = Path(a.out) if a.out else Path(a.src).with_suffix(".sheet.jpg")
    n = a.cols * a.rows
    sec = duration(cfg, a.src)
    ffmpeg(cfg, "-i", a.src, "-vf", f"fps={n / max(sec, 0.1):.4f},scale=480:-2,tile={a.cols}x{a.rows}:padding=4", "-frames:v", 1, "-q:v", 3, out)
    print(f"{out}  ({sec:.1f}초를 {n}장으로, 한 장 간격 {sec / n:.2f}초)")


def cmd_gif(cfg, a):
    width, fps = a.width, a.fps
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    crop = f"crop={a.crop}," if a.crop else ""
    while True:
        chain = f"[0:v]{crop}fps={fps},scale={width}:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
        ffmpeg(cfg, "-ss", a.start, "-t", a.len, "-i", a.src, "-filter_complex", chain, "-loop", 0, out)
        mb = out.stat().st_size / 1048576
        if mb <= a.max_mb or width <= 360:
            break
        # 화질보다 용량을 먼저 맞춥니다. 프레임을 줄이고, 그래도 크면 폭을 줄입니다.
        if fps > 10:
            fps -= 3 if fps > 12 else 2
        else:
            width = int(width * 0.85) // 2 * 2
    print(f"{out}  {mb:.1f}MB, 폭 {width}, 초당 {fps}장, {a.len}초")


def cmd_photo(cfg, a):
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    crop = f"crop={a.crop}," if a.crop else ""
    ffmpeg(cfg, "-i", a.src, "-vf", f"{crop}scale='min({a.width},iw)':-2:flags=lanczos", "-frames:v", 1, out)
    print(f"{out}  {out.stat().st_size / 1048576:.1f}MB")


# ---------------------------------------------------------------- build / check

def cmd_build(cfg, a):
    sys.path.insert(0, str(Path(__file__).parent))
    import post_html
    out = post_html.build(Path(a.post), cfg.get("language"))
    print(f"만들었습니다: {out}")


def cmd_check(cfg, a):
    sys.path.insert(0, str(Path(__file__).parent))
    import post_html
    problems = post_html.check(Path(a.post), cfg)
    infos = [json.loads(f.read_text(encoding="utf-8")) for f in work_dir(cfg).glob("*.json")]
    saved = [i["source"] for i in infos if i.get("project") == cfg["project"]]
    if saved:
        same = saved[-1] == source_state(cfg)
        print("원본 저장소: " + ("꺼낼 때와 똑같습니다." if same else "꺼낼 때와 다릅니다. 사용자가 그동안 직접 작업했다면 정상입니다."))
    if problems:
        print("확인할 점:")
        for p in problems:
            print("  - " + p)
        sys.exit(1)
    print("이상 없습니다.")


# ---------------------------------------------------------------- 명령 정의

def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", help="setting.md에 게임이 여럿일 때 고를 게임 이름. 명령보다 앞에 적습니다")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="처음 설정할 때 언어, 설치된 프로그램, 게임 폴더 확인 (아무것도 만들지 않음)")
    p.add_argument("paths", nargs="*", help="확인할 게임 폴더. 없으면 setting.md나 Unity Hub의 최근 프로젝트를 봅니다")
    sub.add_parser("history", help="setting.md에 적힌 게임의 커밋 목록을 games/게임이름/gitlist.md에 적기")
    p = sub.add_parser("pick", help="날짜나 커밋으로 시점 확인")
    p.add_argument("when")
    p = sub.add_parser("git", help="원본 기록을 읽기 전용으로 보기 (log, show, diff, grep 등)")
    p.add_argument("args", nargs=argparse.REMAINDER)
    p = sub.add_parser("extract", help="옛 버전을 작업 폴더로 복사")
    p.add_argument("when")
    p = sub.add_parser("clean", help="꺼낸 옛 버전 지우기")
    p.add_argument("when")

    p = sub.add_parser("record", help="옛 버전을 실행해 촬영")
    p.add_argument("when")
    p.add_argument("--scenario", help="DevlogScenario 클래스가 든 .cs 파일. 없으면 탐색 촬영만 합니다")
    p.add_argument("--out", required=True, help="영상과 사진을 둘 폴더")
    p.add_argument("--scene", help="열 씬 경로. 없으면 빌드 설정의 첫 씬")
    p.add_argument("--timeout", type=int, default=2400, help="최대 실행 시간(초)")
    p.add_argument("--force", action="store_true", help="메모리가 부족해도 실행")

    p = sub.add_parser("sheet", help="영상을 한 장으로 모아 보기")
    p.add_argument("src")
    p.add_argument("--out")
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--rows", type=int, default=3)

    p = sub.add_parser("gif", help="영상 일부를 GIF로")
    p.add_argument("src")
    p.add_argument("--out", required=True)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--len", type=float, default=4)
    p.add_argument("--crop", help="자를 영역 폭:높이:왼쪽:위 (원본 픽셀)")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--fps", type=int, default=15)
    p.add_argument("--max-mb", type=float, default=8)

    p = sub.add_parser("photo", help="사진을 자르고 줄이기")
    p.add_argument("src")
    p.add_argument("--out", required=True)
    p.add_argument("--crop", help="자를 영역 폭:높이:왼쪽:위 (원본 픽셀)")
    p.add_argument("--width", type=int, default=1280, help="이보다 크면 줄입니다")

    p = sub.add_parser("build", help="post.md를 post.html로")
    p.add_argument("post")
    p = sub.add_parser("check", help="올리기 전 검사")
    p.add_argument("post")

    a = ap.parse_args()
    # 이미 찍은 파일만 다루는 명령은 어느 게임인지 몰라도 됩니다.
    cfg = load_config(a.game, need_game=a.cmd not in ("init", "history", "sheet", "gif", "photo", "build"),
                      need_setting=a.cmd != "init")
    if a.cmd in ("record", "sheet", "gif", "photo") and not shutil.which(cfg["ffmpeg"]):
        fail("ffmpeg를 찾지 못했습니다. 설치한 뒤 setting.md의 'ffmpeg:' 뒤에 위치를 적어 주세요. 예: D:/ffmpeg/bin/ffmpeg.exe")
    globals()["cmd_" + a.cmd](cfg, a)


if __name__ == "__main__":
    main()
