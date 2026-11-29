# -*- coding: utf-8 -*-
"""从作业2、作业3的 Excel 交付物提取全站数据模型。"""
import json, os, io, sys, re
import openpyxl

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__))
SRC2 = os.path.join(BASE, '..', '..', '_extracted', '第1小组-作业2')
SRC3 = os.path.join(BASE, '..', '..', '_extracted', '第1小组-作业3')
OUT = os.path.join(BASE, 'data', 'data.json')


def rows(path, sheet=None):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[sheet] if sheet else wb.active
    data = [list(r) for r in ws.iter_rows(values_only=True)]
    wb.close()
    return data


def clean(v):
    if v is None:
        return ''
    return str(v).strip()


# ---- 内容元数据 ----
md = rows(os.path.join(SRC2, '元数据表.xlsx'))
head = md[1]
contents = {}
for r in md[2:]:
    if not clean(r[0]):
        continue
    rec = dict(zip(head, [clean(x) for x in r]))
    cid = rec['编号']
    contents[cid] = {
        'id': cid,
        'title': rec['标题'],
        'summary': rec['摘要'],
        'keywords': [k for k in re.split(r'[、,，]', rec['主题词']) if k],
        'knowledge': rec['知识点'],
        'audience': rec['适用对象'],
        'difficulty': rec['难度'],
        'creator': rec['责任者'],
        'type': rec['内容类型'],
        'format': rec['文件格式'],
        'module': rec['所属模块'],
        'chapter': rec['所属章节'],
        'path': rec['层级路径'],
        'related': [x.strip() for x in rec['关联内容'].replace('，', ',').split(',') if x.strip()],
        'order': rec['呈现顺序'],
        'created': rec['创建日期'],
        'updated': rec['最近更新'],
        'frequency': rec['更新频率'],
        'status': rec['审核状态'],
        'source': rec['来源'],
        'term': rec['适用学期'],
        'access': rec['访问范围'],
        'version': rec['版本'],
    }

# ---- 内容清单：文件路径与格式 ----
inv = rows(os.path.join(SRC2, '内容清单.xlsx'))
inv_head = inv[0]
for r in inv[1:]:
    rec = dict(zip(inv_head, [clean(x) for x in r]))
    cid = rec['编号']
    if cid in contents:
        contents[cid]['file'] = rec['文件名'].replace('/', os.sep)
        contents[cid]['inv_type'] = rec['类型']

# ---- 标记表：优选术语与变体 ----
vocab_rows = rows(os.path.join(SRC2, '标记表.xlsx'))
vocab = []
for r in vocab_rows[1:]:
    if not clean(r[0]):
        continue
    vocab.append({
        'id': clean(r[0]), 'term': clean(r[1]),
        'variants': [v for v in re.split(r'[、,，]', clean(r[2])) if v],
        'parent': clean(r[3]), 'children': clean(r[4]),
        'scope': clean(r[5]), 'use': clean(r[6]),
    })

# ---- 页面清单（作业3） ----
pg = rows(os.path.join(SRC3, '内容映射表.xlsx'), '页面清单')
pages = []
for r in pg[1:]:
    if not clean(r[1]):
        continue
    pages.append({
        'seq': clean(r[0]), 'id': clean(r[1]), 'name': clean(r[2]),
        'module': clean(r[3]), 'type': clean(r[4]), 'template': clean(r[5]),
        'objects': [x for x in clean(r[6]).split() if x], 'desc': clean(r[7]),
    })

# ---- 内容正文 ----
RAW = os.path.join(BASE, 'data', 'raw')
bodies = {}
for cid, c in contents.items():
    f = c.get('file', '')
    p = os.path.join(RAW, f) if f else ''
    if p and os.path.exists(p) and f.lower().endswith('.txt'):
        with open(p, 'r', encoding='utf-8') as fh:
            bodies[cid] = fh.read()

# ---- 图表说明文件 ----
notes = {}
for root, _, files in os.walk(RAW):
    for fn in files:
        if fn.endswith('_说明.txt'):
            cid = fn.split('_')[0]
            with open(os.path.join(root, fn), 'r', encoding='utf-8') as fh:
                notes[cid] = fh.read().strip()

for cid, c in contents.items():
    if 'file' in c:
        c['file_display'] = c['file'].replace(os.sep, '/')
    c['has_body'] = cid in bodies

out = {
    'contents': contents,
    'vocab': vocab,
    'pages': pages,
}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

bodydir = os.path.join(BASE, 'data', 'bodies')
os.makedirs(bodydir, exist_ok=True)
for cid, txt in bodies.items():
    with open(os.path.join(bodydir, cid + '.txt'), 'w', encoding='utf-8') as f:
        f.write(txt)
notedir = os.path.join(BASE, 'data', 'notes')
os.makedirs(notedir, exist_ok=True)
for cid, txt in notes.items():
    with open(os.path.join(notedir, cid + '.txt'), 'w', encoding='utf-8') as f:
        f.write(txt)

print('contents:', len(contents), 'with body:', len(bodies), 'notes:', len(notes))
print('pages:', len(pages), 'vocab:', len(vocab))
mods = {}
for p in pages:
    mods[p['module']] = mods.get(p['module'], 0) + 1
print('pages by module:', mods)
tmpl = {}
for p in pages:
    tmpl[p['template']] = tmpl.get(p['template'], 0) + 1
print('templates:', tmpl)
missing = [c['id'] for c in contents.values() if not c['has_body']]
print('no body:', missing)
