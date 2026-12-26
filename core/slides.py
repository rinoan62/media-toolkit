import math
import re
import uuid

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from .config import OUTPUT_DIR

# nền, chữ tiêu đề, chữ nội dung, màu nhấn, font tiêu đề, font nội dung
THEMES = {
    "minimal":  ("FFFFFF", "111111", "333333", "888888", "Arial", "Arial"),
    "modern":   ("F4F7FB", "14325C", "27364B", "2F80ED", "Calibri", "Calibri"),
    "dark":     ("15171C", "FFFFFF", "D7DAE0", "4FD1C5", "Calibri", "Calibri"),
    "academic": ("FBF8F1", "5A1E1E", "2B2B2B", "A67C37", "Times New Roman", "Times New Roman"),
}
BULLET = re.compile(r"^(\s*)(?:[-*+•]|\d+[.)])\s+(.*)")
MAX_LINES = 10


def _clean(s):
    return re.sub(r"(\*\*|__|`)", "", s).strip()


def parse(text):
    """Trả về (tiêu đề bài, [(tiêu đề slide, [(cấp, ý)])])."""
    lines = [l.rstrip().expandtabs(4) for l in text.splitlines() if l.strip() and l.strip() != "---"]
    markdown = any(re.match(r"#{1,2}\s", l) for l in lines)
    title, slides, indents = "", [], []

    for line in lines:
        head = re.match(r"(#{1,6})\s+(.*)", line)
        bullet = BULLET.match(line)
        if head and len(head[1]) == 1 and not title and not slides:
            title = _clean(head[2])
        elif (head and len(head[1]) <= 2) or (not markdown and not bullet and not line[0].isspace()):
            slides.append((_clean(head[2] if head else line), []))
            indents = []
        else:
            if not slides:
                slides.append((title or "Nội dung", []))
            if bullet:
                width = len(bullet[1])
                while indents and width < indents[-1]:
                    indents.pop()
                if not indents or width > indents[-1]:
                    indents.append(width)
                slides[-1][1].append((min(len(indents) - 1, 2), _clean(bullet[2])))
            else:
                slides[-1][1].append((0, _clean(head[2] if head else line)))
                indents = []
    return title or (slides[0][0] if slides else ""), slides


def paginate(bullets):
    pages, used = [[]], 0
    for level, text in bullets:
        # ý quá dài được cắt ra để không tràn khỏi slide
        while text:
            cut = len(text) if len(text) <= 400 else (text.rfind(" ", 0, 400) if " " in text[:400] else 400)
            part, text = text[:cut], text[cut:].strip()
            cost = max(1, math.ceil(len(part) / (68 - level * 6)))
            if pages[-1] and used + cost > MAX_LINES:
                pages.append([])
                used = 0
            pages[-1].append((level, part))
            used += cost
    return pages


def _style(frame, size, color, font, bold=False):
    frame.word_wrap = True
    for p in frame.paragraphs:
        p.font.size = Pt(size - p.level * 2)
        p.font.color.rgb = RGBColor.from_string(color)
        p.font.name = font
        p.font.bold = bold
        p.space_after = Pt(6)


def _place(shape, x, y, w, h):
    shape.left, shape.top, shape.width, shape.height = map(Inches, (x, y, w, h))


def _new_slide(prs, layout, theme):
    bg, _, _, accent, _, _ = theme
    slide = prs.slides.add_slide(prs.slide_layouts[layout])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = RGBColor.from_string(bg)
    bar = slide.shapes.add_shape(1, 0, 0, Inches(0.18), prs.slide_height)
    bar.fill.solid()
    bar.fill.fore_color.rgb = RGBColor.from_string(accent)
    bar.line.fill.background()
    return slide


def build(text, theme_name="modern"):
    title, slides = parse(text)
    if not slides and not title:
        raise ValueError("Dàn ý trống")
    theme = THEMES.get(theme_name, THEMES["modern"])
    _, head_color, body_color, accent, head_font, body_font = theme

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    cover = _new_slide(prs, 0, theme)
    main, sub = cover.placeholders[0], cover.placeholders[1]
    _place(main, 1, 1.8, 11.3, 2.6)
    _place(sub, 1, 4.6, 11.3, 0.8)
    main.text = title
    sub.text = ""
    _style(main.text_frame, 44 if len(title) < 60 else 32, head_color, head_font, True)
    _style(sub.text_frame, 20, accent, body_font)

    for heading, bullets in slides:
        for n, page in enumerate(paginate(bullets)):
            slide = _new_slide(prs, 1, theme)
            head, body = slide.placeholders[0], slide.placeholders[1]
            _place(head, 0.8, 0.35, 11.7, 1.25)
            _place(body, 0.8, 1.85, 11.7, 5.15)
            head.text = heading + (" (tiếp)" if n else "")
            head.text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT
            head.text_frame.vertical_anchor = MSO_ANCHOR.BOTTOM
            _style(head.text_frame, 34 if len(heading) < 50 else 26, head_color, head_font, True)
            body.text_frame.text = "\n".join(t for _, t in page)
            for p, (level, _) in zip(body.text_frame.paragraphs, page):
                p.level = level
            _style(body.text_frame, 24, body_color, body_font)

    name = f"slides-{uuid.uuid4().hex[:8]}.pptx"
    prs.save(OUTPUT_DIR / name)
    return name
