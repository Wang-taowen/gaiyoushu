/* 用 KaTeX 将抽取出的公式渲染为静态 HTML */
const fs = require('fs');
const path = require('path');
let katex;
try {
  katex = require('katex');
} catch (e) {
  katex = require(path.join(__dirname, '..', '..', '工作', 'node_modules', 'katex'));
}

const [input, output] = process.argv.slice(2);
const items = JSON.parse(fs.readFileSync(input, 'utf8'));
const result = {};
let errors = [];
for (const it of items) {
  try {
    result[it.id] = katex.renderToString(it.tex, {
      displayMode: !!it.display,
      throwOnError: false,
      errorColor: '#b3261e',
      strict: false,
      trust: false,
      output: 'html',
      macros: { '\\R': '\\mathbb{R}' }
    });
  } catch (e) {
    errors.push({ id: it.id, error: String(e.message).slice(0, 120), tex: it.tex.slice(0, 80) });
    result[it.id] = '<span class="math-error">' + it.tex.replace(/[<>&]/g, '') + '</span>';
  }
}
fs.writeFileSync(output, JSON.stringify(result));
if (errors.length) {
  console.log('KaTeX errors:', errors.length);
  console.log(JSON.stringify(errors.slice(0, 12), null, 1));
} else {
  console.log('KaTeX ok:', items.length);
}
