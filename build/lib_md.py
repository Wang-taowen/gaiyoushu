# -*- coding: utf-8 -*-
"""Markdown 子集渲染 + 公式抽取（数学公式由 KaTeX 预渲染为静态 HTML）"""
import re, html, json, os, subprocess, sys

MATH_RE = re.compile(r'@@M(\d{6})@@')
CID_RE = re.compile(r'(?<![A-Za-z0-9])C(\d{2,3})(?![\dA-Za-z])')
URL_RE = re.compile(r'(https?://[^\s<>"）)]+)')


def extract_math(text, start=0):
    """抽取 $$...$$ 与 $...$，替换为占位符。返回 (text, items)"""
    items = []

    def add(tex, display):
        idx = start + len(items) + 1
        items.append({'id': 'M%06d' % idx, 'tex': tex.strip(), 'display': display})
        return '@@M%06d@@' % idx

    # 展示公式（可跨行）
    def drep(m):
        return '\n\n' + add(m.group(1), True) + '\n\n'
    text = re.sub(r'\$\$(.+?)\$\$', drep, text, flags=re.S)
    # 行内公式（不跨行）
    def irep(m):
        return add(m.group(1), False)
    text = re.sub(r'\$(?!\$)([^\n$]+?)\$(?!\$)', irep, text)
    return text, items


def run_katex(items, workdir):
    src = os.path.join(workdir, 'math_in.json')
    dst = os.path.join(workdir, 'math_out.json')
    with open(src, 'w', encoding='utf-8') as f:
        json.dump(items, f, ensure_ascii=False)
    node = subprocess.run(['node', os.path.join(workdir, 'render_math.js'), src, dst],
                          capture_output=True, text=True, encoding='utf-8')
    if node.returncode != 0:
        print(node.stdout[-2000:], node.stderr[-2000:])
        raise SystemExit('katex render failed')
    print(node.stdout.strip())
    with open(dst, encoding='utf-8') as f:
        return json.load(f)


def fill_math(html_text, rendered):
    def rep(m):
        return rendered.get(m.group(0).strip('@'), m.group(0))
    return MATH_RE.sub(lambda m: rendered.get('M' + m.group(1), m.group(0)), html_text)


def inline(text, link_cids=True, content_page=None, content_title=None):
    """行内元素：转义、粗体、代码、链接、C 编号"""
    text = html.escape(text, quote=False)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)

    def urlrep(m):
        u = m.group(1)
        return '<a class="ext-link" href="%s" target="_blank" rel="noopener">%s</a>' % (u, u)
    text = URL_RE.sub(urlrep, text)

    if link_cids and content_page:
        def cidrep(m):
            cid = 'C' + m.group(1)
            pg = content_page(cid)
            if not pg or pg == '#':
                return m.group(0)
            label = content_title(cid) if content_title else cid
            return '<a class="cid-link" href="%s">%s</a>' % (pg, html.escape(label))
        pieces = re.split(r'(<a\b[^>]*>.*?</a>|<code>.*?</code>)', text)
        text = ''.join(part if i % 2 else CID_RE.sub(cidrep, part) for i, part in enumerate(pieces))
    return text


def is_table_sep(line):
    s = line.strip()
    if not s.startswith('|') and '|' not in s:
        return False
    cells = [c.strip() for c in s.strip('|').split('|')]
    return len(cells) > 0 and all(re.fullmatch(r':?-{2,}:?', c or '') for c in cells)


def split_pipe_row(line):
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|'):
        s = s[:-1]
    return [c.strip() for c in s.split('|')]


def render_table(rows, inline_fn):
    if not rows:
        return ''
    head = rows[0]
    body = rows[1:]
    empty_head = all(not c.strip() for c in head)
    out = ['<div class="md-table-wrap"><table class="md-table">']
    if not empty_head:
        out.append('<thead><tr>')
        out += ['<th>%s</th>' % inline_fn(c) for c in head]
        out.append('</tr></thead>')
    out.append('<tbody>')
    for r in body:
        out.append('<tr>' + ''.join('<td>%s</td>' % inline_fn(c) for c in r) + '</tr>')
    out.append('</tbody></table></div>')
    return ''.join(out)


def md_to_html(text, inline_fn, heading_prefix='h', skip_h1=True):
    """渲染 Markdown 子集。返回 (html, toc[(level,id,text)])"""
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    lines = text.split('\n')
    out = []
    toc = []
    hcount = [0]
    i = 0
    first_h1_skipped = False

    def heading(level, content):
        nonlocal first_h1_skipped
        if level == 1 and skip_h1 and not first_h1_skipped and hcount[0] == 0:
            first_h1_skipped = True
            return
        hcount[0] += 1
        hid = '%s-%d' % (heading_prefix, hcount[0])
        lv = 2 if level <= 2 else min(level, 4)  # ## 保持 h2
        txt = inline_fn(strip_md(content))
        toc.append((level, hid, strip_md(content)))
        out.append('<h%d id="%s">%s</h%d>' % (lv, hid, txt, lv))

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        # 标题
        m = re.match(r'^(#{1,6})\s+(.*)$', s)
        if m:
            heading(len(m.group(1)), m.group(2))
            i += 1
            continue
        # 分隔线
        if re.fullmatch(r'-{3,}|\*{3,}|_{3,}', s):
            out.append('<hr>')
            i += 1
            continue
        # 展示公式占位符单独一行
        if re.fullmatch(r'@@M\d{6}@@', s):
            out.append('<div class="math-display">%s</div>' % s)
            i += 1
            continue
        # 引用
        if s.startswith('>'):
            buf = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                buf.append(re.sub(r'^\s*>\s?', '', lines[i]))
                i += 1
            out.append('<blockquote>%s</blockquote>' % inline_fn(' '.join(buf)))
            continue
        # 无序列表
        m = re.match(r'^\s*[-*+]\s+(.*)$', line)
        if m:
            items = []
            while i < len(lines):
                mm = re.match(r'^\s*[-*+]\s+(.*)$', lines[i])
                if not mm:
                    break
                items.append(mm.group(1).strip())
                i += 1
            out.append('<ul>' + ''.join('<li>%s</li>' % inline_fn(x) for x in items) + '</ul>')
            continue
        # 有序列表
        m = re.match(r'^\s*\d+[.、]\s+(.*)$', line)
        if m:
            items = []
            while i < len(lines):
                mm = re.match(r'^\s*\d+[.、]\s+(.*)$', lines[i])
                if not mm:
                    break
                items.append(mm.group(1).strip())
                i += 1
            out.append('<ol>' + ''.join('<li>%s</li>' % inline_fn(x) for x in items) + '</ol>')
            continue
        # 管道表格
        if '|' in s and i + 1 < len(lines) and is_table_sep(lines[i + 1]):
            rows = [split_pipe_row(s)]
            i += 2
            while i < len(lines) and '|' in lines[i] and lines[i].strip():
                rows.append(split_pipe_row(lines[i]))
                i += 1
            out.append(render_table(rows, inline_fn))
            continue
        # 原始 HTML 表格
        if re.match(r'^<(table|div|p|ul|ol)\b', s, re.I):
            buf = []
            tag = re.match(r'^<(\w+)', s).group(1).lower()
            while i < len(lines):
                buf.append(lines[i])
                if re.search(r'</%s>' % tag, lines[i], re.I):
                    i += 1
                    break
                i += 1
            raw = '\n'.join(buf)
            if tag == 'table':
                out.append('<div class="table-scroll">%s</div>' % raw)
            else:
                out.append(raw)
            continue
        # 段落
        buf = []
        while i < len(lines):
            l = lines[i]
            if not l.strip():
                break
            st = l.strip()
            if re.match(r'^(#{1,6})\s+', st) or re.fullmatch(r'-{3,}', st) or re.match(r'^<(table|div|p|ul|ol)\b', st, re.I):
                break
            if re.match(r'^\s*[-*+]\s+', l) or re.match(r'^\s*\d+[.、]\s+', l) or st.startswith('>'):
                break
            if re.fullmatch(r'@@M\d{6}@@', st):
                break
            buf.append(l.rstrip('\n'))
            i += 1
        if buf:
            out.append('<p>%s</p>' % render_paragraph(buf, inline_fn))
    return '\n'.join(out), toc


def strip_md(t):
    t = re.sub(r'\*\*(.+?)\*\*', r'\1', t)
    t = re.sub(r'`([^`]+)`', r'\1', t)
    return t.strip()


def render_paragraph(lines, inline_fn):
    parts = []
    for idx, l in enumerate(lines):
        hard = l.endswith('  ')
        content = l.strip()
        parts.append(content)
        if idx < len(lines) - 1:
            if hard:
                parts.append('<br>')
            else:
                prev = content[-1:] if content else ''
                nxt = lines[idx + 1].strip()[:1]
                if re.match(r'[A-Za-z0-9,.;:)\]]', prev) and re.match(r'[A-Za-z0-9(\[]', nxt):
                    parts.append(' ')
    joined = ''.join(parts)
    return inline_fn(joined, is_html=True) if False else inline_pieces(joined, inline_fn)


def inline_pieces(joined, inline_fn):
    """对段落中已有的 <br> 保留，其余按行内规则处理"""
    chunks = joined.split('<br>')
    return '<br>'.join(inline_fn(c) for c in chunks)


def render_deck(text, escape_only=True):
    """课件：按 Slide 分节，保留原始排版"""
    text = text.replace('\r\n', '\n')
    lines = text.split('\n')
    lecture = ''
    for l in lines[:6]:
        m = re.match(r'^#\s+(Lecture\S*)', l.strip())
        if m:
            lecture = m.group(1)
            break
    footer_re = re.compile(r'^\s*原著：.*?\d+\s*/\s*\d+\s*$')
    sections = re.split(r'^##\s+Slide\s+(\d+)\s*$', text, flags=re.M)
    # sections[0] 序言，之后 (num, body) 交替
    slides = []
    for k in range(1, len(sections), 2):
        num = sections[k]
        body = sections[k + 1] if k + 1 < len(sections) else ''
        kept = []
        for l in body.split('\n'):
            if footer_re.match(l):
                continue
            if re.fullmatch(r'\s*-{3,}\s*', l):
                continue
            kept.append(l.rstrip())
        content = '\n'.join(kept).strip('\n')
        content = re.sub(r'\n{3,}', '\n\n', content)
        if not content.strip():
            continue
        slides.append((num, content))
    html_parts = []
    headings = {}
    for num, content in slides:
        heading = content.splitlines()[0].strip()
        if re.fullmatch(r'[\w\s、，：（）()·−%+.-]{2,44}', heading) and re.search(r'[\u4e00-\u9fff]', heading):
            if heading not in ('本章目录', '本节目录'):
                headings.setdefault(heading, num)
        html_parts.append(
            '<div class="slide-sep" id="slide-%s"><span class="no">SLIDE %s</span><span class="line"></span></div>'
            '<pre class="slide-pre">%s</pre>' % (num, num.zfill(3), html.escape(content)))
    meta = {'lecture': lecture, 'count': len(slides), 'headings': list(headings.items())}
    return '\n'.join(html_parts), meta


def render_paged_text(text):
    """公式汇编等按页分节、保留排版的纯文本"""
    text = text.replace('\r\n', '\n')
    sections = re.split(r'^##\s+第\s+(\d+)\s+页\s*$', text, flags=re.M)
    parts = []
    intro = sections[0]
    # 去掉首行标题与分隔线
    intro_lines = [l for l in intro.split('\n') if l.strip() and not re.fullmatch(r'\s*-{3,}\s*', l)]
    if intro_lines and intro_lines[0].startswith('# '):
        intro_lines = intro_lines[1:]
    if intro_lines:
        parts.append('<pre class="slide-pre">%s</pre>' % html.escape('\n'.join(intro_lines)))
    for k in range(1, len(sections), 2):
        num = sections[k]
        body = sections[k + 1] if k + 1 < len(sections) else ''
        kept = [l.rstrip() for l in body.split('\n') if not re.fullmatch(r'\s*-{3,}\s*', l)]
        content = '\n'.join(kept).strip('\n')
        content = re.sub(r'\n{3,}', '\n\n', content)
        if not content.strip():
            continue
        parts.append('<div class="slide-sep" id="page-%s"><span class="no">第 %s 页</span><span class="line"></span></div>'
                     '<pre class="slide-pre">%s</pre>' % (num, num, html.escape(content)))
    return '\n'.join(parts)


def split_question(body, title=''):
    """例题 / 练习：题目与解析分段"""
    text = body.replace('\r\n', '\n').strip()
    lines = text.split('\n')
    if lines and lines[0].strip() and lines[0].strip() in title:
        lines = lines[1:]
    text = '\n'.join(lines).strip()
    # 去掉开头标题行（与内容同名）
    m = re.search(r'解析[。：:]', text)
    q, sol = text, ''
    if m:
        q = text[:m.start()].strip()
        sol = text[m.start():].strip()
    q = re.sub(r'^题目[。：:]\s*', '', q)
    sol = re.sub(r'^解析[。：:]\s*', '', sol)
    return q, sol


def parse_lecture_meta(first_heading):
    return first_heading
