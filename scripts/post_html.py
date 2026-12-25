# -*- coding: utf-8 -*-
"""post.md를 게시판에 붙여넣을 수 있는 post.html로 바꾸고, 올리기 전에 검사합니다.

post.md 형식
  ---
  제목: 게시판 제목 칸에 들어갈 글 (title: 로 적어도 됩니다)
  ---
  > 첫머리 요약 (조금 크게)
  ## 소제목
  본문. 줄을 바꾸면 그대로 줄이 바뀝니다. **굵게**, [링크 글자](https://주소)
  ![그림 설명](1_shop.gif)
  - 목록
  ***            장면 전환 표시
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 글자 크기(px). 게시판 기본 글자(14~16px)와 어울리는 값입니다.
SIZE = {"heading": 21, "lead": 18, "body": 16, "caption": 13}
IMAGE_TYPES = {".gif", ".png", ".jpg", ".jpeg", ".webp"}


# ---------------------------------------------------------------- 읽기

def parse(path):
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        raise SystemExit(f"오류: {path} 맨 위에 '---'로 감싼 제목이 없습니다.")
    title = re.search(r"^(?:제목|title):\s*(.+)$", m[1], re.M | re.I)
    if not title:
        raise SystemExit("오류: 맨 위 칸에 '제목:'이 없습니다.")
    blocks, number = [], 0
    for chunk in re.split(r"\n\s*\n", m[2].strip()):
        chunk = chunk.strip()
        if not chunk:
            continue
        image = re.fullmatch(r"!\[(.+?)\]\((.+?)\)", chunk, re.S)
        if image:
            number += 1
            blocks.append({"type": "image", "text": image[1].strip(), "file": image[2].strip(), "n": number})
        elif chunk == "***":
            blocks.append({"type": "break", "text": "· · ·"})
        elif chunk.startswith("## "):
            blocks.append({"type": "heading", "text": chunk[3:].strip()})
        elif chunk.startswith("> "):
            blocks.append({"type": "lead", "text": re.sub(r"^> ?", "", chunk, flags=re.M)})
        elif chunk.startswith("- "):
            blocks.append({"type": "list", "text": re.sub(r"^- ", "· ", chunk, flags=re.M)})
        else:
            blocks.append({"type": "body", "text": chunk})
    return title[1].strip(), blocks


# ---------------------------------------------------------------- 쓰기

def inline(text):
    t = html.escape(text, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t, flags=re.S)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', t)
    return t.replace("\n", "<br>")


def plain(text):
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", text, flags=re.S)
    return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", t)


# 필수 주석: 게시판 편집기는 <style>, class, <h2> 같은 것을 지우거나 자기 모양으로 바꾸는 경우가 많습니다.
# 그래서 문단마다 정렬과 글자 크기를 직접 적고, 문단 사이는 빈 줄로 띄웁니다. 글자색은 어두운 화면에서 안 보일 수 있어 설명글 회색만 씁니다.
# 필수 주석: CKEditor 4와 TinyMCE는 붙여넣을 때 style을 통째로 지웁니다. 그래도 옛날 방식인 align과 <font size>는 남기므로 같은 값을 두 번 적습니다.
FONT_PX = {1: 10, 2: 13, 3: 16, 4: 18, 5: 24, 6: 32, 7: 48}  # <font size> 단계별 실제 크기


def font_step(size):
    return min(FONT_PX, key=lambda step: (abs(FONT_PX[step] - size), -step))


def para(content, size, bold=False, color=None):
    style = f"font-size: {size}px;" + (f" color: {color};" if color else "")
    inner = f'<font size="{font_step(size)}"><span style="{style}">{content}</span></font>'
    return f'<p align="center" style="text-align: center;">{"<b>" + inner + "</b>" if bold else inner}</p>'


BLANK = '<p align="center" style="text-align: center;"><br></p>'


def is_korean(language):
    """setting.md의 언어. 비어 있으면 한국어입니다. 한국어가 아니면 도구가 넣는 글자는 모두 영어로 나옵니다."""
    return not language or bool(re.match(r"한국|한글|ko", language, re.I))


def caption(b, korean):
    return f"[{'그림' if korean else 'Image'} {b['n']}] {b['text']}"


def render(blocks, korean, preview):
    out = []
    for i, b in enumerate(blocks):
        if i:
            out.append(BLANK)
        kind = b["type"]
        if kind == "heading":
            if i:
                out.append(BLANK)
            out.append(para(inline(b["text"]), SIZE["heading"], bold=True))
        elif kind == "lead":
            out.append(para(inline(b["text"]), SIZE["lead"], bold=True))
        elif kind == "image":
            # 복사되는 글에는 그림 대신 빈 줄이 들어갑니다. 게시판에서 그 줄을 누르고 그림을 올리면 설명글 바로 위에 들어갑니다.
            name = html.escape(b["file"])
            out.append(f'<figure><img src="{name}" alt="{html.escape(b["text"])}"><figcaption>{"올릴 파일" if korean else "Upload"} {name}</figcaption></figure>' if preview else BLANK)
            out.append(para(inline(caption(b, korean)), SIZE["caption"], color="#888888"))
        else:
            out.append(para(inline(b["text"]), SIZE["body"]))
    return "\n".join(out)


def render_plain(blocks, korean=True):
    return "\n\n".join("\n" + caption(b, korean) if b["type"] == "image" else plain(b["text"]) for b in blocks)


def build(folder, language=None):
    korean = is_korean(language)
    title, blocks = parse(folder / "post.md")
    payload = {"title": title, "html": render(blocks, korean, preview=False), "text": render_plain(blocks, korean)}
    page = (ROOT / "templates" / "post.html").read_text(encoding="utf-8")
    page = page.replace("{{언어}}", "ko" if korean else "en")
    page = page.replace("{{제목}}", html.escape(title))
    page = page.replace("{{본문}}", render(blocks, korean, preview=True))
    page = page.replace("{{복사할내용}}", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))
    out = folder / "post.html"
    out.write_text(page, encoding="utf-8")
    return out


# ---------------------------------------------------------------- 검사

LEAKS = [
    (r"[A-Za-z]:[\\/](?!/)", "내 PC 경로"),
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "메일 주소"),
    (r"api/webhooks|gh[pousr]_[A-Za-z0-9]{20}|sk-[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}", "비밀 주소나 키"),
    (r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{8,40}\b", "커밋 번호로 보이는 글자"),
    (r"TODO|\?\?\?|여기에 (적|써|입력)|\{\{", "다 쓰지 않은 자리"),
]


def check(folder, cfg):
    title, blocks = parse(folder / "post.md")
    problems = []
    page = folder / "post.html"
    if not page.exists() or page.stat().st_mtime < (folder / "post.md").stat().st_mtime:
        problems.append("post.html이 없거나 post.md보다 오래됐습니다. build를 다시 실행하세요.")

    text = title + "\n" + render_plain(blocks)
    for pattern, name in LEAKS:
        found = re.search(pattern, text)
        if found:
            problems.append(f"{name}가 글에 있습니다: {found[0]}")

    images = [b for b in blocks if b["type"] == "image"]
    if not images:
        problems.append("그림이 하나도 없습니다.")
    for b in images:
        f = folder / b["file"]
        if not f.is_file():
            problems.append(f"그림 {b['n']} 파일이 없습니다: {b['file']}")
            continue
        if not b["file"].startswith(f"{b['n']}_"):
            problems.append(f"{b['n']}번째 그림의 파일 이름은 {b['n']}_로 시작해야 찾기 쉽습니다: {b['file']}")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", b["file"]):
            problems.append(f"일부 게시판에서 깨질 수 있으니 파일 이름은 영문으로 하세요: {b['file']}")
        if f.stat().st_size > 10 * 1048576:
            problems.append(f"{b['file']}이 {f.stat().st_size / 1048576:.0f}MB입니다. 10MB보다 작게 줄이세요.")
    used = {b["file"] for b in images}
    for f in sorted(folder.iterdir()):
        if f.suffix.lower() in IMAGE_TYPES and f.name not in used:
            problems.append(f"글에 쓰지 않은 그림이 있습니다: {f.name}")
    print(f"제목 {len(title)}자, 본문 {len(plain(' '.join(b['text'] for b in blocks if b['type'] != 'image')))}자, 그림 {len(images)}개")
    return problems
