# -*- coding: utf-8 -*-
"""概有数 · 静态站点构建器
读取 build/data 下的数据模型与正文，生成网页和 data.js，并预渲染 KaTeX。
"""
import os, sys, io, re, json, html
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
PAGE_ALIASES = _data.get('aliases', {})
page_by_id = {p['id']: p for p in P}
LIST_IDS = [p['id'] for p in P if p['template'] == 'W10']
LIST_SET = set(LIST_IDS)

MOD_CLS = {'网站使用帮助': 'm-locate', '资源学习': 'm-resource', '练习核对': 'm-practice',
           '个人记录': 'm-record', '拓展资源': 'm-extra', '全局': 'm-global'}
MOD_TARGET = {'网站使用帮助': '1.0.0', '资源学习': 'resources', '练习核对': 'practice', '个人记录': '4.0.0', '拓展资源': '5.0.0'}
RESOURCE_LISTS = [('课前', '2.00.0'), ('第零章', '2.0.0'), ('第一章', '2.1.0'), ('第二章', '2.2.0'),
                  ('第三章', '2.3.0'), ('第四章', '2.4.0'), ('期中', '2.4b.0'), ('第五章', '2.5.0'),
                  ('第六章', '2.6.0'), ('第七章', '2.7.0'), ('期末', '2.7b.0')]
PRACTICE_LISTS = [('第一章', '3.1.0'), ('第二章', '3.2.0'), ('第三章', '3.3.0'), ('第四章', '3.4.0'),
                  ('期中', '3.4b.0'), ('第五章', '3.5.0'), ('第六章', '3.6.0'), ('第七章', '3.7.0'),
                  ('期末', '3.7b.0')]
RES_MAP = dict(RESOURCE_LISTS)
PRAC_MAP = dict(PRACTICE_LISTS)
LIST_CHAPTER = {pid: chapter for chapter, pid in RESOURCE_LISTS + PRACTICE_LISTS}
CHAPTER_ORDER = ['课前', '第零章', '第一章', '第二章', '第三章', '第四章', '期中',
                 '第五章', '第六章', '第七章', '期末', '全课程', '开源教材', '公开课程', '互动工具']
TYPE_ORDER = ['讲解', '先修', '课件', '教材', '公式汇编', '数表', '图像', '视频', '音频', '链接',
              '说明', '例题', '练习', '试题', '模板']
DIFF_ORDER = ['入门', '课程同步', '拓展']
AUD_ORDER = ['全体修课学生', '基础补足型', '理解巩固型']
ANSWER_ORDER = ['附参考解答', '仅题目']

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
    if page_by_id[pid].get('list_id'):
        return page_by_id[pid]['list_id']
    base = pid.rsplit('.', 1)[0] + '.0'
    if base in LIST_SET and module_name(page_by_id[base]) == module_name(page_by_id[pid]):
        return base
    return None


def list_items(lid):
    items = [p for p in P if p['id'] != lid and membership(p['id']) == lid
             and p['template'] not in ('W0', 'W1', 'W2')]
    items.sort(key=lambda p: int(p['seq']))
    return items


def chapter_of(p):
    c = primary(p)
    if c:
        return c['chapter']
    if p['id'] in LIST_CHAPTER:
        return LIST_CHAPTER[p['id']]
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
        return c.get('exam_source', '试题整理')
    if t == '链接':
        return '外部网站'
    if t in ('图像', '视频', '音频'):
        return '元组制作'
    if t in ('公式汇编', '数表'):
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
SEARCH_SECTIONS = {}


def pull_math(text):
    text2, items = lib_md.extract_math(text, len(MATH_ITEMS))
    MATH_ITEMS.extend(items)
    return text2


def INLINE(text, is_html=False):
    return lib_md.inline(text, True, cid_href, lambda cid: C[cid]['title'])


def md_html(text, prefix='h', skip_h1=True):
    return lib_md.md_to_html(text, INLINE, prefix, skip_h1)


# ---------------------------------------------------------------- 页面骨架
NAV_ICON_SPRITE = '''<svg class="home-icon-defs" width="0" height="0" aria-hidden="true" focusable="false">
  <symbol id="home-icon-house" viewBox="0 0 24 24">
    <path d="m3 11 9-7 9 7M5.5 9.5v10h13v-10M10 19.5V14h4v5.5"/>
  </symbol>
  <symbol id="home-icon-resource" viewBox="0 0 24 24">
    <path d="M12 6.5C9.5 4.8 6.2 4.5 3 5.5v13c3.2-1 6.5-.7 9 1 2.5-1.7 5.8-2 9-1v-13c-3.2-1-6.5-.7-9 1Zm0 0v13"/>
  </symbol>
  <symbol id="home-icon-practice" viewBox="0 0 24 24">
    <path d="M9 5H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-3"/>
    <rect x="9" y="3" width="6" height="4" rx="1"/>
    <path d="m8.5 14 2.3 2.3 4.7-4.7"/>
  </symbol>
  <symbol id="home-icon-record" viewBox="0 0 24 24">
    <path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>
    <path d="M9 12h6m-6 4h6"/>
  </symbol>
  <symbol id="home-icon-extra" viewBox="0 0 24 24">
    <path d="M14 4h6v6m0-6-9 9m7 0v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h6"/>
  </symbol>
  <symbol id="home-icon-search" viewBox="0 0 24 24">
    <circle cx="11" cy="11" r="7"/>
    <path d="m20 20-3.5-3.5"/>
  </symbol>
</svg>'''


def header(base, active='home'):
    nav = [('index.html', '首页', 'house', 'home', ''),
           (page_href(MOD_TARGET['资源学习'], ''), '资源学习', 'resource', 'resource', 'm-resource'),
           (page_href(MOD_TARGET['练习核对'], ''), '练习核对', 'practice', 'practice', 'm-practice'),
           ('pages/4.0.0.html', '个人记录', 'record', 'record', 'm-record'),
           ('pages/5.0.0.html', '拓展资源', 'extra', 'extra', 'm-extra'),
           ('search.html', '检索', 'search', 'search', '')]
    links = []
    for href, label, icon, key, cls in nav:
        cur = ' aria-current="page"' if key == active else ''
        links.append(
            '<a href="%s%s" class="%s"%s>'
            '<svg class="nav-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
            '<use href="#home-icon-%s"/></svg>%s</a>'
            % (base, href, cls, cur, icon, label)
        )
    return NAV_ICON_SPRITE + '\n' + '''<header class="site-header">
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
            <input type="search" name="q" placeholder="检索知识点或章节" aria-label="站内检索">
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


def footer(base, active):
    vocab_link = '<li><a href="%spages/1.0.7.html">页面用词对照</a></li>' % base if active != 'home' else ''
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
        <h4>站内导航</h4>
        <ul>
          <li><a href="%(resource_href)s">资源学习</a></li>
          <li><a href="%(practice_href)s">练习核对</a></li>
          <li><a href="%(base)spages/4.0.0.html">个人记录</a></li>
          <li><a href="%(base)spages/5.0.0.html">拓展资源</a></li>
          <li><a href="%(base)spages/1.0.0.html">网站使用帮助</a></li>
        </ul>
      </div>
      <div class="footer-col">
        <h4>课程资料</h4>
        <ul>
          <li><a href="%(base)spages/2.0.3.html">教材解析文本</a></li>
          <li><a href="%(base)spages/2.0.4.html">公式汇编</a></li>
          <li><a href="%(base)spages/2.0.5.html">教材附表</a></li>
          %(vocab_link)s
        </ul>
      </div>
      <div class="footer-col">
        <h4>课程信息</h4>
        <p>教材：《概率统计讲义》第三版<br>学期：2026 至 2027 学年第一学期<br>课件：2026 年秋季公开课<br>制作：第 1 小组「元组」</p>
      </div>
    </div>
    <div class="footer-bottom">
      <span class="members">%(members)s</span>
      <span>元组 · 看见世界的不确定性</span>
      <span class="ver">版本 1.0 · <span data-year>2026</span></span>
    </div>
  </div>
</footer>''' % {'base': base, 'members': MEMBERS, 'vocab_link': vocab_link,
                'resource_href': base + page_href(MOD_TARGET['资源学习'], ''),
                'practice_href': base + page_href(MOD_TARGET['练习核对'], '')}


def shell(title, desc, base, active, body, body_class='', main_class='page-wrap', extra_head='', mini=False):
    return '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s · 概有数</title>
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
</html>''' % {'title': e(title), 'desc': e(desc), 'base': base, 'extra': extra_head,
                'body_class': body_class, 'header': mini_header(base) if mini else header(base, active),
                'footer': footer(base, active), 'main_class': main_class, 'body': body}


# ---------------------------------------------------------------- 组件
def breadcrumbs(base, module, list_page_id, title):
    parts = ['<a href="%sindex.html">首页</a>' % base]
    module_page = MOD_TARGET.get(module)
    if module_page and title != module:
        parts.append('<span class="sep">/</span><a href="%s">%s</a>'
                     % (page_href(module_page, base), module))
    if list_page_id and list_page_id != '0.0.0':
        lp = page_by_id[list_page_id]
        if list_page_id != module_page or lp['name'] != module:
            label = LIST_CHAPTER.get(list_page_id, lp['name'])
            parts.append('<span class="sep">/</span><a href="%s">%s</a>'
                         % (page_href(list_page_id, base), e(label)))
    parts.append('<span class="sep">/</span><span class="here" aria-current="page">%s</span>' % e(title))
    return '<nav class="breadcrumb" aria-label="面包屑">' + ''.join(parts) + '</nav>'


def page_head(p, title, desc, base, list_page_id=None, actions='', extra=''):
    return '''<div class="container">
  <section class="page-head %(mc)s">
    %(crumbs)s
    <div class="page-head-top">
      <h1 class="page-title">%(title)s</h1>
      %(actions)s
    </div>
    %(desc)s
    %(extra)s
  </section>
</div>''' % {
        'mc': MOD_CLS[module_name(p)], 'crumbs': breadcrumbs(base, module_name(p), list_page_id, title),
        'title': e(title), 'actions': ('<div class="page-actions">%s</div>' % actions) if actions else '',
        'desc': ('<p class="page-lede">%s</p>' % e(desc)) if desc else '',
        'extra': extra,
    }


def knowledge_topics(c):
    value = c.get('knowledge')
    topics = value if isinstance(value, list) else [value]
    question_topics = [topic for terms in c.get('questions', {}).values() for topic in terms]
    return list(dict.fromkeys(topic for topic in topics + question_topics if topic))


def summary_panel(c, base):
    terms = ''.join('<a class="term-chip" href="%s">%s</a>' % (search_href(base, k), e(k))
                    for k in (c.get('keywords') or [])[:6])
    rows = [('知识点', '、'.join(knowledge_topics(c))), ('解答情况', c.get('answer')),
            ('适用对象', c.get('audience')), ('难度', c.get('difficulty')),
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
            '%s<span class="action-hint">收藏后可在个人记录中找回</span></div>' % (c['id'], m))


def meta_bar(c):
    term_label = '考试时间' if c['type'] == '试题' else '适用学期'
    items = [('来源', c.get('source')), (term_label, c.get('term')), ('审核状态', c.get('status')),
             ('更新频率', c.get('frequency')), ('责任者', '%s · %s' % (c.get('creator'), c.get('module'))),
             ('版本', 'v%s · %s' % (c.get('version'), c.get('updated')))]
    return '<div class="meta-bar">' + ''.join(
        '<div class="mb-item"><span class="mb-k">%s</span><span class="mb-v">%s</span></div>'
        % (e(k), e(v)) for k, v in items) + '</div>'


def related_card(p, base):
    objs = objects(p)
    own = {o['id'] for o in objs}
    rels = dict.fromkeys(rid for o in objs for rid in o.get('related', []) if rid in C and rid not in own)
    exercises = [rid for rid in rels if module_name(p) == '资源学习' and C[rid]['type'] in ('练习', '例题')]

    def chips(ids):
        return ''.join('<a class="related-chip" href="%s"><span>%s</span><span class="id">%s</span></a>'
                       % (cid_href(rid), e(C[rid]['title']), e(C[rid]['type'])) for rid in ids)

    lid = membership(p['id'])
    link = ''
    if lid and lid not in ('4.0.0',):
        label = '本章列表'
        if primary(p)['type'] == '试题':
            label = '返回试题列表'
        elif lid == MOD_TARGET['网站使用帮助']:
            label = '网站使用帮助'
        elif lid == 'references':
            label = '全课程资料'
        link = '<a class="btn btn-ghost btn-sm" href="%s">%s →</a>' % (page_href(lid, base), label)
    related_chips = chips(rid for rid in rels if rid not in exercises)
    heading = '考点讲解' if primary(p)['type'] == '试题' else '相关条目'
    if exercises:
        practice = ('<div class="related-head"><h3>配套例题与练习</h3>%s</div>'
                    '<div class="related-list">%s</div>') % (link, chips(exercises))
        resources = ('<div class="related-head related-subhead"><h3>相关资料</h3></div>'
                     '<div class="related-list">%s</div>') % related_chips if related_chips else ''
        return '<section class="related-card">%s%s</section>' % (practice, resources)
    if not related_chips:
        related_chips = '<p class="related-empty">本页暂无关联条目。可使用检索继续查找。</p>'
    return '''<section class="related-card">
  <div class="related-head"><h3>%s</h3>%s</div>
  <div class="related-list">%s</div>
</section>''' % (heading, link, related_chips)


def exam_practice(c):
    if c['type'] != '讲解' or c['chapter'] not in PRAC_MAP or c['chapter'] in ('期中', '期末'):
        return ''
    period = '期中' if c['chapter'] in ('第一章', '第二章', '第三章', '第四章') else '期末'
    papers = sorted((paper for paper in C.values() if paper.get('questions')),
                    key=lambda paper: (paper['chapter'] != period, paper.get('answer') != '附参考解答'))
    links = []
    seen = set()
    for topic in knowledge_topics(c):
        hit = next(((paper, number) for paper in papers for number, topics in paper['questions'].items()
                    if topic in topics and (paper['id'], number) not in seen), None)
        if hit:
            paper, number = hit
            seen.add((paper['id'], number))
            links.append('<a class="related-chip exam-practice-link" href="%s#question-%s">'
                         '<span>%s</span><span class="id">%s · 第 %s 题</span></a>'
                         % (cid_href(paper['id']), e(number), e(topic), e(paper['title']), e(number)))
    if not links:
        return ''
    return ('<section class="related-card"><div class="related-head"><h3>同考点往年题</h3></div>'
            '<div class="related-list">%s</div></section>') % ''.join(links)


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
    if chapter in ('期中', '期末'):
        if kind == 'resource':
            target = PRAC_MAP[chapter]
            label, detail = chapter + '往年试题', '按考点和解答情况选卷自测。'
        elif kind == 'practice':
            target = RES_MAP[chapter]
            label, detail = chapter + '复习资料', '查看复习范围和配套课件。'
        else:
            return ''
        tone = ' green' if kind == 'practice' else ''
        return ('<a class="chapter-banner%s" href="%s"><span class="bn-label">%s</span>'
                '<span class="bn-text">%s</span><span class="bn-arrow" aria-hidden="true">→</span></a>'
                % (tone, page_href(target, base), label, detail))
    if kind == 'resource' and chapter in PRAC_MAP:
        target = PRAC_MAP[chapter]
        return ('<a class="chapter-banner" href="%s"><span class="bn-label">本章练习</span>'
                '<span class="bn-text">读完%s的材料，到练习核对里先做后对，解析末尾可返回对应讲解。</span>'
                '<span class="bn-arrow" aria-hidden="true">→</span></a>' % (page_href(target, base), e(chapter)))
    if kind == 'practice' and chapter in RES_MAP:
        target = RES_MAP[chapter]
        return ('<a class="chapter-banner green" href="%s"><span class="bn-label">配套讲解</span>'
                '<span class="bn-text">做错时回到%s的导读与课件，把适用条件重新读一遍。</span>'
                '<span class="bn-arrow" aria-hidden="true">→</span></a>' % (page_href(target, base), e(chapter)))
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
            opts.append('<option value="%s">%s</option>' % (c['id'], e(c['title'])))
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
    back_id = lid or MOD_TARGET.get(module)
    actions = ('<a class="btn btn-outline btn-sm back-btn" href="%s">← 返回%s</a>'
               % (page_href(back_id, base), e(page_by_id[back_id]['name']))) if back_id else ''
    if c and c['type'] in ('课件', '教材'):
        actions += '<a class="btn btn-ghost btn-sm" href="1.0.5.html">资料来源与适用范围</a>'
    head = page_head(p, title, '', base, lid, actions,
                     summary_panel(c, base) if c else '')
    if not c:
        body = '<div class="container"><p class="page-lede">本页暂未绑定内容。</p></div>'
        return shell(title, '', base, {'网站使用帮助': 'locate', '资源学习': 'resource', '练习核对': 'practice',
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

    after = related_card(p, base)
    after += exam_practice(c)
    after += chapter_banner(c['chapter'], 'resource' if module == '资源学习' else ('practice' if module == '练习核对' else ''), base)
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
    active = {'网站使用帮助': 'locate', '资源学习': 'resource', '练习核对': 'practice',
              '个人记录': 'record', '拓展资源': 'extra', '全局': 'home'}[module]
    body = ('<div id="page-data" hidden data-page="%s" data-title="%s" data-module="%s" data-chapter="%s"></div>'
            % (p['id'], e(title), e(module), e(c['chapter']))) + content
    return shell(title, c.get('summary', ''), base, active, body)


def article_label(label):
    return '<p class="article-sec-label"><span class="cn">%s</span></p>' % e(label)


def article_directory(title, entries):
    if not entries:
        return '', ''
    links = '<ol>%s</ol>' % ''.join('<li><a href="#%s">%s</a></li>' % (e(anchor), e(label))
                                     for label, anchor in entries)
    desktop = ('<aside class="toc-aside" aria-label="%s"><h4>%s</h4>%s</aside>'
               % (e(title), e(title), links))
    mobile = '<details class="article-index mobile-toc"><summary>%s</summary>%s</details>' % (e(title), links)
    return desktop, mobile


def w3_article(p, c, base):
    cid = c['id']
    text = strip_note_title(read_body(cid), c['title'])
    aside = ''
    mobile_toc = ''
    notice = ''
    cn = {'说明': '导读', '讲解': '导读', '教材': '教材', '公式汇编': '公式汇编', '数表': '数表',
          '链接': '拓展', '课件': '课件', '先修': '先修', '模板': '模板'}.get(c['type'], '内容')
    body_html = ''

    if c['type'] == '课件':
        text = pull_math(text)
        deck, meta = lib_md.render_deck(text)
        sections = [(title, 'slide-' + number) for title, number in meta['headings']]
        SEARCH_SECTIONS[cid] = sections
        aside, mobile_toc = article_directory('课件小节目录', sections)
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
        text = pull_math(text)
        html_, toc = md_html(text, 'c80')
        chapters = list({txt: hid for _, hid, txt in toc if re.match(r'^第[一二三四五六七八九十]+章', txt)}.items())
        sections = [(txt, hid) for _, hid, txt in toc if re.match(r'^\d+(?:\.\d+)+\s+\S', txt)]
        SEARCH_SECTIONS[cid] = chapters + sections
        aside, mobile_toc = article_directory('教材章节目录', chapters)
        notice = ('<div class="exam-notice"><span class="en-item"><b>来源</b> 陈家鼎、刘婉如、汪仁官《概率统计讲义》第三版</span>'
                  '<span class="sep">·</span><span class="en-item"><b>排版</b> 数学公式已在构建时静态渲染</span>'
                  '<span class="en-tip">收录全十章内容</span></div>')
        body_html = '<div class="prose">%s</div>' % html_
    else:
        text = pull_math(text)
        html_, _ = md_html(text, 'c' + cid.lower())
        body_html = '<div class="prose">%s</div>' % html_

    extra = ''
    if cid == 'C01':
        extra = ('<div class="quick-links" style="margin-bottom:22px">'
                 '<a href="resources.html">资源学习</a>'
                 '<a href="practice.html">练习核对</a>'
                 '<a href="4.0.0.html">个人记录</a></div>')
        body_html += '<p><a class="cid-link" href="1.0.8.html">了解网站标志</a></p>'
    elif cid == 'C02':
        extra = chapter_table() + '<div style="height:20px"></div>'
    elif cid == 'C03':
        extra = ('<div class="quick-links" style="margin-bottom:22px">'
                 '<a href="2.00.1.html">先修回顾</a>'
                 '<a href="2.1.1.html">本章导读</a>'
                 '<a href="2.1.6.html">公开课件</a>'
                 '<a href="3.1.0.html">第一章练习</a></div>')
    elif cid == 'C04':
        extra = ('<div class="quick-links" style="margin-bottom:22px">'
                 '<a href="3.4b.0.html">往年题</a>'
                 '<a href="2.0.4.html">公式汇编</a>'
                 '<a href="4.0.1.html">错因模板</a>'
                 '<a href="2.4b.1.html">期中范围</a></div>')
    elif cid == 'C44':
        extra = '<div style="height:24px"></div>' + vocab_table(base)

    if c['type'] == '链接':
        destination = re.search(r'https?://[^\s，。；]+', text)
        if destination:
            notice = ('<div class="exam-notice"><span class="en-item"><b>分类</b> %s</span>'
                      '<span class="sep">·</span><span class="en-item"><b>难度</b> %s</span></div>'
                      '<p><a class="btn btn-primary" href="%s" target="_blank" rel="noopener">打开外部资源 ↗</a></p>'
                      % (e(c['chapter']), e(c['difficulty']), e(destination.group(0))))

    article = '''<article class="article-card">
  %s
  %s
  %s
  %s
  %s
</article>''' % (article_label(cn), notice, mobile_toc + extra,
                  body_html, action_buttons(c, base))
    return article, aside, notice


COURSE_CHAPTERS = [('第零章', '序言与课程安排', 'Lecture0', 'C61'),
            ('第一章', '随机事件与概率', 'Lecture1', 'C62'),
            ('第二章', '随机变量', 'Lecture2', 'C63'),
            ('第三章', '随机变量的数字特征', 'Lecture3', 'C64'),
            ('第四章', '随机向量', 'Lecture4', 'C65'),
            ('期中复习', '第一章至第四章', 'Lecture4Plus', 'C66'),
            ('第五章', '统计估值', 'Lecture5', 'C67'),
            ('第六章', '假设检验', 'Lecture6', 'C68'),
            ('第七章', '回归分析', 'Lecture7', 'C69'),
            ('期末复习', '重点为第五至第七章，前四章知识也可能涉及', 'Lecture7Plus', 'C70'),
            ('拓展资料', '开源教材、公开课程与互动工具', '—', '')]


def chapter_table():
    body = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
                   % (e(a), e(b), e(c), ('<a class="cid-link" href="%s">查看课件</a>' % cid_href(x)) if x else '—')
                   for a, b, c, x in COURSE_CHAPTERS)
    return '''<div class="table-scroll" style="max-height:none">
<table class="md-table">
<thead><tr><th>教材章节</th><th>主要内容</th><th>课件讲次</th><th>课件</th></tr></thead>
<tbody>%s</tbody></table></div>''' % body


def vocab_table(base):
    rows = []
    for v in VOCAB:
        variants = '、'.join(v.get('variants') or []) or '—'
        term = '<a class="cid-link" href="%s">%s</a>' % (search_href(base, v['term']), e(v['term']))
        rows.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
                    % (term, e(variants), e(v.get('use', '')), e(v.get('scope', ''))))
    return '''<div class="table-scroll vocab-table" style="max-height:620px">
<table class="md-table">
<thead><tr><th>优选术语</th><th>常见变体</th><th>使用位置</th><th>范围说明</th></tr></thead>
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
  <div class="side-note">来源：元组</div>
</div>''' % (e(text_c['title']), prose, e(first_para(note_text)))
    else:
        side = '''<div class="media-side">
  <h3>读图要点</h3>
  %s
  <div class="side-note">元组制作 · 用于%s</div>
</div>''' % (note_html, e(img.get('chapter', '本课程')))
    body = '''<article class="article-card">
  %s
  <div class="media-layout">
    <figure class="figure">
      <div class="figure-frame"><img class="zoomable" src="%s" alt="%s"></div>
      <figcaption><span>%s</span><span class="cap-id">点击图像放大</span></figcaption>
    </figure>
    %s
  </div>
  %s
</article>''' % (article_label('讲解与配图' if text_c else '图像'), src, e(img['title']),
                 e(img['title']), side,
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
<div class="figure" style="margin-top:10px"><figcaption><span>%s</span><span class="cap-id">MP4 · 短演示</span></figcaption></div>''' % (fname, e(c['title']))
        sec = '视频'
    else:
        dur = '0:43' if 'bayes' in fname else '0:39'
        player = '''<div class="audio-player" data-src="../assets/media/%s">
  <div class="ap-top">
    <button class="ap-play" type="button" aria-label="播放或暂停"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5z"/></svg></button>
    <div><div class="ap-title">%s</div><div class="ap-sub">音频 · WAV</div></div>
    <span class="ap-time">0:00 / %s</span>
  </div>
  <div class="waveform" aria-hidden="true"></div>
</div>''' % (fname, e(c['title']), dur)
        sec = '音频'
    side_h = '观看提示' if kind == 'video' else '收听提示'
    body = '''<article class="article-card">
  %s
  <div class="media-layout">
    <div>%s</div>
    <div class="media-side">
      <h3>%s</h3>
      %s
      <div class="side-note">元组制作 · 字幕为页面文字说明</div>
    </div>
  </div>
  %s
</article>''' % (article_label(sec), player, side_h, note_html,
                 action_buttons(c, base))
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
        sol_link = ('<a class="solution-link" href="%s">对应讲解：%s →</a>'
                    % (cid_href(rel[0]), e(rc['title'])))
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
</article>''' % (article_label(cn), q_html,
                 c['id'], c['id'], sol_html, sol_link, action_buttons(c, base, mistake=True))
    return body


def exam_body(c, raw):
    raw = pull_math(raw)
    prefix = 'exam' + c['id'].lower()
    questions = c.get('questions', {})
    if not questions:
        return md_html(raw, prefix)[0], ''
    lines = raw.splitlines()
    starts = []
    numbers = iter(questions)
    number = next(numbers, None)
    for i, line in enumerate(lines):
        marker = re.match(r'^\s*(?:\*\*)?T?(\d+)[.．、](?=\s|\*\*|[（(])', line)
        # Some scanned questions have the number embedded in the first line.
        inline = re.search(r'(?<!\d)(\d+)[.．]\s*[（(]\s*\d+\s*分', line)
        if any(hit and hit.group(1) == number for hit in (marker, inline)):
            starts.append((number, i))
            number = next(numbers, None)
            if number is None:
                break
    if number is not None:
        raise ValueError(f'{c["id"]}: 第 {number} 题缺少可核对的正文标记')

    blocks = [md_html('\n'.join(lines[:starts[0][1]]), prefix)[0]]
    toc = []
    missing = c.get('missing_questions', {})
    for index, (number, start) in enumerate(starts):
        end = starts[index + 1][1] if index + 1 < len(starts) else len(lines)
        question = lines[start:end]
        question[0] = re.sub(r'^\s*(\d+[.．、])\s*', r'**\1** ', question[0])
        body = md_html('\n'.join(question), f'{prefix}-q{number}')[0]
        note = '<p class="exam-question-note">题干缺失：%s</p>' % e(missing[number]) if number in missing else ''
        blocks.append('<section class="exam-question" id="question-%s" aria-label="第 %s 题">%s%s</section>'
                      % (number, number, note, body))
        label = '、'.join(questions[number]) + (' · 题干缺失' if number in missing else '')
        toc.append('<li><a href="#question-%s"><strong>第 %s 题</strong><span>%s</span></a></li>'
                   % (number, number, e(label)))
    index = ('<details class="article-index exam-question-index"><summary>题目与考点</summary>'
             '<ul>%s</ul></details>') % ''.join(toc)
    return '\n'.join(blocks), index


def w8_article(p, c, base):
    raw = read_body(c['id'])
    parts = re.split(r'^##\s*参考答案[^\n]*\n', raw, maxsplit=1, flags=re.M)
    html_, question_index = exam_body(c, parts[0].rstrip())
    solution = ''
    if len(parts) == 2 and parts[1].strip():
        answer_html, _ = md_html(pull_math(parts[1]), 'exam-sol-' + c['id'].lower())
        solution = ('<div class="solution-block"><div class="solution-head">'
                    '<h3>参考解答</h3><span class="solution-hint">%s · 先独立完成，再展开对照</span>'
                    '<button class="btn btn-outline btn-sm js-toggle-solution" type="button"'
                    ' aria-expanded="false" aria-controls="sol-%s" data-close-label="展开参考解答"'
                    ' data-open-label="收起参考解答" style="margin-left:auto"><span class="chev">›</span>'
                    '<span class="btn-label">展开参考解答</span></button></div>'
                    '<div class="solution-panel" id="sol-%s" hidden><div class="prose">%s</div></div></div>'
                    % (e(c.get('answer_source', '仅供对照')), c['id'], c['id'], answer_html))
    html_ = re.sub(r'<h2 id="[^"]*">第\s*(\d+)\s*页</h2>',
                   lambda m: '<div class="exam-page-sep"><span>PAGE %s · 第 %s 页</span></div>'
                             % (m.group(1), m.group(1)), html_)
    review = '2.4b.1' if c['chapter'] == '期中' else '2.7b.1'
    completeness = c.get('completeness', '完整度待核')
    score = ('<span class="en-item"><b>满分</b> %s 分</span><span class="sep">·</span>'
             % e(c['full_score'])) if c.get('full_score') else ''
    body = '''<article class="article-card">
  %s
  <div class="exam-notice">
    <span class="en-item"><b>类型</b> 往年试题</span><span class="sep">·</span>
    <span class="en-item"><b>来源</b> %s</span><span class="sep">·</span>
    %s
    <span class="en-item"><b>完整度</b> %s</span><span class="sep">·</span>
    <span class="en-item"><b>解答</b> %s</span>
  </div>
  %s
  <div class="prose">%s</div>
  %s
  <div class="exam-actions">
    <a class="btn btn-primary btn-sm" href="%s">核对%s复习范围 →</a>
    <a class="btn btn-outline btn-sm" href="2.0.4.html">对照公式汇编</a>
    %s
  </div>
</article>''' % (article_label('试题'), e(short_source(c)), score, e(completeness), e(c['answer']), question_index, html_, solution,
                 page_href(review, base), e(c['chapter']), action_buttons(c, base, mistake=True))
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
  <span class="action-hint">仅登录账号可见</span>
</div>'''
    elif p['id'] == '4.0.2':
        widget = '''<div class="progress-row"><div class="progress-track"><div class="progress-fill" id="chk-fill"></div></div>
<span class="progress-text" id="chk-text">0 / 4 已完成</span></div>
<div class="checklist" id="checklist">
  <label class="check-item"><input type="checkbox"><span class="check-box"></span><span class="check-text">先筛选尚未重做的错因，只保留本次考试范围</span><span class="check-ch">STEP 1</span></label>
  <label class="check-item"><input type="checkbox"><span class="check-box"></span><span class="check-text">每一条先读适用条件，再合上解析重做一遍</span><span class="check-ch">STEP 2</span></label>
  <label class="check-item"><input type="checkbox"><span class="check-box"></span><span class="check-text">做对后标记「已重做」，做错则追加新的错误位置</span><span class="check-ch">STEP 3</span></label>
  <label class="check-item"><input type="checkbox"><span class="check-box"></span><span class="check-text">回看对应课件与公式汇编，确认来源与章节</span><span class="check-ch">STEP 4</span></label>
</div>
<div class="checklist-tools"><button class="btn btn-outline btn-sm" type="button" id="chk-reset">重置清单</button><a class="btn btn-ghost btn-sm" href="4.0.1.html">查看错因 →</a></div>'''
    elif p['id'] == '4.0.3':
        widget = '''<div class="section-label">学习位置</div>
<div id="position-card"></div>
<div class="section-label" style="margin-top:28px">收藏条目</div>
<div id="fav-list"></div>
<div class="content-actions">
  <button class="btn btn-outline btn-sm" type="button" id="fav-clear">清空收藏</button>
  <a class="btn btn-ghost btn-sm" href="../search.html">去检索内容 →</a>
  <span class="action-hint">清空后可重新收藏所需内容</span>
</div>'''
    gate = ''
    body = '''<article class="article-card">
  %s
  <div class="personal-note">个人记录仅保存在本机浏览器（localStorage），不上传服务器，无需登录。</div>
  <div class="prose">%s</div>
  %s
  <div id="personal-body">%s</div>
</article>''' % (article_label('个人记录'), h, gate, widget)
    return body


# ---------------------------------------------------------------- 列表页
def item_meta(p):
    c = primary(p)
    if not c:
        return None
    records = objects(p)
    types = list(dict.fromkeys(x['type'] for x in records))
    topics = list(dict.fromkeys(topic for x in records for topic in knowledge_topics(x)))
    summary = c['summary']
    return {
        'pid': p['id'], 'title': page_title(p), 'summary': summary,
        'types': types, 'chapter': c['chapter'], 'knowledge': topics, 'answer': c.get('answer', ''),
        'completeness': c.get('completeness', ''), 'answer_source': c.get('answer_source', ''),
        'difficulty': c['difficulty'], 'audience': c['audience'],
        'source': short_source(c), 'updated': c['updated'], 'term': c.get('term', ''),
        'keywords': c.get('keywords', []),
    }


def facets_html(items, mc, chapter_label='章节'):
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
    out = group('chapter', chapter_label, CHAPTER_ORDER)
    out += group('knowledge', '知识点')
    out += group('types', '内容类型', TYPE_ORDER)
    out += group('answer', '解答情况', ANSWER_ORDER)
    out += group('difficulty', '难度', DIFF_ORDER)
    out += group('audience', '适用对象', AUD_ORDER)
    return out


def module_overview_page(p):
    base = '../'
    title = page_title(p)
    description = p['desc']
    topics = {chapter: topic for chapter, topic, _, _ in COURSE_CHAPTERS}
    labels = {'期中': '期中复习', '期末': '期末复习'}
    topics['课前'] = '排列组合与积分'

    def directory(entries, heading, anchor):
        links = ''.join(
            '<a href="%s"><strong>%s</strong><span>%s</span></a>'
            % (page_href(pid, base), e(label), e(topic)) for label, topic, pid in entries
        )
        return ('<nav class="container chapter-directory" aria-labelledby="%s">'
                '<h2 id="%s">%s</h2><div>%s</div></nav>') % (anchor, anchor, heading, links)

    if p['id'] == MOD_TARGET['资源学习']:
        references = ('<nav class="quick-links resource-tools" aria-label="课程资料入口">'
                      '<a href="references.html">全课程资料</a>'
                      '<a href="1.0.2.html">教材章节与课件对照</a>'
                      '<a href="1.0.5.html">资料来源与适用范围</a></nav>')
        body = page_head(p, title, description, base, extra=references)
        entries = [(labels.get(chapter, chapter), topics[labels.get(chapter, chapter)], pid)
                   for chapter, pid in RESOURCE_LISTS]
        body += directory(entries, '章节目录', 'resource-chapters')
        return shell(title, description, base, 'resource', body)

    body = page_head(p, title, description, base)
    if p['id'] == MOD_TARGET['网站使用帮助']:
        entries = [(page_title(item), primary(item)['summary'], item['id']) for item in list_items(p['id'])]
        body += directory(entries, '帮助主题', 'help-topics')
        return shell(title, description, base, 'locate', body)

    chapters = [(chapter, topics[chapter], pid) for chapter, pid in PRACTICE_LISTS if chapter not in labels]
    exams = [(chapter + '往年试题', '共 %d 套' % len(list_items(pid)), pid)
             for chapter, pid in PRACTICE_LISTS if chapter in labels]
    body += directory(chapters, '按章练习', 'practice-chapters')
    body += directory(exams, '往年试题', 'practice-exams')
    return shell(title, description, base, 'practice', body)


def list_page_html(p):
    global IN_PAGES
    IN_PAGES = False
    if p['id'] in (MOD_TARGET['资源学习'], MOD_TARGET['练习核对'], MOD_TARGET['网站使用帮助']):
        return module_overview_page(p)
    if p['id'] == '4.0.0':
        return hub_page_html(p)
    base = '../'
    title = page_title(p)
    lid = p['id']
    items = list_items(lid)
    metas = [m for m in (item_meta(x) for x in items) if m]
    chapter = chapter_of(p)
    mc = {'网站使用帮助': 'locate', '资源学习': 'resource', '练习核对': 'practice',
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
    if lid in RES_MAP.values():
        rail_def = RESOURCE_LISTS
    elif lid in PRAC_MAP.values():
        rail_def = PRACTICE_LISTS
    if rail_def:
        parts = []
        for label, rid in rail_def:
            cls = ' class="on" aria-current="page"' if rid == lid else ''
            parts.append('<a href="%s"%s><span>%s</span></a>'
                         % (rid + '.html', cls, e(label)))
        rail = '<nav class="chapter-rail" aria-label="章节切换">%s</nav>' % ''.join(parts)
    facets = facets_html(metas, mc, '资源分类' if module_name(p) == '拓展资源' else '章节')
    if not facets:
        facets = '<div class="facet-group"><div class="facet-title">本列表</div><p class="related-empty">共 %d 条内容，无需筛选。</p></div>' % len(metas)
    cards = ''.join(content_card(it) for it in metas)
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
    <div class="list-main" id="list-root" data-list-path="pages/%(lid)s.html">
      %(banner)s
      <div class="list-toolbar">
        <div class="result-count" id="result-count">共 <b>%(n)d</b> 条内容</div>
        <div class="active-filters" id="active-filters"></div>
        <button class="btn btn-outline btn-sm filter-toggle" id="filter-toggle" type="button">筛选</button>
      </div>
      <div class="card-list">%(cards)s</div>
      <div id="list-empty" class="empty-state" hidden>
        <div class="es-icon">∅</div><h3>没有符合筛选的内容</h3>
        <p>清除左侧筛选条件，或换一个知识点后重试。</p>
      </div>
    </div>
  </div>
</div>''' % {'lid': lid, 'head': head, 'rail': rail, 'facets': facets, 'banner': banner,
               'n': len(metas), 'cards': cards}
    active = {'网站使用帮助': 'locate', '资源学习': 'resource', '练习核对': 'practice',
              '个人记录': 'record', '拓展资源': 'extra', '全局': 'home'}[module_name(p)]
    return shell(title, p.get('desc', ''), base, active, body)


def content_card(it):
    type_tag = ' · '.join(it['types'])
    summary = '主要考点：' + '、'.join(it['knowledge']) if it['answer'] else it['summary']
    meta = it['answer'] or '难度：' + it['difficulty']
    if it['answer_source']:
        meta += '（' + it['answer_source'] + '）'
    completeness = '<span class="sep">·</span><span>%s</span>' % e(it['completeness']) if it['completeness'] else ''
    date = ('考试时间：' + it['term']) if it['answer'] else ('更新：' + it['updated'])
    return '''<a class="content-card" href="%(pid)s.html"
   data-chapter="%(chapter)s" data-knowledge="%(knowledge)s" data-type="%(types)s"
   data-difficulty="%(diff)s" data-audience="%(aud)s" data-answer="%(answer)s" data-title="%(title)s">
  <div class="cc-head">
    <h3 class="cc-title">%(title)s</h3>
    <span class="cc-type"><span class="tag">%(type_tag)s</span></span>
  </div>
  <p class="cc-abstract">%(summary)s</p>
  <div class="cc-meta"><span class="src">来源：%(source)s</span><span class="sep">·</span>
    <span>%(date)s</span><span class="sep">·</span><span>%(meta)s</span>%(completeness)s</div>
  <span class="cc-view">查看 <span class="arr">→</span></span>
</a>''' % {'pid': it['pid'], 'chapter': e(it['chapter']), 'knowledge': e('|'.join(it['knowledge'])),
           'types': e('|'.join(it['types'])), 'diff': e(it['difficulty']), 'aud': e(it['audience']),
           'answer': e(it['answer']), 'title': e(it['title']), 'type_tag': e(type_tag), 'summary': e(summary),
           'source': e(it['source']), 'date': e(date), 'meta': e(meta), 'completeness': completeness}


def hub_page_html(p):
    global IN_PAGES
    IN_PAGES = False
    base = '../'
    title = page_title(p)
    c41, c42, c43 = C['C41'], C['C42'], C['C43']
    head = page_head(p, title, p.get('desc', ''), base, None,
                     '<a class="btn btn-outline btn-sm" href="%ssearch.html">检索全部内容</a>' % base)
    stats = '''<div class="record-stats" id="hub-stats">
  <div class="stat-card"><div class="sc-k">收藏条目</div><div class="sc-v" id="stat-fav">0</div><div class="sc-sub">可从收藏中回看</div></div>
  <div class="stat-card"><div class="sc-k">错因记录</div><div class="sc-v" id="stat-mis">0</div><div class="sc-sub">含已重做与待重做</div></div>
  <div class="stat-card"><div class="sc-k">待重做</div><div class="sc-v" id="stat-open">0</div><div class="sc-sub">考前优先处理</div></div>
  <div class="stat-card"><div class="sc-k">回访清单</div><div class="sc-v" id="stat-chk">0 / 4</div><div class="sc-sub">考前清单完成度</div></div>
</div>'''
    gate = ''
    cards = ''
    for cid, pid in [('C41', '4.0.1'), ('C42', '4.0.2'), ('C43', '4.0.3')]:
        c = C[cid]
        cards += '''<a class="content-card" href="%s.html">
  <div class="cc-head"><h3 class="cc-title">%s</h3><span class="cc-type"><span class="tag tag-module-record">模板</span></span></div>
  <p class="cc-abstract">%s</p>
  <div class="cc-meta"><span class="src">来源：元组编写</span><span class="sep">·</span><span>仅存本机</span></div>
  <span class="cc-view">打开 <span class="arr">→</span></span>
</a>''' % (pid, e(c['title']), e(c['summary']))
    body = '''<div class="container">
  %(head)s
  %(stats)s
  %(gate)s
  <div id="hub-body">
    <div class="section-label" style="margin-top:8px">三个记录工具</div>
    <div class="card-list">%(cards)s</div>
    <div class="section-label" style="margin-top:32px">最近错因</div>
    <div id="mistake-list" class="mistake-list"></div>
    <div class="content-actions"><button class="btn btn-accent btn-sm" type="button" data-mistake-open="">＋ 记录一条错因</button>
      <span class="action-hint">建议在例题、练习或试题页直接记录，自动带上章节</span></div>
  </div>
  <p class="page-lede" style="margin-top:24px">无需登录：公共内容可直接阅读，个人记录自动保存在本机浏览器。</p>
</div>%(dialog)s''' % {'head': head, 'stats': stats, 'gate': gate, 'cards': cards,
                       'dialog': mistake_dialog([x for x in C.values() if x['type'] in ('讲解', '先修')])}
    return shell(title, p.get('desc', ''), base, 'record', body)


# ---------------------------------------------------------------- 首页 / 登录 / 检索
def home_page():
    with open(os.path.join(HERE, 'home.html'), encoding='utf-8') as f:
        head, body = f.read().split('<!-- 首页正文 -->', 1)
    return shell('概率统计（B）', '北京大学《概率统计（B）》学习网站，按章节浏览资源与练习，并保存个人学习记录。',
                 '', 'home', body.strip(), main_class='', extra_head=head.strip())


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
    clues = [
        ('已知结果，反推它来自哪一类', '逆概公式'),
        ('独立重复试验，求恰好成功几次的概率', '二项分布'),
        ('用样本估计总体参数的范围', '区间估计'),
    ]
    clue_links = ''.join(
        '<a href="%s"><span>%s</span><strong>%s <span aria-hidden="true">→</span></strong></a>'
        % (search_href(base, term), e(clue), e(term))
        for clue, term in clues
    )
    body = '''<div class="container">
  <div class="search-hero">
    <p class="article-sec-label"><span class="cn">检索</span></p>
    <h1 class="page-title">先找到说法，再找到内容</h1>
    <p class="page-lede">输入知识点、章节或资料类型，也可以组合检索，例如「第一章 课件」。系统会识别「贝叶斯」等常见说法，你还可以用筛选缩小结果。</p>
    <div class="search-panel">
      <form class="search-form-main" id="search-form" role="search">
        <div class="search-input-wrap">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
          <input id="search-input" name="q" type="search" autocomplete="off" placeholder="例如：贝叶斯、第一章 课件" aria-label="检索内容">
        </div>
        <button class="btn btn-primary" type="submit">检索</button>
      </form>
      <div class="search-suggest"><span>试试：</span>%(sug)s</div>
      <details class="search-clues">
        <summary>不知道搜什么？按题目线索找</summary>
        <div class="search-clue-links">%(clues)s</div>
      </details>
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
        <div class="facet-group" style="--fc:var(--practice)" hidden><div id="sf-answer"></div></div>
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
      <div class="active-filters search-active-filters" id="search-active-filters" aria-label="已选筛选条件" hidden></div>
      <div class="card-list" id="search-results"></div>
      <noscript><div class="empty-state" style="margin-top:16px"><h3>检索需要浏览器脚本</h3>
        <p>当前浏览器未启用脚本。公共内容仍可从资源学习、练习核对和拓展资源进入。</p></div></noscript>
      <p class="search-rule">检索范围：%(total)d 条内容，含教材、课件、试题与拓展资源。结果优先显示标题、考点和小节的命中，其次显示正文命中。</p>
    </div>
  </div>
</div>''' % {'sug': sug, 'clues': clue_links, 'total': len(C)}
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
            'chapter': c['chapter'], 'knowledge': knowledge_topics(c),
            'difficulty': c['difficulty'], 'audience': c['audience'],
            'term': c.get('term', ''), 'source': short_source(c), 'answer': c.get('answer', ''),
            'keywords': c.get('keywords', []), 'module': c.get('module', ''),
        }
        if cid in SEARCH_SECTIONS:
            contents[cid]['sections'] = SEARCH_SECTIONS[cid]
        if c.get('questions'):
            contents[cid]['questions'] = c['questions']
            contents[cid]['completeness'] = c.get('completeness', '')
            contents[cid]['answerSource'] = c.get('answer_source', '')
            if c.get('missing_questions'):
                contents[cid]['missingQuestions'] = c['missing_questions']
    vocab = [{key: v[key] for key in ('term', 'variants', 'distinct_from') if key in v} for v in VOCAB]
    synonyms = {}
    for v in VOCAB:
        if v.get('variants'):
            synonyms[v['term']] = v['variants']
    knowledge = list(dict.fromkeys(topic for c in C.values() for topic in knowledge_topics(c)))
    js = 'window.GYS=window.GYS||{};GYS.base=window.GYS_BASE||\'\';\n'
    js += 'GYS.contents=' + json.dumps(contents, ensure_ascii=False) + ';\n'
    js += 'GYS.pageOf=' + json.dumps(pageof, ensure_ascii=False) + ';\n'
    js += 'GYS.vocab=' + json.dumps(vocab, ensure_ascii=False) + ';\n'
    js += 'GYS.synonyms=' + json.dumps(synonyms, ensure_ascii=False) + ';\n'
    js += 'GYS.facetOrder=' + json.dumps(
        {'chapter': CHAPTER_ORDER, 'knowledge': knowledge, 'type': TYPE_ORDER,
         'difficulty': DIFF_ORDER, 'audience': AUD_ORDER, 'answer': ANSWER_ORDER}, ensure_ascii=False) + ';\n'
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

    body_index = {}
    for cid in C:
        text = read_body(cid)
        if cid == 'C80':
            # The printed contents list also describes chapters missing from this transcription.
            actual_text = re.search(r'^#{1,6}\s+第一章\s+[^\n]+', text, re.M)
            if actual_text:
                text = text[actual_text.start():]
        if C[cid]['type'] == '试题':
            text = re.split(r'^##\s*参考答案[^\n]*\n', text, maxsplit=1, flags=re.M)[0]
        body_index[cid] = body_plain_text(text)
    with open(os.path.join(ROOT, 'assets', 'js', 'body.js'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(('window.GYS=window.GYS||{};GYS.bodies=' +
                 json.dumps(body_index, ensure_ascii=False) + ';\n').replace('</', '<\\/'))
    for old, new in PAGE_ALIASES.items():
        target = new + '.html'
        alias = ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>资源已迁移</title>'
                 '<a href="%s">打开拓展资源</a><script>location.replace(%s+location.search+location.hash);'
                 '</script></html>') % (target, json.dumps(target))
        path = 'pages/%s.html' % old
        pages[path] = alias
        with open(os.path.join(ROOT, path), 'w', encoding='utf-8') as f:
            f.write(alias)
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
