# -*- coding: utf-8 -*-
"""概有数 · 静态站点构建器
读取 build/data 下的数据模型与正文，生成 119 个页面、data.js，并预渲染 KaTeX。
"""
import os, sys, io, re, json, html, math
from urllib.parse import quote

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import lib_md

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'data')
PAGES_OUT = os.path.join(ROOT, 'pages')

with open(os.path.join(DATA, 'data.json'), encoding='utf-8') as f:
    _data = json.load(f)
C = _data['contents']
P = _data['pages']
VOCAB = _data['vocab']
page_by_id = {p['id']: p for p in P}
LIST_IDS = [p['id'] for p in P if p['template'] == 'W10']
LIST_SET = set(LIST_IDS)

TPL_NAMES = {
    'W0': '首页', 'W1': '登录页', 'W2': '检索结果页', 'W3': '文本内容页',
    'W4': '图像内容页', 'W5': '视频内容页', 'W6': '音频内容页',
    'W7': '例题 / 练习页', 'W8': '试题页', 'W9': '个人记录页', 'W10': '内容列表页',
}
MOD_CLS = {'课程定位': 'm-locate', '资源学习': 'm-resource', '练习核对': 'm-practice',
           '个人记录': 'm-record', '拓展资源': 'm-extra', '全局': 'm-global'}
MOD_TARGET = {'课程定位': '1.0.0', '资源学习': '2.1.0', '练习核对': '3.1.0',
              '个人记录': '4.0.0', '拓展资源': '5.0.0'}
RESOURCE_LISTS = [('课前', '2.00.0'), ('第零章', '2.0.0'), ('第一章', '2.1.0'), ('第二章', '2.2.0'),
                  ('第三章', '2.3.0'), ('第四章', '2.4.0'), ('期中', '2.4b.0'), ('第五章', '2.5.0'),
                  ('第六章', '2.6.0'), ('第七章', '2.7.0'), ('期末', '2.7b.0')]
PRACTICE_LISTS = [('第一章', '3.1.0'), ('第二章', '3.2.0'), ('第三章', '3.3.0'), ('第四章', '3.4.0'),
                  ('期中', '3.4b.0'), ('第五章', '3.5.0'), ('第六章', '3.6.0'), ('第七章', '3.7.0'),
                  ('期末', '3.7b.0')]
RES_MAP = dict(RESOURCE_LISTS)
PRAC_MAP = dict(PRACTICE_LISTS)
CHAPTER_ORDER = ['课前', '第零章', '第一章', '第二章', '第三章', '第四章', '期中',
                 '第五章', '第六章', '第七章', '期末', '拓展', '全课程']
TYPE_ORDER = ['讲解', '先修', '课件', '教材', '笔记', '数表', '图像', '视频', '音频', '链接',
              '说明', '例题', '练习', '试题', '模板']
DIFF_ORDER = ['入门', '课程同步', '拓展']
AUD_ORDER = ['全体修课学生', '基础补足型', '理解巩固型']

MEDIA = {
    'C45': ('img', 'logo.png'), 'C46': ('img', 'event-union.png'), 'C47': ('img', 'normal-curve.png'),
    'C48': ('img', 'binomial.png'), 'C49': ('img', 'poisson.png'), 'C50': ('img', 'clt.png'),
    'C51': ('img', 'scatter.png'), 'C52': ('img', 'bayes-before-after.png'),
    'C53': ('media', 'normal-sigma.mp4'), 'C54': ('media', 'standardize.mp4'),
    'C55': ('media', 'bayes-lecture.wav'), 'C56': ('media', 'how-to-navigate.wav'),
}
MEMBERS = '王韬雯 · 唐静悠 · 熊吉彬 · 翟一凡'

e = lambda s: html.escape(str(s if s is not None else ''), quote=True)


# ---------------------------------------------------------------- 数据工具
def primary(p):
    for o in p.get('objects', []):
        if o in C:
            return C[o]
    return None


def objects(p):
    return [C[o] for o in p.get('objects', []) if o in C]


def page_title(p):
    if p['id'] == '2.1.3':
        return p['name'].replace(' + ', ' · ')
    return p['name']


def content_page(cid):
    cands = [p['id'] for p in P if cid in p.get('objects', []) and not p['id'].startswith('0.')]
    if cands:
        return cands[0]
    cands = [p['id'] for p in P if cid in p.get('objects', [])]
    return cands[0] if cands else None


def membership(pid):
    if pid in LIST_SET:
        return pid
    base = pid.rsplit('.', 1)[0] + '.0'
    if base in LIST_SET:
        return base
    return None


def list_items(lid):
    prefix = lid[:-1]
    items = [p for p in P if p['id'].startswith(prefix) and p['id'] != lid
             and p['template'] not in ('W0', 'W1', 'W2')]
    items.sort(key=lambda p: int(p['seq']))
    return items


def chapter_of(p):
    c = primary(p)
    if c:
        return c['chapter']
    name = p['name'].replace('列表', '')
    if name.startswith('第零章'):
        return '第零章'
    return name or '全课程'


def page_chapter(p):
    c = primary(p)
    return c['chapter'] if c else chapter_of(p)


def page_href(pid, base):
    return ('pages/' + pid + '.html') if base == '' else (pid + '.html')


IN_PAGES = False


def cid_href(cid):
    pid = content_page(cid)
    if not pid:
        return '#'
    return (pid + '.html') if IN_PAGES else ('pages/' + pid + '.html')


def search_href(base, q=''):
    return base + 'search.html' + ('?q=' + quote(q) if q else '')


def read_body(cid):
    path = os.path.join(DATA, 'bodies', cid + '.txt')
    if not os.path.exists(path):
        return ''
    with open(path, encoding='utf-8') as f:
        text = f.read()
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', '> 原书插图（文本版未收录）', text)
    text = re.sub(r'(?m)^\\-\s+', '- ', text)
    for _ in range(4):
        text = re.sub(r'(?m)^(- .*)\n\n(?=- )', r'\1\n', text)
    return text


def read_note(cid):
    path = os.path.join(DATA, 'notes', cid + '.txt')
    if not os.path.exists(path):
        return ''
    with open(path, encoding='utf-8') as f:
        return f.read()


def strip_note_title(note, title):
    lines = note.strip().split('\n')
    if lines and lib_md.strip_md(lines[0]).strip() == lib_md.strip_md(title).strip():
        lines = lines[1:]
    while lines and not lines[0].strip():
        lines = lines[1:]
    return '\n'.join(lines).strip()


def first_para(text):
    for para in text.split('\n\n'):
        p = lib_md.strip_md(para).strip()
        if p:
            return p
    return ''


def md_paras(text, prefix):
    if not text:
        return ''
    h, _ = md_html(text, prefix)
    return '<div class="prose">%s</div>' % h


def short_source(c):
    t = c['type']
    if t == '课件':
        return '2026 秋季公开课件'
    if t == '教材':
        return '陈家鼎等《概率统计讲义》第三版'
    if t == '试题':
        return '公开回忆整理'
    if t == '链接':
        return '外部网站'
    if t in ('图像', '视频', '音频'):
        return '元组制作'
    if t in ('笔记', '数表'):
        return '课程资料整理'
    if c.get('creator') == '元组':
        return '元组编写'
    return c.get('source', '')[:24]


def type_display(c):
    return c['type']


def module_name(p):
    return p.get('module', '全局')


# ---------------------------------------------------------------- 数学公式
MATH_ITEMS = []


def pull_math(text):
    text2, items = lib_md.extract_math(text, len(MATH_ITEMS))
    MATH_ITEMS.extend(items)
    return text2


INLINE = lambda s, is_html=False: lib_md.inline(s, True, lambda cid: cid_href(cid))


def md_html(text, prefix='h', skip_h1=True):
    return lib_md.md_to_html(text, INLINE, prefix, skip_h1)


# ---------------------------------------------------------------- 页面骨架
def header(base, active='home'):
    nav = [('index.html', '首页', '00', 'home', ''),
           ('pages/1.0.0.html', '课程定位', '01', 'locate', 'm-locate'),
           ('pages/2.1.0.html', '资源学习', '02', 'resource', 'm-resource'),
           ('pages/3.1.0.html', '练习核对', '03', 'practice', 'm-practice'),
           ('pages/4.0.0.html', '个人记录', '04', 'record', 'm-record'),
           ('pages/5.0.0.html', '拓展资源', '05', 'extra', 'm-extra'),
           ('search.html', '检索', '⌕', 'search', '')]
    links = []
    for href, label, no, key, cls in nav:
        cur = ' aria-current="page"' if key == active else ''
        links.append('<a href="%s%s" class="%s"%s>%s <span class="no">%s</span></a>'
                     % (base, href, cls, cur, label, no))
    return '''<header class="site-header">
  <div class="container">
    <div class="header-top">
      <a class="brand" href="%(base)sindex.html" aria-label="概有数 首页">
        <img src="%(base)sassets/img/logo.png" alt="概有数标志">
        <span class="brand-name">概有数</span>
        <span class="brand-slogan">看见世界的不确定性</span>
      </a>
      <div class="header-tools">
        <div class="search-mini">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
          <form action="%(base)ssearch.html" role="search">
            <input type="search" name="q" placeholder="检索术语、章节或编号" aria-label="站内检索">
            <kbd>/</kbd>
          </form>
        </div>
        <div id="user-slot"></div>
      </div>
    </div>
    <nav class="header-nav" aria-label="主导航">
      %(links)s
    </nav>
  </div>
</header>''' % {'base': base, 'links': ''.join(links)}


def mini_header(base):
    return '''<header class="mini-header">
  <div class="container inner">
    <a class="brand" href="%(base)sindex.html">
      <img src="%(base)sassets/img/logo.png" alt="概有数标志"><span class="brand-name">概有数</span>
    </a>
    <a class="back-home" href="%(base)sindex.html">← 返回首页</a>
  </div>
</header>''' % {'base': base}


def footer(base):
    return '''<footer class="site-footer">
  <div class="container">
    <div class="footer-main">
      <div class="footer-brand">
        <img src="%(base)sassets/img/logo.png" alt="">
        <div>
          <div class="name">概有数</div>
          <p>北京大学《概率统计（B）》学习网站。把教材、公开课件、公式附表与往年题，按课程本身的章节收在一起。</p>
        </div>
      </div>
      <div class="footer-col">
        <h4>五个模块</h4>
        <ul>
          <li><a href="%(base)spages/1.0.0.html">课程定位</a></li>
          <li><a href="%(base)spages/2.1.0.html">资源学习</a></li>
          <li><a href="%(base)spages/3.1.0.html">练习核对</a></li>
          <li><a href="%(base)spages/4.0.0.html">个人记录</a></li>
          <li><a href="%(base)spages/5.0.0.html">拓展资源</a></li>
        </ul>
      </div>
      <div class="footer-col">
        <h4>课程资料</h4>
        <ul>
          <li><a href="%(base)spages/2.0.3.html">教材解析文本</a></li>
          <li><a href="%(base)spages/2.0.4.html">公式汇编</a></li>
          <li><a href="%(base)spages/2.0.5.html">教材附表</a></li>
          <li><a href="%(base)spages/1.0.7.html">页面用词对照</a></li>
        </ul>
      </div>
      <div class="footer-col">
        <h4>课程信息</h4>
        <p>教材：《概率统计讲义》第三版<br>学期：2026 至 2027 学年第一学期<br>课件：2026 年秋季公开课<br>制作：第 1 小组「元组」</p>
      </div>
    </div>
    <div class="footer-bottom">
      <span class="members">作者：%(members)s</span>
      <span>元组 · 看见世界的不确定性</span>
      <span class="ver">v1.0 · <span data-year>2026</span></span>
    </div>
  </div>
</footer>''' % {'base': base, 'members': MEMBERS}


def shell(title, desc, base, active, body, body_class='', main_class='page-wrap', extra_head='', mini=False):
    t = title if '概有数' in title else title + ' · 概有数'
    return '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<meta name="theme-color" content="#04306b">
<link rel="icon" href="%(base)sassets/img/logo.png">
<link rel="stylesheet" href="%(base)sassets/vendor/katex/katex.min.css">
<link rel="stylesheet" href="%(base)sassets/css/site.css">
%(extra)s
</head>
<body class="%(body_class)s">
<a class="skip-link" href="#main">跳到主要内容</a>
%(header)s
<main id="main" class="%(main_class)s">
%(body)s
</main>
%(footer)s
<button class="back-top" id="back-top" type="button" aria-label="回到顶部">↑</button>
<script>window.GYS_BASE='%(base)s';</script>
<script src="%(base)sassets/js/data.js"></script>
<script src="%(base)sassets/js/site.js"></script>
</body>
</html>''' % {'title': e(t), 'desc': e(desc), 'base': base, 'extra': extra_head,
                'body_class': body_class, 'header': mini_header(base) if mini else header(base, active),
                'footer': footer(base), 'main_class': main_class, 'body': body}


# ---------------------------------------------------------------- 组件
def breadcrumbs(base, module, list_page_id, title):
    parts = ['<a href="%sindex.html">首页</a>' % base]
    if module != '全局':
        parts.append('<span class="sep">/</span><a href="%s">%s</a>'
                     % (page_href(MOD_TARGET[module], base), module))
    if list_page_id and list_page_id != '0.0.0':
        lp = page_by_id[list_page_id]
        parts.append('<span class="sep">/</span><a href="%s">%s</a>'
                     % (page_href(list_page_id, base), e(lp['name'])))
    parts.append('<span class="sep">/</span><span class="here">%s</span>' % e(title))
    return '<nav class="breadcrumb" aria-label="面包屑">' + ''.join(parts) + '</nav>'


def meta_label(p):
    objs = [o for o in p.get('objects', []) if o != '—']
    return '页面编号 %s<br>模板 %s · %s<br>内容 %s' % (
        p['id'], p['template'], TPL_NAMES.get(p['template'], '内容页'),
        ' / '.join(objs) if objs else '—')


def page_head(p, title, desc, base, list_page_id=None, actions='', extra=''):
    return '''<div class="container">
  <section class="page-head %(mc)s">
    %(crumbs)s
    <div class="page-head-top">
      <h1 class="page-title">%(title)s</h1>
      <div class="page-actions">
        %(actions)s
      </div>
    </div>
    %(desc)s
    %(extra)s
  </section>
</div>''' % {
        'mc': MOD_CLS[module_name(p)], 'crumbs': breadcrumbs(base, module_name(p), list_page_id, title),
        'title': e(title), 'actions': actions, 'meta': meta_label(p),
        'desc': ('<p class="page-lede">%s</p>' % e(desc)) if desc else '',
        'extra': extra,
    }


def summary_panel(c, base):
    terms = ''.join('<a class="term-chip" href="%s">%s</a>' % (search_href(base, k), e(k))
                    for k in (c.get('keywords') or [])[:6])
    rows = [('知识点', c.get('knowledge')), ('适用对象', c.get('audience')), ('难度', c.get('difficulty')),
            ('责任者', c.get('creator')), ('更新', c.get('updated'))]
    side = ''.join('<div class="meta-row"><span class="k">%s</span><span class="v">%s</span></div>'
                   % (e(k), e(v)) for k, v in rows if v)
    return '''<div class="summary-panel">
  <div>
    <div class="sp-label">摘要 · SUMMARY</div>
    <p class="sp-text">%(summary)s</p>
    <div class="sp-terms">%(terms)s</div>
  </div>
  <aside class="summary-side">%(side)s</aside>
</div>''' % {'summary': e(c.get('summary', '')), 'terms': terms, 'side': side}


def action_buttons(c, base, mistake=False):
    m = ''
    if mistake:
        default = (c.get('related') or [''])[0]
        m = '<button class="action-btn" type="button" data-mistake-open="%s">✎ 记录错因</button>' % e(default)
    return ('<div class="content-actions">'
            '<button class="action-btn" type="button" data-fav="%s"><span>☆</span><span class="fav-label">收藏</span></button>'
            '%s<span class="action-hint">收藏与错因保存在服务器，仅本人可见</span></div>' % (c['id'], m))


def meta_bar(c):
    items = [('来源', c.get('source')), ('适用学期', c.get('term')), ('审核状态', c.get('status')),
             ('更新频率', c.get('frequency')), ('责任者', '%s · %s' % (c.get('creator'), c.get('module'))),
             ('版本', 'v%s · %s' % (c.get('version'), c.get('updated')))]
    return '<div class="meta-bar">' + ''.join(
        '<div class="mb-item"><span class="mb-k">%s</span><span class="mb-v">%s</span></div>'
        % (e(k), e(v)) for k, v in items) + '</div>'


def related_card(p, base):
    objs = objects(p)
    own = {o['id'] for o in objs}
    rels = []
    for o in objs:
        for rid in o.get('related', []):
            if rid in C and rid not in own and rid not in [r[0] for r in rels]:
                rels.append((rid, C[rid]))
    chips = ''.join('<a class="related-chip" href="%s"><span class="id">%s</span><span>%s</span><span class="id">%s</span></a>'
                    % (cid_href(rid), e(rid), e(c['title']), e(c['type'])) for rid, c in rels)
    lid = membership(p['id'])
    link = ''
    if lid and lid not in ('4.0.0',):
        link = '<a class="btn btn-ghost btn-sm" href="%s">本章列表 →</a>' % page_href(lid, base)
    if not chips:
        chips = '<p class="related-empty">本页暂无关联条目。可返回本章列表或使用检索继续查找。</p>'
    return '''<section class="related-card">
  <div class="related-head"><h3>相关条目</h3>%s</div>
  <div class="related-list">%s</div>
</section>''' % (link, chips)


def pager(p, base):
    lid = membership(p['id'])
    if not lid:
        return ''
    items = list_items(lid)
    ids = [x['id'] for x in items]
    if p['id'] not in ids:
        return ''
    i = ids.index(p['id'])
    prev_p = items[i - 1] if i > 0 else None
    next_p = items[i + 1] if i < len(items) - 1 else None
    def block(x, cls, label, arrow):
        if not x:
            return ''
        return ('<a class="%s" href="%s"><span class="pg-label">%s</span>'
                '<span class="pg-title">%s %s</span></a>'
                % (cls, page_href(x['id'], base), label, arrow, e(page_title(x))))
    return '<nav class="pager" aria-label="翻页">%s%s</nav>' % (
        block(prev_p, 'prev', '上一个 · PREV', '← '),
        block(next_p, 'next', '下一个 · NEXT', ' →'))


def chapter_banner(chapter, kind, base):
    if kind == 'resource' and chapter in PRAC_MAP:
        target = PRAC_MAP[chapter]
        return ('<a class="chapter-banner" href="%s"><span class="bn-label">本章练习</span>'
                '<span class="bn-text">读完%s的材料，到练习核对里先做后对，解析末尾回链讲解编号。</span>'
                '<span class="bn-arrow">%s →</span></a>' % (page_href(target, base), e(chapter), target))
    if kind == 'practice' and chapter in RES_MAP:
        target = RES_MAP[chapter]
        return ('<a class="chapter-banner green" href="%s"><span class="bn-label">配套讲解</span>'
                '<span class="bn-text">做错时回到%s的导读与课件，把适用条件重新读一遍。</span>'
                '<span class="bn-arrow">%s →</span></a>' % (page_href(target, base), e(chapter), target))
    return ''


def mistake_dialog(candidates):
    groups = {}
    for c in candidates:
        groups.setdefault(c['chapter'], []).append(c)
    opts = []
    for ch in CHAPTER_ORDER:
        if ch not in groups:
            continue
        opts.append('<optgroup label="%s">' % e(ch))
        for c in groups[ch]:
            opts.append('<option value="%s">%s %s</option>' % (c['id'], c['id'], e(c['title'])))
        opts.append('</optgroup>')
    return '''<dialog class="modal" id="mistake-dialog" aria-labelledby="mistake-title">
  <form id="mistake-form">
    <div class="modal-head">
      <div><h3 id="mistake-title">记录一条错因</h3><p>只写下错的步骤与对应讲解，不用抄整段解析。</p></div>
      <button class="modal-close" type="button" id="mistake-close" aria-label="关闭">×</button>
    </div>
    <div class="modal-body">
      <div class="field"><label for="mf-chapter">章节 / 教材小节</label>
        <input id="mf-chapter" name="chapter" placeholder="例如：第一章 · 1.6 逆概公式"></div>
      <div class="field"><label for="mf-step">错的步骤</label>
        <textarea id="mf-step" name="step" placeholder="哪一步写错？是条件用错，还是计算或审题出错？"></textarea></div>
      <div class="field"><label for="mf-cid">对应讲解</label>
        <select id="mf-cid" name="cid">%(opts)s</select></div>
      <div class="field"><span class="sp-label">错误类型</span>
        <div class="radio-row">
          <label><input type="radio" name="mf-kind" value="先修计算" checked>先修计算</label>
          <label><input type="radio" name="mf-kind" value="适用条件">适用条件</label>
          <label><input type="radio" name="mf-kind" value="审题与计算">审题与计算</label>
        </div>
      </div>
    </div>
    <div class="modal-foot">
      <button class="btn btn-primary" type="submit">保存错因</button>
    </div>
  </form>
</dialog>''' % {'opts': ''.join(opts)}


def lightbox():
    return '''<dialog class="lightbox" id="lightbox">
  <div><img alt=""><div class="lb-cap"></div></div>
</dialog>'''


def personal_gate(base, page_id):
    return '''<div class="gate-panel" id="personal-gate">
  <div class="gp-icon">◉</div>
  <h3>个人记录仅本人可见</h3>
  <p>登录后即可保存收藏、错因、回访清单与学习位置。记录保存在服务器数据库，仅本人可见。</p>
  <a class="btn btn-primary" href="/login?next=/pages/%(pid)s.html">用学号登录 →</a>
</div>''' % {'pid': page_id}


def mistake_candidates_for(c):
    ch = c['chapter']
    if ch == '期中':
        scope = ['第一章', '第二章', '第三章', '第四章', '期中']
    elif ch == '期末':
        scope = ['第五章', '第六章', '第七章', '期末']
    else:
        scope = [ch]
    cands = [x for x in C.values() if x['type'] in ('讲解', '先修') and x['chapter'] in scope]
    for rid in c.get('related', []):
        if rid in C and C[rid]['type'] in ('讲解', '先修') and C[rid] not in cands:
            cands.append(C[rid])
    return cands


# ---------------------------------------------------------------- 内容页
def content_page_html(p):
    global IN_PAGES
    IN_PAGES = True
    base = '../'
    c = primary(p)
    title = page_title(p)
    module = module_name(p)
    lid = membership(p['id'])
    mistake = p['template'] in ('W7', 'W8')
    actions = ('<a class="btn btn-outline btn-sm back-btn" href="%s">← 返回%s</a>'
               % (page_href(lid, base), e(page_by_id[lid]['name']))) if lid else ''
    head = page_head(p, title, '', base, lid, actions,
                     summary_panel(c, base) if c else '')
    if not c:
        body = '<div class="container"><p class="page-lede">本页暂未绑定内容。</p></div>'
        return shell(title, '', base, {'课程定位': 'locate', '资源学习': 'resource', '练习核对': 'practice',
                                        '个人记录': 'record', '拓展资源': 'extra', '全局': 'home'}[module], body)

    t = p['template']
    article = ''
    aside = ''
    extra_after = ''
    notice = ''

    if t == 'W3':
        article, aside, notice = w3_article(p, c, base)
    elif t == 'W4':
        article = w4_article(p, base)
    elif t == 'W5':
        article = media_article(p, base, 'video')
    elif t == 'W6':
        article = media_article(p, base, 'audio')
    elif t == 'W7':
        article = w7_article(p, c, base)
    elif t == 'W8':
        article = w8_article(p, c, base)
    elif t == 'W9':
        article = w9_article(p, c, base)
    else:
        article = '<p>未实现模板</p>'

    after = ''
    after += chapter_banner(c['chapter'], 'resource' if module == '资源学习' else ('practice' if module == '练习核对' else ''), base)
    after += related_card(p, base)
    after += pager(p, base)
    after += meta_bar(c)

    content = '''<div class="container">
  %(head)s
  <div class="content-layout%(notoc)s">
    <div>
      %(article)s
      %(after)s
    </div>
    %(aside)s
  </div>
</div>%(dialog)s%(lightbox)s''' % {
        'head': head, 'article': article, 'after': after, 'aside': aside,
        'notoc': '' if aside else ' no-toc',
        'dialog': mistake_dialog(mistake_candidates_for(c)) if (mistake or p['id'] == '4.0.1') else '',
        'lightbox': lightbox() if t == 'W4' else '',
    }
    active = {'课程定位': 'locate', '资源学习': 'resource', '练习核对': 'practice',
              '个人记录': 'record', '拓展资源': 'extra', '全局': 'home'}[module]
    body = ('<div id="page-data" hidden data-page="%s" data-title="%s" data-module="%s" data-chapter="%s"></div>'
            % (p['id'], e(title), e(module), e(c['chapter']))) + content
    return shell(title, c.get('summary', ''), base, active, body)


def article_label(cn, kind, cid):
    return '<p class="article-sec-label"><span class="cn">%s</span> %s · %s</p>' % (e(cn), e(kind), e(cid))


def file_note(c, extra=''):
    return '''<div class="file-note">
  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/></svg>
  内容文件 %(file)s%(extra)s · 元数据 v%(ver)s · 更新 %(upd)s
</div>''' % {'file': e(c.get('file_display', '')), 'extra': (' · ' + e(extra)) if extra else '',
             'ver': e(c.get('version')), 'upd': e(c.get('updated'))}


def w3_article(p, c, base):
    cid = c['id']
    text = strip_note_title(read_body(cid), c['title'])
    aside = ''
    notice = ''
    cn = {'说明': '导读', '讲解': '导读', '教材': '教材', '笔记': '公式', '数表': '数表',
          '链接': '拓展', '课件': '课件', '先修': '先修', '模板': '模板'}.get(c['type'], '内容')
    en = {'说明': 'NOTE', '讲解': 'ARTICLE', '教材': 'TEXTBOOK', '笔记': 'FORMULA',
          '数表': 'TABLE', '链接': 'LINK', '课件': 'DECK', '先修': 'PRIMER', '模板': 'TEMPLATE'}
    body_html = ''
    toc_html = ''

    if c['type'] == '课件':
        text = pull_math(text)
        deck, meta = lib_md.render_deck(text)
        notice = ('<div class="exam-notice"><span class="en-item"><b>讲次</b> %s</span>'
                  '<span class="sep">·</span><span class="en-item"><b>幻灯片</b> %d 页</span>'
                  '<span class="sep">·</span><span class="en-item"><b>来源</b> 2026 年秋季公开课件（李东风、邓明华）</span>'
                  '<span class="en-tip">按 Slide 编号排列</span></div>'
                  % (e(meta['lecture'] or '—'), meta['count']))
        body_html = '<div class="prose">%s</div>' % deck
    elif cid == 'C81':
        text = pull_math(text)
        html_ = lib_md.render_paged_text(text)
        pages = len(re.findall(r'^##\s+第\s+\d+\s+页\s*$', text, flags=re.M))
        notice = ('<div class="exam-notice"><span class="en-item"><b>排版</b> 按原 PDF 页码保留</span>'
                  '<span class="sep">·</span><span class="en-item"><b>页数</b> %d 页</span>'
                  '<span class="sep">·</span><span class="en-item"><b>内容</b> 分布、期望、方差与主要公式</span>'
                  '<span class="en-tip">点页码上方的分隔线即可定位</span></div>' % pages)
        body_html = '<div class="prose">%s</div>' % html_
    elif cid == 'C82':
        text = pull_math(text)
        html_, _ = md_html(text, 'c82')
        notice = ('<div class="exam-notice"><span class="en-item"><b>数值表</b> 6 张</span>'
                  '<span class="sep">·</span><span class="en-item"><b>用法</b> 区间估计与检验查表</span>'
                  '<span class="sep">·</span><span class="en-item"><b>提示</b> 表格可横向滚动</span>'
                  '<span class="en-tip">原表转录，保留三位近似</span></div>')
        body_html = '<div class="prose">%s</div>' % html_
    elif cid == 'C80':
        # 原书每页页首重复章节名（running head），转录时保留成了标题；去重以免正文被反复打断
        seen = set()
        kept = []
        for l in text.splitlines():
            if re.match(r'^#{2,3} ', l) and not l.startswith('## 目录'):
                if l in seen:
                    continue
                seen.add(l)
            kept.append(l)
        text = '\n'.join(kept)
        text = pull_math(text)
        html_, toc = md_html(text, 'c80')
        chapters = []
        seen = set()
        for lvl, hid, txt in toc:
            if re.match(r'^第[一二三四五六七八九十]+章', txt) and txt not in seen:
                seen.add(txt)
                chapters.append((hid, txt))
        if chapters:
            aside = ('<aside class="toc-aside" aria-label="章节目录"><h4>章节目录</h4><ol>%s</ol></aside>'
                     % ''.join('<li><a href="#%s">%s</a></li>' % (hid, e(txt)) for hid, txt in chapters))
        notice = ('<div class="exam-notice"><span class="en-item"><b>来源</b> 陈家鼎、刘婉如、汪仁官《概率统计讲义》第三版</span>'
                  '<span class="sep">·</span><span class="en-item"><b>排版</b> 数学公式已在构建时静态渲染</span>'
                  '<span class="en-tip">可按章节目录跳转</span></div>')
        extra = ('<div class="quick-links" style="margin-bottom:22px">'
                 '<a href="2.0.4.html"><span class="id">C81</span> 公式汇编</a>'
                 '<a href="2.0.5.html"><span class="id">C82</span> 教材附表</a></div>')
        body_html = '<div class="prose">%s</div>' % html_
    else:
        text = pull_math(text)
        html_, _ = md_html(text, 'c' + cid.lower())
        body_html = '<div class="prose">%s</div>' % html_

    extra = ''
    if cid == 'C01':
        extra = ('<div class="quick-links" style="margin-bottom:22px">'
                 '<a href="1.0.0.html"><span class="id">01</span> 课程定位</a>'
                 '<a href="2.1.0.html"><span class="id">02</span> 资源学习</a>'
                 '<a href="3.1.0.html"><span class="id">03</span> 练习核对</a>'
                 '<a href="4.0.0.html"><span class="id">04</span> 个人记录</a>'
                 '<a href="5.0.0.html"><span class="id">05</span> 拓展资源</a></div>')
    elif cid == 'C02':
        extra = chapter_table() + '<div style="height:20px"></div>'
    elif cid == 'C03':
        extra = ('<div class="quick-links" style="margin-bottom:22px">'
                 '<a href="2.00.1.html"><span class="id">①</span> 先修回顾</a>'
                 '<a href="2.1.1.html"><span class="id">②</span> 本章导读</a>'
                 '<a href="2.1.6.html"><span class="id">③</span> 公开课件</a>'
                 '<a href="3.1.0.html"><span class="id">④</span> 同类题</a></div>')
    elif cid == 'C04':
        extra = ('<div class="quick-links" style="margin-bottom:22px">'
                 '<a href="3.4b.0.html"><span class="id">①</span> 往年题</a>'
                 '<a href="2.0.4.html"><span class="id">②</span> 公式汇编</a>'
                 '<a href="4.0.1.html"><span class="id">③</span> 错因模板</a>'
                 '<a href="2.4b.1.html"><span class="id">④</span> 期中范围</a></div>')
    elif cid == 'C44':
        extra = '<div style="height:24px"></div>' + vocab_table(base)

    if c['type'] == '链接':
        m = re.search(r'https?://[^\s，。；]+', text)
        if m:
            if c.get('module') == '拓展资源':
                notice = ('<div class="exam-notice"><span class="en-item"><b>外部资源</b> 开源 · 非本站内容</span>'
                          '<span class="sep">·</span><span class="en-item"><b>提示</b> 在新窗口打开</span>'
                          '<span class="en-tip">难度与效果为元组小组评估，仅供参考</span></div>'
                          '<div style="margin-bottom:22px"><a class="btn btn-primary" href="%s" target="_blank" rel="noopener">访问资源 ↗</a></div>'
                          % e(m.group(0)))
            else:
                notice = ('<div class="exam-notice"><span class="en-item"><b>外部资源</b> 非本站内容</span>'
                          '<span class="sep">·</span><span class="en-item"><b>提示</b> 在新窗口打开，默认列表不展示</span>'
                          '<span class="en-tip">拓展 · 不计入当周任务</span></div>'
                          '<div style="margin-bottom:22px"><a class="btn btn-primary" href="%s" target="_blank" rel="noopener">访问外部资源 ↗</a></div>'
                          % e(m.group(0)))

    article = '''<article class="article-card">
  %s
  %s
  %s
  %s
  %s
  %s
</article>''' % (article_label(cn, en.get(c['type'], 'CONTENT') + ' / ' + cid, 'CONTENT'), notice, extra,
                  body_html, file_note(c), action_buttons(c, base))
    return article, aside, notice


def chapter_table():
    rows = [('第零章', '序言与课程安排', 'Lecture0', 'C61'),
            ('第一章', '随机事件与概率', 'Lecture1', 'C62'),
            ('第二章', '随机变量', 'Lecture2', 'C63'),
            ('第三章', '随机变量的数字特征', 'Lecture3', 'C64'),
            ('第四章', '随机向量', 'Lecture4', 'C65'),
            ('期中复习', '第一章至第四章', 'Lecture4Plus', 'C66'),
            ('第五章', '统计估值', 'Lecture5', 'C67'),
            ('第六章', '假设检验', 'Lecture6', 'C68'),
            ('第七章', '回归分析', 'Lecture7', 'C69'),
            ('期末复习', '第五章至第七章', 'Lecture7Plus', 'C70'),
            ('拓展资源', '站外课程与开源教材', '—', 'C57–C60')]
    body = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
                   % (e(a), e(b), e(c), ('<a class="cid-link" href="%s">%s</a>' % (('5.0.0.html' if x == 'C57–C60' else cid_href(x)), e(x))) if x.startswith('C') else e(x))
                   for a, b, c, x in rows)
    return '''<div class="table-scroll" style="max-height:none">
<table class="md-table">
<thead><tr><th>教材章节</th><th>主要内容</th><th>课件讲次</th><th>课件编号</th></tr></thead>
<tbody>%s</tbody></table></div>''' % body


def vocab_table(base):
    rows = []
    for v in VOCAB:
        variants = '、'.join(v.get('variants') or []) or '—'
        term = '<a class="cid-link" href="%s">%s</a>' % (search_href(base, v['term']), e(v['term']))
        rows.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
                    % (e(v['id']), term, e(variants), e(v.get('use', '')), e(v.get('scope', ''))))
    return '''<div class="table-scroll vocab-table" style="max-height:620px">
<table class="md-table">
<thead><tr><th>编号</th><th>优选术语</th><th>常见变体</th><th>使用位置</th><th>范围说明</th></tr></thead>
<tbody>%s</tbody></table></div>''' % ''.join(rows)


def w4_article(p, base):
    objs = objects(p)
    img = next((o for o in objs if o['type'] == '图像'), objs[0])
    text_c = next((o for o in objs if o['type'] != '图像'), None)
    kind, fname = MEDIA.get(img['id'], ('img', 'logo.png'))
    src = '../assets/%s/%s' % (kind, fname)
    note_text = strip_note_title(read_note(img['id']), img['title'])
    note_html = md_paras(pull_math(note_text), 'note' + img['id'].lower()) if note_text else ''
    prose = ''
    if text_c:
        raw = pull_math(strip_note_title(read_body(text_c['id']), text_c['title']))
        h, _ = md_html(raw, 't' + text_c['id'].lower())
        prose = '<div class="prose">%s</div>' % h
    if text_c:
        side = '''<div class="media-side">
  <h3>%s</h3>
  %s
  <div class="personal-note" style="margin-top:16px">图像说明：%s</div>
  <div class="side-note">讲解 C%s 与图像 C%s 同页呈现 · 来源：元组</div>
</div>''' % (e(text_c['title']), prose, e(first_para(note_text)),
             e(text_c['id'][1:]), e(img['id'][1:]))
    else:
        side = '''<div class="media-side">
  <h3>读图要点</h3>
  %s
  <div class="side-note">图像 C%s · 元组制作 · 用于%s</div>
</div>''' % (note_html, e(img['id'][1:]), e(img.get('chapter', '本课程')))
    body = '''<article class="article-card">
  %s
  <div class="media-layout">
    <figure class="figure">
      <div class="figure-frame"><img class="zoomable" src="%s" alt="%s"></div>
      <figcaption><span>图 %s · %s</span><span class="cap-id">点击图像放大</span></figcaption>
    </figure>
    %s
  </div>
  %s
  %s
</article>''' % (article_label('图像', 'FIGURE / ' + img['id'], 'CONTENT'), src, e(img['title']),
                 e(img['id']), e(img['title']), side, file_note(text_c or img, '资产 ' + fname),
                 action_buttons(text_c or img, base))
    return body


def media_article(p, base, kind):
    c = primary(p)
    cid = c['id']
    k, fname = MEDIA[cid]
    note_text = strip_note_title(read_note(cid), c['title'])
    note_html = md_paras(pull_math(note_text), 'note' + cid.lower()) if note_text else ''
    if kind == 'video':
        player = '''<div class="video-frame"><video controls preload="metadata" src="../assets/media/%s"></video></div>
<div class="figure" style="margin-top:10px"><figcaption><span>视频 %s · %s</span><span class="cap-id">MP4 · 短演示</span></figcaption></div>''' % (fname, e(cid), e(c['title']))
        sec = '视频'
        klabel = 'VIDEO'
    else:
        dur = '0:43' if 'bayes' in fname else '0:39'
        player = '''<div class="audio-player" data-src="../assets/media/%s">
  <div class="ap-top">
    <button class="ap-play" type="button" aria-label="播放或暂停"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5z"/></svg></button>
    <div><div class="ap-title">%s</div><div class="ap-sub">AUDIO · %s · WAV</div></div>
    <span class="ap-time">0:00 / %s</span>
  </div>
  <div class="waveform" aria-hidden="true"></div>
</div>''' % (fname, e(c['title']), e(cid), dur)
        sec = '音频'
        klabel = 'AUDIO'
    side_h = '观看提示' if kind == 'video' else '收听提示'
    body = '''<article class="article-card">
  %s
  <div class="media-layout">
    <div>%s</div>
    <div class="media-side">
      <h3>%s</h3>
      %s
      <div class="side-note">媒体 %s · 元组制作 · 字幕为页面文字说明</div>
    </div>
  </div>
  %s
  %s
</article>''' % (article_label(sec, klabel + ' / ' + cid, 'MEDIA'), player, side_h, note_html,
                 e(fname), file_note(c, '资产 ' + fname), action_buttons(c, base))
    return body


def w7_article(p, c, base):
    raw = pull_math(read_body(c['id']))
    q, sol = lib_md.split_question(raw, c['title'])
    q_html, _ = md_html(q, 'q' + c['id'].lower(), skip_h1=False)
    sol_html, _ = md_html(sol, 's' + c['id'].lower(), skip_h1=False)
    rel = c.get('related') or []
    sol_link = ''
    if rel and rel[0] in C:
        rc = C[rel[0]]
        sol_link = ('<a class="solution-link" href="%s">对应讲解 %s %s →</a>'
                    % (cid_href(rel[0]), e(rel[0]), e(rc['title'])))
    cn = '例题' if c['type'] == '例题' else '练习'
    body = '''<article class="article-card">
  %s
  <div class="question-panel">
    <p class="qp-label">题目 · QUESTION</p>
    <div class="prose">%s</div>
  </div>
  <div class="solution-block">
    <div class="solution-head">
      <h3>解析</h3><span class="solution-hint">建议先独立完成，再展开对照</span>
      <button class="btn btn-outline btn-sm js-toggle-solution" type="button" aria-expanded="false" aria-controls="sol-%s" style="margin-left:auto">
        <span class="chev">›</span><span class="btn-label">展开解析</span>
      </button>
    </div>
    <div class="solution-panel" id="sol-%s" hidden>
      <div class="prose">%s</div>
      %s
    </div>
  </div>
  %s
  %s
</article>''' % (article_label(cn, 'PRACTICE / ' + c['id'], 'QUESTION'), q_html,
                 c['id'], c['id'], sol_html, sol_link, file_note(c), action_buttons(c, base, mistake=True))
    return body


def w8_article(p, c, base):
    raw = pull_math(read_body(c['id']))
    review = '2.4b.1' if c['chapter'] == '期中' else '2.7b.1'
    transcribed = '参考答案（随卷转录）' in raw
    authored = ('## 参考答案' in raw) and not transcribed
    has_sol = authored or transcribed or ('参考答案' in raw)

    def page_seps(h):
        return re.sub(r'<h2 id="[^"]*">第\s*(\d+)\s*页</h2>',
                      lambda m: '<div class="exam-page-sep"><span>PAGE %s · 第 %s 页</span></div>'
                                % (m.group(1), m.group(1)), h)

    sol_head = re.search(r'^##\s*参考答案[^\n]*\s*\n', raw, re.M)
    if sol_head:
        q_raw = raw[:sol_head.start()].rstrip()
        sol_raw = raw[sol_head.end():].strip()
    else:
        q_raw, sol_raw = raw, ''
    q_html, _ = md_html(q_raw, 'exam' + c['id'].lower())
    q_html = page_seps(q_html)
    sol_block = ''
    if sol_raw:
        sol_html, _ = md_html(sol_raw, 'solx' + c['id'].lower())
        sol_html = page_seps(sol_html)
        sol_block = '''<div class="solution-block">
    <div class="solution-head">
      <h3>参考答案</h3><span class="solution-hint">建议先独立完成，再展开对照</span>
      <button class="btn btn-outline btn-sm js-toggle-solution" type="button" aria-expanded="false" aria-controls="sol-%s" data-close-label="展开参考答案" data-open-label="收起参考答案" style="margin-left:auto">
        <span class="chev">›</span><span class="btn-label">展开参考答案</span>
      </button>
    </div>
    <div class="solution-panel" id="sol-%s" hidden>
      <div class="prose">%s</div>
    </div>
  </div>''' % (c['id'], c['id'], sol_html)
    mm = re.search(r'满分\s*(\d+)\s*分', raw)
    marks = ('<span class="en-item"><b>满分</b> %s 分</span><span class="sep">·</span>'
             % mm.group(1)) if mm else ''
    sol_item = ('<span class="en-item"><b>解答</b> 附参考答案</span>' if has_sol
                else '<span class="en-item"><b>解答</b> 暂无逐题解答</span>')
    if authored:
        tip = '参考答案为本站编写，仅供对照'
    elif transcribed:
        tip = '参考答案随卷转录，仅供对照'
    elif has_sol:
        tip = '参考答案随卷转录，仅供对照'
    else:
        tip = '整卷转录 · 保留原页码'
    body = '''<article class="article-card">
  %s
  <div class="exam-notice">
    <span class="en-item"><b>类型</b> 往年试题</span><span class="sep">·</span>
    <span class="en-item"><b>来源</b> 公开回忆整理</span><span class="sep">·</span>
    %s
    %s<span class="sep">·</span>
    <span class="en-item"><b>用途</b> %s自测</span>
    <span class="en-tip">%s</span>
  </div>
  <div class="prose">%s</div>
  %s
  <div class="exam-actions">
    <a class="btn btn-primary btn-sm" href="%s">核对%s复习范围 →</a>
    <a class="btn btn-outline btn-sm" href="2.0.4.html">对照公式汇编</a>
    %s
  </div>
  %s
  %s
</article>''' % (article_label('试题', 'EXAM / ' + c['id'], 'PAPER'), marks, sol_item,
                 e(c['chapter']), tip, q_html, sol_block,
                 page_href(review, base), e(c['chapter']), action_buttons(c, base, mistake=True),
                 file_note(c), '')
    return body


def w9_article(p, c, base):
    raw = pull_math(strip_note_title(read_body(c['id']), c['title']))
    h, _ = md_html(raw, 'p' + p['id'].replace('.', ''))
    widget = ''
    if p['id'] == '4.0.1':
        widget = '''<div class="section-label" style="margin-top:26px">我的错因记录</div>
<div id="mistake-list" class="mistake-list"></div>
<div class="content-actions">
  <button class="btn btn-accent btn-sm" type="button" data-mistake-open="">＋ 记录一条错因</button>
  <a class="btn btn-ghost btn-sm" href="4.0.2.html">去回访清单 →</a>
  <span class="action-hint">保存在服务器，仅本人可见</span>
</div>'''
    elif p['id'] == '4.0.2':
        widget = '''<div class="progress-row"><div class="progress-track"><div class="progress-fill" id="chk-fill"></div></div>
<span class="progress-text" id="chk-text">0 / 0 已订正</span></div>
<div id="review-list"></div>
<div class="checklist-tools"><a class="btn btn-ghost btn-sm" href="4.0.1.html">去记录错因 →</a></div>'''
    elif p['id'] == '4.0.3':
        widget = '''<div class="section-label">学习位置</div>
<div id="position-card"></div>
<div class="section-label" style="margin-top:28px">收藏条目</div>
<div id="fav-list"></div>
<div class="content-actions">
  <button class="btn btn-outline btn-sm" type="button" id="fav-clear">清空收藏</button>
  <a class="btn btn-ghost btn-sm" href="../search.html">去检索内容 →</a>
  <span class="action-hint">清空本人的收藏，不影响公共内容</span>
</div>'''
    gate = '''<div class="gate-panel" id="personal-gate" style="padding:28px 24px;margin-top:22px">
  <h3>登录后使用这项记录</h3>
  <p>账号由管理员审批发放，登录后记录保存在服务器，仅本人可见。</p>
  <a class="btn btn-primary btn-sm" href="/login?next=/pages/%s.html">登录 →</a>
</div>''' % (p['id'],)
    body = '''<article class="article-card">
  %s
  <div class="personal-note">个人记录保存在服务器数据库，仅本人可见，不会公开。</div>
  <div class="prose">%s</div>
  %s
  <div id="personal-body" hidden>%s</div>
  %s
</article>''' % (article_label('个人记录', 'RECORD / ' + c['id'], 'TEMPLATE'), h, gate, widget, file_note(c))
    return body


# ---------------------------------------------------------------- 列表页
def item_meta(p):
    c = primary(p)
    if not c:
        return None
    types = [x['type'] for x in objects(p)]
    types = list(dict.fromkeys(types))
    summary = c['summary']
    if p['id'] == '2.1.3':
        summary = summary + ' 同页附 C46 事件交与并示意图。'
    return {
        'pid': p['id'], 'cid': c['id'], 'title': page_title(p), 'summary': summary,
        'types': types, 'chapter': c['chapter'], 'knowledge': c['knowledge'],
        'difficulty': c['difficulty'], 'audience': c['audience'],
        'source': short_source(c), 'updated': c['updated'], 'keywords': c.get('keywords', []),
    }


def facets_html(items, mc, module=''):
    def group(key, label, order=None):
        vals = {}
        for it in items:
            raws = it[key] if isinstance(it[key], list) else [it[key]]
            for v in raws:
                if v:
                    vals[v] = vals.get(v, 0) + 1
        if len(vals) < 2:
            return ''
        keys = sorted(vals, key=lambda v: (order.index(v) if order and v in order else 99, v))
        body = ''.join('<label class="facet-item"><input type="checkbox" data-facet="%s" value="%s">'
                       '<span class="facet-box"></span><span>%s</span><span class="cnt">%s</span></label>'
                       % ('type' if key == 'types' else key, e(v), e(v), vals[v]) for v in keys)
        return ('<div class="facet-group" style="--fc:var(--%s)"><div class="facet-title">%s</div>'
                '<div class="facet-list">%s</div></div>' % (mc, e(label), body))
    out = group('chapter', '资源分类' if module == '拓展资源' else '章节', CHAPTER_ORDER)
    out += group('knowledge', '知识点')
    out += group('types', '内容类型', TYPE_ORDER)
    out += group('difficulty', '难度', DIFF_ORDER)
    out += group('audience', '适用对象', AUD_ORDER)
    return out


def list_page_html(p):
    global IN_PAGES
    IN_PAGES = False
    if p['id'] == '4.0.0':
        return hub_page_html(p)
    base = '../'
    title = page_title(p)
    lid = p['id']
    items = list_items(lid)
    metas = [m for m in (item_meta(x) for x in items) if m]
    chapter = chapter_of(p)
    mc = {'课程定位': 'locate', '资源学习': 'resource', '练习核对': 'practice',
          '个人记录': 'record', '拓展资源': 'extra', '全局': 'global'}[module_name(p)]
    actions = '<a class="btn btn-outline btn-sm" href="%s">检索全部内容</a>' % (base + 'search.html')
    head = page_head(p, title, p.get('desc', ''), base, None, actions)
    banner = ''
    if module_name(p) == '资源学习':
        banner = chapter_banner(chapter, 'resource', base)
    elif module_name(p) == '练习核对':
        banner = chapter_banner(chapter, 'practice', base)
    rail = ''
    rail_def = []
    if module_name(p) == '资源学习':
        rail_def = RESOURCE_LISTS
    elif module_name(p) == '练习核对':
        rail_def = PRACTICE_LISTS
    if rail_def:
        parts = []
        for label, rid in rail_def:
            cnt = len(list_items(rid))
            cls = ' class="on"' if rid == lid else ''
            parts.append('<a href="%s"%s><span>%s</span><span class="n">%02d</span></a>'
                         % (rid + '.html', cls, e(label), cnt))
        rail = '<nav class="chapter-rail" aria-label="章节切换">%s</nav>' % ''.join(parts)
    facets = facets_html(metas, mc, module_name(p))
    no_facets = not facets
    if no_facets:
        facets = '<div class="facet-group"><div class="facet-title">本列表</div><p class="related-empty">共 %d 条内容，无需筛选。</p></div>' % len(metas)
    cards = ''.join(content_card(it) for it in metas)
    exam_note = ''
    if lid in ('3.4b.0', '3.7b.0', '2.4b.0', '2.7b.0'):
        exams = [m for m in metas if '试题' in m['types']]
        if exams:
            with_sol = [m for m in exams if '参考答案' in read_body(m['cid'])]
            if len(with_sol) == len(exams):
                sol_span = ('<span class="en-item"><b>解答</b> 全部附参考答案</span>'
                            '<span class="en-tip">仅供对照</span>')
            else:
                sol_span = ('<span class="en-item"><b>附参考答案</b> %d 套</span><span class="sep">·</span>'
                            '<span class="en-item"><b>其余</b> 暂无逐题解答</span>'
                            '<span class="en-tip">建议对照公式汇编与对应讲解自核</span>'
                            % len(with_sol))
            exam_note = ('<div class="exam-notice" style="margin-bottom:18px">'
                         '<span class="en-item"><b>整卷</b> %d 套</span><span class="sep">·</span>'
                         '%s</div>' % (len(exams), sol_span))
    body = '''<div class="container">
  %(head)s
  %(rail)s
  <div class="list-layout">
    <aside class="sidebar" id="filter-drawer">
      <div class="sidebar-head"><h3>筛选</h3>
        <button class="clear" id="filter-clear" type="button" style="visibility:hidden">清除</button>
        <button class="filter-drawer-close" type="button" aria-label="关闭筛选">×</button>
      </div>
      %(facets)s
      <div class="checklist-tools"><button class="btn btn-primary btn-sm" id="filter-done" type="button">查看结果</button></div>
    </aside>
    <div class="list-main" id="list-root">
      %(banner)s
      %(exam_note)s
      <div class="list-toolbar">
        <div class="result-count" id="result-count">共 <b>%(n)d</b> 条内容</div>
        <div class="active-filters" id="active-filters"></div>
        <button class="btn btn-outline btn-sm filter-toggle" id="filter-toggle" type="button"%(filter_hidden)s>筛选</button>
      </div>
      <div class="card-list">%(cards)s</div>
      <div id="list-empty" class="empty-state" hidden>
        <div class="es-icon">∅</div><h3>没有符合筛选的内容</h3>
        <p>清除左侧筛选条件，或换一个知识点后重试。</p>
      </div>
    </div>
  </div>
</div>''' % {'head': head, 'rail': rail, 'facets': facets, 'banner': banner,
               'n': len(metas), 'cards': cards, 'exam_note': exam_note,
               'filter_hidden': ' style="display:none"' if no_facets else ''}
    active = {'课程定位': 'locate', '资源学习': 'resource', '练习核对': 'practice',
              '个人记录': 'record', '拓展资源': 'extra', '全局': 'home'}[module_name(p)]
    return shell(title, p.get('desc', ''), base, active, body)


def content_card(it):
    type_tag = ' · '.join(it['types'])
    return '''<a class="content-card" href="%(pid)s.html"
   data-chapter="%(chapter)s" data-knowledge="%(knowledge)s" data-type="%(types)s"
   data-difficulty="%(diff)s" data-audience="%(aud)s" data-title="%(title)s">
  <div class="cc-head">
    <span class="cc-id">%(cid)s</span>
    <h3 class="cc-title">%(title)s</h3>
    <span class="cc-type"><span class="tag">%(type_tag)s</span></span>
  </div>
  <p class="cc-abstract">%(summary)s</p>
  <div class="cc-meta"><span class="src">来源：%(source)s</span><span class="sep">·</span>
    <span>更新：%(updated)s</span><span class="sep">·</span><span>难度：%(diff)s</span></div>
  <span class="cc-view">查看 <span class="arr">→</span></span>
</a>''' % {'pid': it['pid'], 'chapter': e(it['chapter']), 'knowledge': e(it['knowledge']),
           'types': e('|'.join(it['types'])), 'diff': e(it['difficulty']), 'aud': e(it['audience']),
           'title': e(it['title']), 'cid': e(it['cid']), 'type_tag': e(type_tag), 'summary': e(it['summary']),
           'source': e(it['source']), 'updated': e(it['updated'])}


def hub_page_html(p):
    global IN_PAGES
    IN_PAGES = False
    base = '../'
    title = page_title(p)
    c41, c42, c43 = C['C41'], C['C42'], C['C43']
    head = page_head(p, title, p.get('desc', ''), base, None,
                     '<a class="btn btn-outline btn-sm" href="%ssearch.html">检索全部内容</a>' % base)
    stats = '''<div class="record-stats" id="hub-stats">
  <div class="stat-card"><div class="sc-k">收藏条目</div><div class="sc-v" id="stat-fav">0</div><div class="sc-sub">只保存内容编号</div></div>
  <div class="stat-card"><div class="sc-k">错因记录</div><div class="sc-v" id="stat-mis">0</div><div class="sc-sub">含已重做与待重做</div></div>
  <div class="stat-card"><div class="sc-k">待重做</div><div class="sc-v" id="stat-open">0</div><div class="sc-sub">考前优先处理</div></div>
  <div class="stat-card"><div class="sc-k">回访清单</div><div class="sc-v" id="stat-chk">0 / 0</div><div class="sc-sub">错因订正进度</div></div>
</div>'''
    gate = '''<div class="gate-panel" id="hub-gate">
  <div class="gp-icon">◉</div>
  <h3>个人记录仅本人可见</h3>
  <p>账号由管理员审批发放。登录后，收藏、错因、回访清单与学习位置保存在服务器数据库，仅本人可见。</p>
  <a class="btn btn-primary" href="/login?next=/pages/4.0.0.html">登录后查看 →</a>
</div>'''
    cards = ''
    for cid, pid, no in [('C41', '4.0.1', '4.0.1'), ('C42', '4.0.2', '4.0.2'), ('C43', '4.0.3', '4.0.3')]:
        c = C[cid]
        cards += '''<a class="content-card" href="%s.html">
  <div class="cc-head"><span class="cc-id">%s</span><h3 class="cc-title">%s</h3><span class="cc-type"><span class="tag tag-module-record">模板</span></span></div>
  <p class="cc-abstract">%s</p>
  <div class="cc-meta"><span class="src">来源：元组编写</span><span class="sep">·</span><span>仅本人可见</span></div>
  <span class="cc-view">打开 <span class="arr">→</span></span>
</a>''' % (pid, no, e(c['title']), e(c['summary']))
    body = '''<div class="container">
  %(head)s
  %(stats)s
  %(gate)s
  <div id="hub-body" hidden>
    <div class="section-label" style="margin-top:8px">三个记录工具</div>
    <div class="card-list">%(cards)s</div>
    <div class="section-label" style="margin-top:32px">最近错因</div>
    <div id="mistake-list" class="mistake-list"></div>
    <div class="content-actions"><button class="btn btn-accent btn-sm" type="button" data-mistake-open="">＋ 记录一条错因</button>
      <span class="action-hint">建议在例题、练习或试题页直接记录，自动带上章节</span></div>
  </div>
  <p class="page-lede" style="margin-top:24px">不使用登录时，站内所有公共内容仍可正常阅读；个人记录只在登录后启用。</p>
</div>%(dialog)s''' % {'head': head, 'stats': stats, 'gate': gate, 'cards': cards,
                       'dialog': mistake_dialog([x for x in C.values() if x['type'] in ('讲解', '先修')])}
    return shell(title, p.get('desc', ''), base, 'record', body)


# ---------------------------------------------------------------- 首页 / 登录 / 检索
def normal_svg():
    W, H = 460, 300
    left, right, top, base_y = 46, 430, 55, 248
    def X(x): return left + (x + 3.5) / 7.0 * (right - left)
    def Y(y): return base_y - y * (base_y - top)
    pts = []
    for i in range(81):
        x = -3.5 + 7.0 * i / 80
        y = math.exp(-x * x / 2)
        pts.append('%.1f,%.1f' % (X(x), Y(y)))
    curve = 'M ' + ' L '.join(pts)
    fill_pts = []
    for i in range(41):
        x = -1 + 2.0 * i / 40
        fill_pts.append('%.1f,%.1f' % (X(x), Y(math.exp(-x * x / 2))))
    fill = 'M %.1f %.1f L ' % (X(-1), base_y) + ' L '.join(fill_pts) + ' L %.1f %.1f Z' % (X(1), base_y)
    grid = ''
    for yv in [0.25, 0.5, 0.75, 1.0]:
        grid += '<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#e5dfd2" stroke-width="1"/>' % (left, Y(yv), right, Y(yv))
    for xv in [-3.5, -1, 0, 1, 3.5]:
        grid += '<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#efeadd" stroke-width="1"/>' % (X(xv), top, X(xv), base_y)
    vals = {
        'W': W, 'H': H, 'grid': grid, 'left': left, 'right': right, 'top': top, 'base': base_y,
        'curve': curve, 'fill': fill,
        'xm1': '%.1f' % X(-1), 'xp1': '%.1f' % X(1),
        'ym1': '%.1f' % Y(math.exp(-0.5)), 'yp1': '%.1f' % Y(math.exp(-0.5)),
        'x0': '%.1f' % X(0), 'xtext': '348.0', 'xmid': '%.1f' % X(0),
        'xc': '%.1f' % X(1.55), 'yc': '%.1f' % Y(math.exp(-1.55 * 1.55 / 2)),
        'xc2': '%.1f' % (X(1.0) + 39), 'yc2': '%.1f' % (Y(math.exp(-1.55 * 1.55 / 2)) + 16),
        'right2': '%.1f' % (right - 12),
    }
    return '''<svg viewBox="0 0 %(W)d %(H)d" role="img" aria-label="标准正态密度曲线，标注负一到一的区间约占 68.3%%">
  <defs>
    <linearGradient id="gys-fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#04306b" stop-opacity="0.30"/>
      <stop offset="1" stop-color="#04306b" stop-opacity="0.05"/>
    </linearGradient>
  </defs>
  %(grid)s
  <line x1="%(left)d" y1="%(base)d" x2="%(right)d" y2="%(base)d" stroke="#434c59" stroke-width="1.2"/>
  <line x1="%(left)d" y1="%(top)d" x2="%(left)d" y2="%(base)d" stroke="#434c59" stroke-width="1.2"/>
  <path d="%(fill)s" fill="url(#gys-fill)"/>
  <path d="%(curve)s" fill="none" stroke="#04306b" stroke-width="2.2"/>
  <line x1="%(xm1)s" y1="%(base)d" x2="%(xm1)s" y2="%(ym1)s" stroke="#d9731f" stroke-width="1" stroke-dasharray="4 4"/>
  <line x1="%(xp1)s" y1="%(base)d" x2="%(xp1)s" y2="%(yp1)s" stroke="#d9731f" stroke-width="1" stroke-dasharray="4 4"/>
  <text x="%(x0)s" y="236" text-anchor="middle" font-size="11" fill="#737c88">0</text>
  <text x="%(xm1)s" y="264" text-anchor="middle" font-size="11" fill="#a8520f">−1</text>
  <text x="%(xp1)s" y="264" text-anchor="middle" font-size="11" fill="#a8520f">1</text>
  <text x="%(xtext)s" y="88" font-size="12" fill="#04306b" font-family="Cascadia Mono, monospace">N(0, 1)</text>
  <text x="%(xmid)s" y="210" text-anchor="middle" font-size="15" font-weight="600" fill="#04306b">68.3%%</text>
  <circle cx="%(xc)s" cy="%(yc)s" r="5" fill="#d9731f"/>
  <line x1="%(xc)s" y1="%(yc)s" x2="%(xc)s" y2="%(base)d" stroke="#d9731f" stroke-width="1"/>
  <text x="%(xc2)s" y="%(yc2)s" font-size="10.5" fill="#a8520f">观测值</text>
  <text x="%(left)d" y="288" font-size="10.5" fill="#9aa1ab">−3.5</text>
  <text x="%(right2)s" y="288" font-size="10.5" fill="#9aa1ab">3.5</text>
</svg>''' % vals


def core_materials():
    def href(cid):
        return page_href(content_page(cid), '')

    def exam_chip(c):
        label = c['title'].replace('试题', '')
        tag = ''
        if '参考答案' in read_body(c['id']):
            tag = '<i class="chip-tag">附答案</i>'
        return '<a class="chip-link" href="%s">%s%s</a>' % (href(c['id']), e(label), tag)

    mid = sorted((c for c in C.values() if c['type'] == '试题' and c['chapter'] == '期中'),
                 key=lambda c: c['id'])
    fin = sorted((c for c in C.values() if c['type'] == '试题' and c['chapter'] == '期末'),
                 key=lambda c: c['id'])
    ch_no = {'第一章': '1', '第二章': '2', '第三章': '3', '第四章': '4',
             '第五章': '5', '第六章': '6', '第七章': '7'}
    prac = sorted((c for c in C.values() if c['type'] == '练习'),
                  key=lambda c: (CHAPTER_ORDER.index(c['chapter']), c['id']))
    prac_chips = ''.join(
        '<a class="chip-link" href="%s" title="%s"><span class="ch">%s</span>%s</a>'
        % (href(c['id']), e(c['chapter']), ch_no.get(c['chapter'], '·'), e(c['title'][2:]))
        for c in prac)
    n_ex = sum(1 for c in C.values() if c['type'] == '例题')
    n_sol = sum(1 for c in mid + fin if '参考答案' in read_body(c['id']))
    if n_sol == len(mid) + len(fin):
        sol_txt = '全部 %d 套均附参考答案，仅供对照。' % n_sol
    else:
        sol_txt = '%d 套附参考答案，其余暂无逐题解答，宜对照公式汇编自核。' % n_sol
    return '''<section class="home-section" id="core-materials"><div class="container">
  <div class="section-label">核心材料 · CORE MATERIALS</div>
  <div class="core-grid">
    <div class="core-card core-book">
      <div class="core-top"><span class="core-no">A / TEXTBOOK</span><span class="core-count">C80 · 七章全文</span></div>
      <h3>解析版电子教材</h3>
      <p>《概率统计讲义》第三版全文转录，数学公式已在构建时静态渲染；页侧章节目录可直接跳转到章。</p>
      <a class="btn btn-primary" href="%(book)s">打开教材全文 <span class="arr">→</span></a>
      <div class="core-sub">
        <a href="%(formula)s">公式汇编 C81</a>
        <a href="%(tables)s">教材附表 C82</a>
      </div>
    </div>
    <div class="core-card core-exam" id="core-exams">
      <div class="core-top"><span class="core-no">B / PAST PAPERS</span><span class="core-count">%(nex)d 套 · 2020–2025</span></div>
      <h3>期中 / 期末往年题</h3>
      <p>按学期整卷转录、公式重排。%(sol_txt)s</p>
      <div class="core-cols">
        <div><h4>期中 · %(nmid)d 套</h4><div class="chip-grid">%(mid)s</div></div>
        <div><h4>期末 · %(nfin)d 套</h4><div class="chip-grid">%(fin)s</div></div>
      </div>
      <div class="core-sub">
        <a href="pages/3.4b.0.html">期中列表</a>
        <a href="pages/3.7b.0.html">期末列表</a>
      </div>
    </div>
    <div class="core-card core-prac" id="core-practice">
      <div class="core-top"><span class="core-no">C / PRACTICE</span><span class="core-count">%(nprac)d 组 · 均附解析</span></div>
      <h3>带解答的章节练习</h3>
      <p>按章编排，先独立做、再展开解析对照；解析回链对应讲解编号。编号为章号。</p>
      <div class="chip-grid">%(prac)s</div>
      <div class="core-sub"><a href="pages/3.1.0.html">另有 %(nex2)d 组例题附解析，见练习核对各章列表 →</a></div>
    </div>
  </div>
</div></section>''' % {'book': href('C80'), 'formula': href('C81'), 'tables': href('C82'),
                       'nex': len(mid) + len(fin), 'nsol': n_sol, 'sol_txt': sol_txt,
                       'nmid': len(mid), 'nfin': len(fin),
                       'mid': ''.join(exam_chip(c) for c in mid),
                       'fin': ''.join(exam_chip(c) for c in fin),
                       'nprac': len(prac), 'prac': prac_chips, 'nex2': n_ex}


def home_page():
    base = ''
    pages_n = len(P)
    contents_n = len(C)
    vocab_n = len(VOCAB)
    deck_n = sum(1 for c in C.values() if c['type'] == '课件')
    mods = []
    mod_text = {
        '课程定位': ('01', 'LOCATE', '开课之前先确认范围：教材与课件对照、两类学习路径、页面用词。', '1.0.0', 'locate'),
        '资源学习': ('02', 'STUDY', '从先修回顾到七章导读，收齐公开课件、教材解析、公式汇编与附表。', '2.1.0', 'resource'),
        '练习核对': ('03', 'PRACTICE', '12 组练习与 5 组例题均附解析，14 套期中期末整卷。先做后对，解析回链讲解编号。', '3.1.0', 'practice'),
        '个人记录': ('04', 'RECORD', '收藏、错因、考前回访清单与学习位置；只保存编号，仅本人可见。', '4.0.0', 'record'),
        '拓展资源': ('05', 'EXTEND', '站外开源概率统计资源：免费教材、公开课程与互动工具，附难度与效果预估。', '5.0.0', 'extra'),
    }
    for m, (no, en, txt, target, cls) in mod_text.items():
        cnt = sum(1 for x in P if x['module'] == m)
        mods.append('''<a class="module-card m-%(cls)s" href="pages/%(target)s.html">
  <div class="mc-top"><span class="mc-no">%(no)s / %(en)s</span><span class="mc-count">%(cnt)d 个页面</span></div>
  <h3>%(m)s</h3><p>%(txt)s</p>
  <span class="mc-link">进入模块 <span class="arr">→</span></span>
</a>''' % {'cls': cls, 'target': target, 'no': no, 'en': en, 'cnt': cnt, 'm': m, 'txt': txt})
    body = '''<section class="hero">
  <div class="container hero-inner">
    <div class="hero-copy">
      <span class="eyebrow">北京大学 · 概率统计（B）· 2026 秋季</span>
      <h1>把一门课，<br><span class="thin">收进一个网站。</span></h1>
      <p class="hero-lede">概有数把《概率统计讲义》第三版的章节、2026 年秋季公开课件、公式与附表、往年试题，以及你的错因记录，按课程本身的顺序放在一起：先在课程定位确认范围，再进入资源学习，做完练习回来核对，最后把错的步骤留给自己；学有余力时，拓展资源收着站外的开源教材与公开课。</p>
      <div class="hero-cta">
        <a class="btn btn-primary btn-lg" href="pages/2.0.3.html">打开电子教材 <span class="arr">→</span></a>
        <a class="btn btn-outline btn-lg" href="#core-materials">往年题与练习</a>
      </div>
    </div>
    <div class="hero-plate">
      <span class="plate-badge">PAPER &amp; PROBABILITY</span>
      <div class="plate">
        %(svg)s
        <div class="plate-caption"><span>图 0.0.1 · 标准正态密度与 68.3%% 区间</span><span class="fig">Φ(1) − Φ(−1)</span></div>
      </div>
    </div>
  </div>
</section>
<section class="continue-wrap"><div class="container">
  <div class="continue-card">
    <div class="cc-label">继续学习<br>LEARNING POSITION</div>
    <div class="cc-body">
      <div class="cc-title" id="home-continue-title"><span class="no">2.1.1</span>从第一章开始</div>
      <div class="cc-desc" id="home-continue-desc">登录后自动记录学习位置；未登录时，从第一章第一节进入。</div>
    </div>
    <div class="cc-action"><a class="btn btn-primary btn-sm" id="home-continue-link" href="pages/2.1.1.html">进入 →</a></div>
  </div>
</div></section>
%(core)s
<section class="home-section"><div class="container">
  <div class="section-label">五个模块 · INFORMATION ARCHITECTURE</div>
  <div class="module-grid">%(mods)s</div>
</div></section>
<section class="home-section persona-section"><div class="container">
  <div class="section-label">两类画像 · PERSONAS</div>
  <div class="persona-grid">
    <a class="persona-card" href="pages/1.0.3.html">
      <span class="p-tag">PERSONA 01 · 基础补足型</span>
      <h3>先补先修，再回本章</h3>
      <p>卡在排列组合或积分时，先读先修回顾，再回到当前章节的导读与课件，最后做该节同类题。错因里把所缺先修与当前小节分开写。</p>
      <span class="p-link">查看学习路径 <span class="arr">→</span></span>
    </a>
    <a class="persona-card" href="pages/1.0.4.html">
      <span class="p-tag">PERSONA 02 · 理解巩固型</span>
      <h3>从往年题倒推条件</h3>
      <p>先独立写出步骤，再展开解析或对照公式汇编。若错在适用条件，就回到该节导读，把误判与正确条件一起写入错因。</p>
      <span class="p-link">查看学习路径 <span class="arr">→</span></span>
    </a>
  </div>
</div></section>
<section class="home-section"><div class="container">
  <div class="section-label">常用入口 · SHORTCUTS</div>
  <div class="quick-links">
    <a href="pages/2.0.3.html"><span class="id">C80</span> 教材解析文本</a>
    <a href="pages/2.0.4.html"><span class="id">C81</span> 公式汇编</a>
    <a href="pages/2.0.5.html"><span class="id">C82</span> 教材附表</a>
    <a href="pages/1.0.7.html"><span class="id">L01–L48</span> 页面用词对照</a>
    <a href="pages/1.0.9.html"><span class="id">C56</span> 进入网站怎么走（音频）</a>
    <a href="search.html"><span class="id">⌕</span> 按术语检索</a>
  </div>
  <p class="home-note">登录与个人记录保存在服务器，仅本人可见；往年题为公开回忆整理的整卷转录，除标注"附答案"者外暂无逐题解答；外部拓展链接不进入当周默认列表。</p>
</div></section>''' % {'pages': pages_n, 'contents': contents_n, 'vocab': vocab_n, 'decks': deck_n,
                        'mods': ''.join(mods), 'svg': normal_svg(), 'core': core_materials()}
    return shell('概有数 · 看见世界的不确定性',
                 '北京大学《概率统计（B）》学习网站：课程定位、资源学习、练习核对与个人记录。',
                 base, 'home', body, main_class='')


def search_page():
    global IN_PAGES
    IN_PAGES = False
    p = page_by_id['0.0.3']
    base = ''
    wanted = ['全概公式', '逆概公式', '二项分布', '正态分布', '大数定律', '区间估计']
    terms = [v['term'] for v in VOCAB]
    picks = [t for t in wanted if t in terms]
    for t in terms:
        if len(picks) >= 5:
            break
        if t not in picks:
            picks.append(t)
    picks = picks[:5]
    sug = ''.join('<a href="search.html?q=%s">%s</a>' % (quote(t), e(t)) for t in picks)
    body = '''<div class="container">
  <div class="search-hero">
    <p class="article-sec-label"><span class="cn">检索</span> SEARCH · 0.0.3</p>
    <h1 class="page-title">先找到说法，再找到内容</h1>
    <p class="page-lede">检索框按用词对照表中的优选术语匹配；输入口头说法时，会先提示对应的优选术语再检索。结果还可以按章节、知识点、内容类型、难度与适用对象继续收窄。</p>
    <div class="search-panel">
      <form class="search-form-main" id="search-form" role="search">
        <div class="search-input-wrap">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
          <input id="search-input" name="q" type="search" autocomplete="off" placeholder="输入术语、章节、知识点或内容编号，如「贝叶斯公式」「C80」" aria-label="检索内容">
        </div>
        <button class="btn btn-primary" type="submit">检索</button>
      </form>
      <div class="search-suggest"><span>试试：</span>%(sug)s</div>
      <div class="term-note" id="term-note" hidden></div>
    </div>
  </div>
  <div class="list-layout">
    <aside class="sidebar" id="filter-drawer">
      <div id="search-facets">
        <div class="sidebar-head"><h3>筛选</h3>
          <button class="clear" id="search-clear" type="button">清除</button>
          <button class="filter-drawer-close" type="button" aria-label="关闭筛选">×</button>
        </div>
        <div class="facet-group" style="--fc:var(--navy)"><div id="sf-chapter"></div></div>
        <div class="facet-group" style="--fc:var(--resource)"><div id="sf-knowledge"></div></div>
        <div class="facet-group" style="--fc:var(--practice)"><div id="sf-type"></div></div>
        <div class="facet-group" style="--fc:var(--accent)"><div id="sf-difficulty"></div></div>
        <div class="facet-group" style="--fc:var(--record)"><div id="sf-audience"></div></div>
      </div>
      <div class="checklist-tools"><button class="btn btn-primary btn-sm" id="filter-done" type="button">查看结果</button></div>
    </aside>
    <div class="list-main">
      <div class="list-toolbar">
        <div class="search-summary" id="search-summary">正在统计内容…</div>
        <button class="btn btn-outline btn-sm filter-toggle" id="filter-toggle" type="button">筛选</button>
      </div>
      <div class="card-list" id="search-results"></div>
      <noscript><div class="empty-state" style="margin-top:16px"><h3>检索需要浏览器脚本</h3>
        <p>当前浏览器未启用脚本。公共内容仍可从资源学习与练习核对的列表页进入；个人记录功能需要脚本。</p></div></noscript>
      <p class="search-rule">检索范围：94 条内容记录，标题、摘要与正文均可检索。输入内容编号可直接命中对应页面；结果按内容编号排序，术语完全匹配者优先。</p>
    </div>
  </div>
</div>''' % {'sug': sug}
    return shell(page_title(p), p.get('desc', ''), base, 'search', body,
                 extra_head='<script src="assets/js/body.js"></script>')


def body_plain_text(raw):
    """正文 → 检索用纯文本：去掉公式、链接与 Markdown 标记。"""
    t = re.sub(r'\$\$.*?\$\$', ' ', raw, flags=re.S)
    t = re.sub(r'\$[^$\n]*\$', ' ', t)
    t = re.sub(r'\\[a-zA-Z]+', ' ', t)
    t = re.sub(r'[{}]', ' ', t)
    t = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', t)
    t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', t)
    t = re.sub(r'^#{1,6}\s*', ' ', t, flags=re.M)
    t = re.sub(r'^\s*[-*+]\s+', ' ', t, flags=re.M)
    t = re.sub(r'^\s*-{3,}\s*$', ' ', t, flags=re.M)
    t = re.sub(r'>', ' ', t)
    t = re.sub(r'\|', ' ', t)
    t = re.sub(r'`+', ' ', t)
    t = re.sub(r'\*{1,2}', ' ', t)
    t = re.sub(r'\s+', ' ', t)
    return t.strip()


def build_data_js():
    contents = {}
    pageof = {}
    for cid, c in C.items():
        pid = content_page(cid)
        if pid:
            pageof[cid] = pid
        contents[cid] = {
            'title': c['title'], 'summary': c['summary'], 'type': c['type'],
            'chapter': c['chapter'], 'knowledge': c['knowledge'],
            'difficulty': c['difficulty'], 'audience': c['audience'],
            'term': c.get('term', ''), 'source': short_source(c),
            'keywords': c.get('keywords', []), 'module': c.get('module', ''),
        }
    vocab = [{'term': v['term'], 'variants': v.get('variants', [])} for v in VOCAB]
    synonyms = {}
    for v in VOCAB:
        if v.get('variants'):
            synonyms[v['term']] = v['variants']
    knowledge = []
    for c in C.values():
        k = c['knowledge']
        if k and k not in knowledge:
            knowledge.append(k)
    js = 'window.GYS=window.GYS||{};GYS.base=window.GYS_BASE||\'\';\n'
    js += 'GYS.contents=' + json.dumps(contents, ensure_ascii=False) + ';\n'
    js += 'GYS.pageOf=' + json.dumps(pageof, ensure_ascii=False) + ';\n'
    js += 'GYS.vocab=' + json.dumps(vocab, ensure_ascii=False) + ';\n'
    js += 'GYS.synonyms=' + json.dumps(synonyms, ensure_ascii=False) + ';\n'
    js += 'GYS.facetOrder=' + json.dumps(
        {'chapter': CHAPTER_ORDER, 'knowledge': knowledge, 'type': TYPE_ORDER,
         'difficulty': DIFF_ORDER, 'audience': AUD_ORDER}, ensure_ascii=False) + ';\n'
    return js.replace('</', '<\\/')


def check_links(pages):
    missing = {}
    for path, html_text in pages.items():
        for attr in re.findall(r'(?:href|src)="([^"]+)"', html_text):
            attr = attr.strip()
            if not attr or attr.startswith(('#', 'data:', 'mailto:', 'javascript:', 'http://', 'https://')):
                continue
            u = attr.split('#')[0].split('?')[0]
            if not u:
                continue
            target = os.path.normpath(os.path.join(os.path.dirname(path), u)).replace('\\', '/')
            if target in pages or os.path.exists(os.path.join(ROOT, target)):
                continue
            missing.setdefault(path, set()).add(attr)
    return missing


def write_site():
    print('building pages ...')
    pages = {}
    pages['index.html'] = home_page()
    pages['search.html'] = search_page()
    for p in P:
        tpl = p['template']
        pid = p['id']
        if tpl in ('W0', 'W1', 'W2'):
            continue
        path = 'pages/%s.html' % pid
        if tpl == 'W10':
            pages[path] = list_page_html(p)
        else:
            pages[path] = content_page_html(p)
    print('pages: %d, math: %d' % (len(pages), len(MATH_ITEMS)))

    fixed = 0
    for it in MATH_ITEMS:
        if '\\tag{\\((^{*})\\}' in it['tex']:
            it['tex'] = it['tex'].replace('\\tag{\\((^{*})\\}', '\\tag{*}')
            fixed += 1
    if fixed:
        print('fixed malformed formulas:', fixed)

    rendered = lib_md.run_katex(MATH_ITEMS, HERE)
    print('katex rendered:', len(rendered))

    for path in pages:
        pages[path] = lib_md.fill_math(pages[path], rendered)
    data_js = build_data_js()

    pages_dir = os.path.join(ROOT, 'pages')
    os.makedirs(pages_dir, exist_ok=True)
    for path, html_text in pages.items():
        full = os.path.join(ROOT, path)
        with open(full, 'w', encoding='utf-8', newline='\n') as f:
            f.write(html_text)
    with open(os.path.join(ROOT, 'assets', 'js', 'data.js'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(data_js)
    bodies = {}
    for cid, c in C.items():
        if c.get('has_body'):
            # 长文（教材解析、课件）截取前 1 万字符，足以覆盖开头章节与高频术语
            bodies[cid] = body_plain_text(read_body(cid))[:10000]
    body_js = ('window.GYS=window.GYS||{};GYS.bodies='
               + json.dumps(bodies, ensure_ascii=False).replace('</', '<\\/') + ';')
    with open(os.path.join(ROOT, 'assets', 'js', 'body.js'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(body_js)
    print('body index: %d docs, %.0f KB' % (len(bodies), len(body_js) / 1024))

    missing = check_links(pages)
    report = []
    if missing:
        for path in sorted(missing):
            report.append(path + ':')
            for a in sorted(missing[path]):
                report.append('  ' + a)
    else:
        report.append('OK: all local href/src resolve.')
    with open(os.path.join(HERE, 'link_report.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))
    print('\n'.join(report[:60]))
    total = sum(len(x) for x in pages.values())
    print('total html bytes: %.1f MB' % (total / 1024 / 1024))


if __name__ == '__main__':
    write_site()
