'use strict';
/* 概有数后端 · 邮件自动发号
   学生向指定邮箱发一封主题含「概有数」的邮件，服务器每分钟收信：
   自动建账号（用户名取邮箱前缀）并回信附上账号、初始密码与网址；
   已有账号则重置密码后回信。零第三方依赖，IMAP/SMTP 均用内置 tls 实现。
   凭据读 server/mail.config.json（不入库、不入静态托管）。 */

const tls = require('node:tls');
const fs = require('node:fs');
const path = require('node:path');
const { db, q, now } = require('./db');
const A = require('./auth');

const CFG_PATH = path.join(__dirname, 'mail.config.json');
function loadCfg() {
  let c = {};
  try { c = JSON.parse(fs.readFileSync(CFG_PATH, 'utf8')); } catch (e) { /* 无配置文件 */ }
  return {
    user: c.user || process.env.MAIL_USER || '',
    pass: c.pass || process.env.MAIL_PASS || '',
    imapHost: c.imapHost || process.env.MAIL_IMAP_HOST || 'imap.qiye.163.com',
    imapPort: Number(c.imapPort || process.env.MAIL_IMAP_PORT || 993),
    smtpHost: c.smtpHost || process.env.MAIL_SMTP_HOST || 'smtp.qiye.163.com',
    smtpPort: Number(c.smtpPort || process.env.MAIL_SMTP_PORT || 465),
    siteUrl: c.siteUrl || process.env.SITE_URL || 'http://162.105.19.127:8102/',
    keywords: c.keywords || ['概有数', '账号申请', '申请账号'],
    intervalMs: Number(c.intervalMs || 60000),
  };
}
const cfg = loadCfg();
const ENABLED = !!(cfg.user && cfg.pass);

/* ---------------- IMAP 客户端（顺序命令 + 字面量解析） ---------------- */
function imapConnect() {
  return new Promise((resolve, reject) => {
    const s = tls.connect({
      host: cfg.imapHost, port: cfg.imapPort, servername: cfg.imapHost,
      timeout: 20000, rejectUnauthorized: false,
    });
    let raw = Buffer.alloc(0);
    let literalNeed = 0, literalBuf = '';
    let greeting = false, tagN = 0, cur = null, settled = false;
    const overall = setTimeout(() => {
      settleCur(false, 'imap timeout');
      try { s.destroy(); } catch (e) {}
      if (!settled) { settled = true; reject(new Error('imap connect timeout')); }
    }, 60000);
    function settleCur(ok, tagLine) {
      if (cur) { const c = cur; cur = null; c.resolve({ ok, tagLine: tagLine || '', lines: c.lines, literals: c.literals }); }
    }
    function feed() {
      for (;;) {
        if (literalNeed > 0) {
          if (raw.length < literalNeed) return;
          literalBuf += raw.slice(0, literalNeed).toString('utf8');
          raw = raw.slice(literalNeed); literalNeed = 0;
          if (cur) cur.literals.push(literalBuf);
          literalBuf = ''; continue;
        }
        const i = raw.indexOf('\r\n');
        if (i < 0) return;
        const line = raw.slice(0, i).toString('utf8');
        raw = raw.slice(i + 2);
        const lm = line.match(/\{(\d+)\}\s*$/);
        if (lm) { literalNeed = parseInt(lm[1], 10); literalBuf = ''; if (cur) cur.lines.push(line); continue; }
        if (!greeting) { if (/^\* OK/i.test(line)) greeting = true; continue; }
        if (line.startsWith('* ')) { if (cur) cur.lines.push(line); continue; }
        const m = line.match(/^(a\d+)\s+(OK|NO|BAD)\b/i);
        if (m && cur && m[1] === cur.tag) settleCur(/^OK$/i.test(m[2]), line);
      }
    }
    s.on('data', (d) => { raw = Buffer.concat([raw, d]); feed(); });
    s.on('error', (e) => {
      settleCur(false, 'error ' + (e.code || e.message));
      clearTimeout(overall);
      if (!settled) { settled = true; reject(e); }
    });
    s.on('timeout', () => { try { s.destroy(); } catch (e) {} });
    function cmd(text) {
      return new Promise((res) => {
        const tag = 'a' + (++tagN);
        cur = { tag, resolve: res, lines: [], literals: [] };
        s.write(tag + ' ' + text + '\r\n');
      });
    }
    const waitGreet = setInterval(() => {
      if (greeting) {
        clearInterval(waitGreet);
        cmd('LOGIN "' + cfg.user + '" "' + cfg.pass + '"').then((r) => {
          clearTimeout(overall); settled = true;
          if (r.ok) {
            resolve({
              cmd,
              close: () => cmd('LOGOUT').then(() => { try { s.end(); } catch (e) {} }).catch(() => {}),
            });
          } else {
            try { s.destroy(); } catch (e) {}
            reject(new Error('IMAP LOGIN failed: ' + r.tagLine));
          }
        });
      }
    }, 15);
  });
}

function parseSearch(lines) {
  const out = [];
  for (const l of lines) {
    const m = l.match(/^\* SEARCH\s+(.*)$/i);
    if (m) m[1].trim().split(/\s+/).forEach((x) => { const n = parseInt(x, 10); if (!isNaN(n)) out.push(n); });
  }
  return out;
}

/* ---------------- 邮件头解析 ---------------- */
function decodeBytes(buf, cs) {
  try { return new TextDecoder(String(cs).toLowerCase()).decode(buf); }
  catch (e) { return buf.toString('utf8'); }
}
function decodeWords(s) {
  return String(s).replace(/=\?([^?]+)\?([BbQq])\?([^?]*)\?=/g, (m, cs, enc, data) => {
    try {
      let buf;
      if (enc.toUpperCase() === 'B') buf = Buffer.from(data, 'base64');
      else {
        const t = data.replace(/_/g, ' ').replace(/=([0-9A-Fa-f]{2})/g, (_, h) => String.fromCharCode(parseInt(h, 16)));
        buf = Buffer.from(t, 'binary');
      }
      return decodeBytes(buf, cs);
    } catch (e) { return m; }
  });
}
function parseFrom(raw) {
  const v = decodeWords(String(raw).trim());
  let email = '', name = '';
  const ang = v.match(/<([^>]+)>/);
  if (ang) { email = ang[1].trim(); name = v.slice(0, v.indexOf('<')).trim().replace(/^"|"$/g, ''); }
  else { const m = v.match(/[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}/); if (m) email = m[0]; }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return null;
  return { email: email.toLowerCase(), name: name || '' };
}
function matchKeyword(subject) {
  const s = String(subject);
  return cfg.keywords.some((k) => s.indexOf(k) >= 0);
}

/* ---------------- SMTP 发信 ---------------- */
function smtpSend(to, subject, text) {
  return new Promise((resolve, reject) => {
    const s = tls.connect({
      host: cfg.smtpHost, port: cfg.smtpPort, servername: cfg.smtpHost,
      timeout: 20000, rejectUnauthorized: false,
    });
    let buf = '', step = 0, done = false;
    const from = cfg.user;
    const enc = (x) => '=?UTF-8?B?' + Buffer.from(x, 'utf8').toString('base64') + '?=';
    const bodyB64 = Buffer.from(text, 'utf8').toString('base64').replace(/(.{76})/g, '$1\r\n');
    const data = [
      'From: ' + enc('概有数') + ' <' + from + '>',
      'To: <' + to + '>',
      'Subject: ' + enc(subject),
      'MIME-Version: 1.0',
      'Content-Type: text/plain; charset=UTF-8',
      'Content-Transfer-Encoding: base64',
      '', bodyB64, '.',
    ].join('\r\n');
    const timer = setTimeout(() => { if (!done) { done = true; try { s.destroy(); } catch (e) {} reject(new Error('smtp timeout')); } }, 30000);
    const send = (t) => s.write(t + '\r\n');
    const fail = (msg) => { if (!done) { done = true; clearTimeout(timer); try { s.end(); } catch (e) {} reject(new Error(msg)); } };
    const ok = () => { if (!done) { done = true; clearTimeout(timer); try { s.end(); } catch (e) {} resolve(true); } };
    s.on('data', (d) => {
      buf += d.toString('utf8'); let i;
      while ((i = buf.indexOf('\r\n')) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 2);
        if (step === 0 && /^220/.test(line)) { step = 1; send('EHLO gaiyoushu'); }
        else if (step === 1 && /^250 /.test(line)) { step = 2; send('AUTH LOGIN'); }
        else if (step === 2 && /^334/.test(line)) { step = 3; send(Buffer.from(from).toString('base64')); }
        else if (step === 3 && /^334/.test(line)) { step = 4; send(Buffer.from(cfg.pass).toString('base64')); }
        else if (step === 4 && /^235/.test(line)) { step = 5; send('MAIL FROM:<' + from + '>'); }
        else if (step === 5 && /^250/.test(line)) { step = 6; send('RCPT TO:<' + to + '>'); }
        else if (step === 6 && /^250/.test(line)) { step = 7; send('DATA'); }
        else if (step === 7 && /^354/.test(line)) { step = 8; send(data); }
        else if (step === 8 && /^250/.test(line)) { step = 9; send('QUIT'); }
        else if (step === 9 && /^221/.test(line)) { ok(); }
        else if (/^[45]\d\d/.test(line) && step > 0) { fail('smtp: ' + line); }
      }
    });
    s.on('error', (e) => fail('smtp error: ' + (e.code || e.message)));
    s.on('timeout', () => { try { s.destroy(); } catch (e) {} });
  });
}

/* ---------------- 建号 / 重置 ---------------- */
function buildReply(username, pw, reset, email) {
  const url = cfg.siteUrl;
  const subject = reset ? '概有数 · 你的密码已重置' : '概有数 · 你的账号已开通';
  const head = reset
    ? '你好！\n\n你的「概有数」账号已存在，应你的邮件请求，登录密码已重置为以下新密码：'
    : '你好！\n\n你的「概有数」学习网站账号已自动开通：';
  const text = head + '\n\n' +
    '  网址：' + url + '\n' +
    '  账号：' + username + '\n' +
    '  ' + (reset ? '新密码' : '初始密码') + '：' + pw + '\n\n' +
    '请用以上账号密码登录，首次登录后建议在个人设置里修改密码。\n' +
    '账号与你的邮箱 ' + email + ' 绑定，请勿转借他人。\n' +
    '若再发邮件到本邮箱（主题含「概有数」），可再次重置密码。\n\n' +
    '—— 概有数 · 北京大学《概率统计（B）》学习网站\n';
  return { subject, text };
}

function provision(senderEmail, senderName, dry) {
  const email = String(senderEmail).toLowerCase();
  if (email === cfg.user.toLowerCase()) return { skip: true, reason: 'self' };
  let user = q.userByEmail.get(email);
  let username;
  if (user) {
    username = user.username;
    if (user.role === 'admin') return { skip: true, reason: 'admin' };
    if (user.status === 'disabled') return { skip: true, reason: 'disabled', email };
    if (user.status === 'rejected') return { skip: true, reason: 'rejected', email };
  } else {
    const local = email.split('@')[0].replace(/[^a-zA-Z0-9._\-]/g, '') || 'user';
    username = local;
    if (q.userByUsername.get(username)) { let i = 2; while (q.userByUsername.get(username + i)) i++; username = username + i; }
  }
  const pw = A.randomPassword(10);
  const reset = !!user;
  if (!dry) {
    if (user) {
      q.approveUser.run({ id: user.id, hash: A.hashPassword(pw), approved_at: now() });
      db.prepare('UPDATE users SET email=?, reason=? WHERE id=?').run(email, '邮件自动发放 · 来自 ' + email, user.id);
    } else {
      q.insertUser.run({
        username, name: (senderName || username).slice(0, 50), password_hash: A.hashPassword(pw),
        role: 'student', status: 'active', reason: '邮件自动发放 · 来自 ' + email, created_at: now(),
      });
      db.prepare('UPDATE users SET email=?, approved_at=? WHERE username=?').run(email, now(), username);
    }
  }
  const reply = buildReply(username, pw, reset, email);
  return { skip: false, action: reset ? 'reset' : 'create', username, email, reset, subject: reply.subject, text: reply.text, pw: dry ? pw : undefined };
}

function logMailEvent(r) {
  try {
    q.insertEvent.run({
      user_id: null, session_id: null, type: 'mail_account', page: '/mail',
      payload: JSON.stringify({ action: r.action, username: r.username, email: r.email }).slice(0, 2000),
      ip: null, user_agent: 'mail-poller', created_at: now(),
    });
  } catch (e) { /* 忽略 */ }
}

/* ---------------- 轮询 ---------------- */
async function pollOnce(opts) {
  opts = opts || {};
  const dry = !!opts.dryRun;
  if (!ENABLED) return { skipped: 'mail not configured' };
  let session;
  try {
    session = await imapConnect();
    const sel = await session.cmd('SELECT INBOX');
    if (!sel.ok) throw new Error('SELECT failed: ' + sel.tagLine);
    const st = q.getMailState.get('last_uid');
    let last = st && st.v != null ? parseInt(st.v, 10) : null;

    if (last == null) {
      const r = await session.cmd('UID SEARCH ALL');
      const nums = parseSearch(r.lines);
      const max = nums.length ? Math.max.apply(null, nums) : 0;
      if (!dry) q.setMailState.run({ k: 'last_uid', v: String(max) });
      console.log('[mail] 基线初始化 UID=' + max + '，忽略已有 ' + nums.length + ' 封旧邮件');
      await session.close();
      return { baseline: max, processed: 0 };
    }

    const r = await session.cmd('UID SEARCH UID ' + (last + 1) + ':*');
    const uids = parseSearch(r.lines).filter((u) => u > last).sort((a, b) => a - b);
    let processed = 0, maxUid = last;
    for (const uid of uids) {
      const h = await session.cmd('UID FETCH ' + uid + ' (BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])');
      const headerText = h.literals.join('');
      const fromRaw = (headerText.match(/^From:[ \t]*(.*)$/im) || [])[1] || '';
      const subjRaw = (headerText.match(/^Subject:[ \t]*(.*)$/im) || [])[1] || '';
      const sender = parseFrom(fromRaw);
      const subject = decodeWords(subjRaw.trim());
      maxUid = Math.max(maxUid, uid);
      if (!sender) { console.log('[mail] uid ' + uid + ' 无发件人，跳过'); continue; }
      if (sender.email === cfg.user.toLowerCase()) { continue; } // 自身邮件（含系统回信），避免循环
      if (!matchKeyword(subject)) { console.log('[mail] uid ' + uid + ' 主题不含关键词，跳过：' + subject.slice(0, 40)); continue; }
      const result = provision(sender.email, sender.name, dry);
      if (result.skip) {
        console.log('[mail] uid ' + uid + ' 跳过(' + result.reason + ') ' + sender.email);
        if (!dry && (result.reason === 'disabled' || result.reason === 'rejected')) {
          const msg = result.reason === 'disabled' ? '你的账号已被停用，请联系管理员。' : '你的申请未通过审批，请联系管理员。';
          try { await smtpSend(sender.email, '概有数 · 账号状态说明', msg); } catch (e) {}
        }
        continue;
      }
      if (!dry) {
        try { await smtpSend(sender.email, result.subject, result.text); }
        catch (e) { console.log('[mail] uid ' + uid + ' 回信失败：' + e.message); }
        await session.cmd('UID STORE ' + uid + ' +FLAGS (\\Seen \\Answered)');
        logMailEvent(result);
      }
      processed++;
      console.log('[mail] uid ' + uid + (dry ? ' [dry]' : '') + ' ' + result.action + ' 账号=' + result.username + ' -> ' + sender.email);
    }
    if (!dry && maxUid > last) q.setMailState.run({ k: 'last_uid', v: String(maxUid) });
    await session.close();
    return { processed, maxUid };
  } catch (e) {
    console.log('[mail] 轮询出错：' + e.message);
    try { if (session) await session.close(); } catch (_) {}
    return { error: e.message };
  }
}

/* 调试：抓取最新若干封邮件头，验证解析（不建号、不发信） */
async function fetchSample(n) {
  const session = await imapConnect();
  await session.cmd('SELECT INBOX');
  const r = await session.cmd('UID SEARCH ALL');
  const nums = parseSearch(r.lines).sort((a, b) => a - b).slice(-(n || 3));
  const out = [];
  for (const uid of nums) {
    const h = await session.cmd('UID FETCH ' + uid + ' (BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])');
    const t = h.literals.join('');
    const fromRaw = (t.match(/^From:[ \t]*(.*)$/im) || [])[1] || '';
    const subjRaw = (t.match(/^Subject:[ \t]*(.*)$/im) || [])[1] || '';
    out.push({ uid, from: parseFrom(fromRaw), subject: decodeWords(subjRaw.trim()) });
  }
  await session.close();
  return out;
}

let timer = null;
function start() {
  if (!ENABLED) { console.log('[mail] 未配置 mail.config.json，邮件自动发号未启用'); return; }
  console.log('[mail] 邮件自动发号已启用：' + cfg.user + '（每 ' + Math.round(cfg.intervalMs / 1000) + ' 秒收信）');
  const tick = () => { pollOnce().catch((e) => console.log('[mail] tick error', e.message)); };
  setTimeout(tick, 3000);
  timer = setInterval(tick, cfg.intervalMs);
  if (timer.unref) timer.unref();
}

module.exports = { start, pollOnce, provision, smtpSend, fetchSample, ENABLED, cfg };

/* 命令行自检：node mail.js sample | dry | send <to> | provision <email> */
if (require.main === module) {
  const act = process.argv[2];
  (async () => {
    if (act === 'sample') console.log(JSON.stringify(await fetchSample(5), null, 2));
    else if (act === 'dry') console.log(JSON.stringify(await pollOnce({ dryRun: true })));
    else if (act === 'send') console.log('send result:', await smtpSend(process.argv[3], '概有数 · 发信测试', '这是一封来自概有数服务器的测试邮件，收到即说明 SMTP 发信正常。'));
    else if (act === 'provision') {
      const r = provision(process.argv[3], '', false);
      console.log('provision:', JSON.stringify({ action: r.action, username: r.username, skip: r.skip, reason: r.reason }));
      if (!r.skip) console.log('reply sent:', await smtpSend(r.email, r.subject, r.text));
    } else console.log('usage: node mail.js sample|dry|send <to>|provision <email>');
    process.exit(0);
  })().catch((e) => { console.error('ERR', e); process.exit(1); });
}