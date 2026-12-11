'use strict';
/* 概有数后端 · 主程序
   Express + node:sqlite。职责：
   - 账号申请 / 管理员审批发放 / 登录 / 登出 / 改密
   - 全站行为记录（页面浏览 + 客户端语义事件 + 关键操作）
   - 个人记录（收藏 / 错因 / 学习位置）走后端
   - 管理员后台 API（审批、用户管理、解绑、行为分析）
   - 内容页在鉴权后由 Express 静态托管 */

const path = require('node:path');
const express = require('express');
const { db, q, now } = require('./db');
const A = require('./auth');

const SITE_ROOT = path.join(__dirname, '..');
const WEB_DIR = path.join(__dirname, 'web');
const PORT = process.env.PORT || 8080;
const HOST = process.env.HOST || '0.0.0.0';
const SECURE_COOKIES = String(process.env.SECURE_COOKIES || '') === '1';

const app = express();
app.disable('x-powered-by');
app.use(express.json({ limit: '256kb' }));

/* ---------------- 管理员引导 ---------------- */
(function bootstrapAdmin() {
  const n = q.countAdmins.get().n;
  if (n > 0) return;
  const username = process.env.ADMIN_USERNAME || 'admin';
  let password = process.env.ADMIN_PASSWORD;
  let generated = false;
  if (!password) { password = A.randomPassword(12); generated = true; }
  q.insertUser.run({
    username, name: '管理员', password_hash: A.hashPassword(password),
    role: 'admin', status: 'active', reason: null, created_at: now(),
  });
  console.log('\n==================================================');
  console.log(' 概有数 · 已创建初始管理员账号（请妥善保存）');
  console.log('   用户名：' + username);
  console.log('   密  码：' + password + (generated ? '   (随机生成)' : '   (来自环境变量)'));
  console.log(' 登录后请进入 /admin 审批学生申请。');
  console.log('==================================================\n');
})();

/* ---------------- 通用工具 ---------------- */
function logEvent(req, type, page, payload, userIdOverride) {
  try {
    const auth = req.auth;
    q.insertEvent.run({
      user_id: userIdOverride != null ? userIdOverride : (auth ? auth.user.id : null),
      session_id: auth ? auth.session.id : null,
      type: type,
      page: page || (req.path === '/' ? '/index.html' : req.path),
      payload: payload ? JSON.stringify(payload).slice(0, 2000) : null,
      ip: A.reqIp(req),
      user_agent: (req.headers['user-agent'] || '').slice(0, 300),
      created_at: now(),
    });
  } catch (e) { /* 记录失败不阻断请求 */ }
}
function sendSetCookies(res, list) {
  const prev = res.getHeader('Set-Cookie');
  const arr = prev ? (Array.isArray(prev) ? prev.slice() : [prev]) : [];
  res.setHeader('Set-Cookie', arr.concat(list));
}
function isHtmlPage(p) {
  return p === '/' || p.endsWith('.html') || /^\/pages\//.test(p);
}

/* ---------------- 鉴权上下文 ---------------- */
app.use(function (req, res, next) {
  req.cookies = A.parseCookies(req);
  req.auth = A.loadSession(req);
  next();
});

/* ---------------- 认证 API ---------------- */
// 申请账号（无需密码；管理员审批后发放）
app.post('/api/apply', function (req, res) {
  const username = String((req.body && req.body.username) || '').trim();
  const name = String((req.body && req.body.name) || '').trim().slice(0, 50) || username;
  const reason = String((req.body && req.body.reason) || '').trim().slice(0, 500);
  if (!/^\d{6,12}$/.test(username)) {
    return res.status(400).json({ error: '请填写 6–12 位数字学号作为账号。' });
  }
  const existing = q.userByUsername.get(username);
  if (existing) {
    if (existing.status === 'pending') {
      db.prepare('UPDATE users SET name=?, reason=? WHERE id=?').run(name, reason, existing.id);
      return res.json({ ok: true, message: '你的申请已在等待审批中，请耐心等待。' });
    }
    if (existing.status === 'active') return res.status(409).json({ error: '该学号已通过审批，请直接登录。' });
    if (existing.status === 'disabled') return res.status(403).json({ error: '该账号已被停用，请联系管理员。' });
    // rejected -> 允许重新申请
    db.prepare("UPDATE users SET name=?, reason=?, status='pending', created_at=? WHERE id=?")
      .run(name, reason, now(), existing.id);
    return res.json({ ok: true, message: '已重新提交申请，等待管理员审批。' });
  }
  q.insertUser.run({
    username, name, password_hash: null, role: 'student',
    status: 'pending', reason, created_at: now(),
  });
  logEvent(req, 'apply', '/login', { username, name }, null);
  res.json({ ok: true, message: '申请已提交。管理员审批后会向你发放账号与初始密码。' });
});

// 登录
app.post('/api/login', function (req, res) {
  const username = String((req.body && req.body.username) || '').trim();
  const password = String((req.body && req.body.password) || '');
  const user = q.userByUsername.get(username);
  if (!user || !user.password_hash || !A.verifyPassword(password, user.password_hash)) {
    logEvent(req, 'login_failed', '/login', { username }, user ? user.id : null);
    return res.status(401).json({ error: '账号或密码不正确。' });
  }
  if (user.status === 'pending') return res.status(403).json({ error: '账号正在等待管理员审批。' });
  if (user.status === 'disabled') return res.status(403).json({ error: '账号已被停用，请联系管理员。' });
  if (user.status === 'rejected') return res.status(403).json({ error: '申请未通过，请联系管理员。' });

  const sess = A.createSession(user.id, req);
  q.touchLogin.run({ id: user.id, t: now(), ip: A.reqIp(req) });
  sendSetCookies(res, [
    A.cookieHeader(A.SESSION_COOKIE, sess.id, {
      maxAge: A.SESSION_TTL_MS / 1000, secure: SECURE_COOKIES,
    }),
  ]);
  req.auth = { session: { id: sess.id }, user };
  logEvent(req, 'login', '/login', { username }, user.id);
  res.json({ ok: true, role: user.role, name: user.name, username: user.username });
});

app.post('/api/logout', function (req, res) {
  if (req.auth) logEvent(req, 'logout', req.path, null);
  A.destroySession(req);
  sendSetCookies(res, [A.clearCookie(A.SESSION_COOKIE)]);
  res.json({ ok: true });
});

app.get('/api/me', function (req, res) {
  if (!req.auth) return res.status(401).json({ authed: false });
  const u = req.auth.user;
  res.json({
    authed: true, id: u.id, username: u.username, name: u.name, role: u.role,
  });
});

// 公开的邮件发号信息（登录页申请指引用）
app.get('/api/mail-info', function (req, res) {
  const m = require('./mail');
  res.json({ enabled: m.ENABLED, address: m.cfg.user || '', keywords: m.cfg.keywords || ['概有数'] });
});

app.post('/api/change-password', function (req, res) {
  if (!req.auth) return res.status(401).json({ error: '未登录' });
  const cur = String((req.body && req.body.current) || '');
  const nextPw = String((req.body && req.body.next) || '');
  const u = req.auth.user;
  if (!A.verifyPassword(cur, u.password_hash)) return res.status(403).json({ error: '当前密码不正确。' });
  if (nextPw.length < 6) return res.status(400).json({ error: '新密码至少 6 位。' });
  q.setPassword.run({ id: u.id, hash: A.hashPassword(nextPw) });
  logEvent(req, 'change_password', req.path, null);
  res.json({ ok: true });
});

/* ---------------- 行为记录 API ---------------- */
app.post('/api/event', function (req, res) {
  const type = String((req.body && req.body.type) || 'ui').slice(0, 40);
  const page = String((req.body && req.body.page) || req.get('referer') || '').slice(0, 200);
  const payload = (req.body && req.body.payload) || null;
  logEvent(req, type, page, payload);
  res.json({ ok: true });
});

/* ---------------- 个人记录 API（需登录） ---------------- */
function requireAuthApi(req, res, next) {
  if (!req.auth) return res.status(401).json({ error: '请先登录' });
  next();
}

app.get('/api/favorites', requireAuthApi, function (req, res) {
  res.json({ favorites: q.getFavs.all(req.auth.user.id).map(function (r) { return r.cid; }) });
});
app.post('/api/favorites', requireAuthApi, function (req, res) {
  const cid = String((req.body && req.body.cid) || '').trim();
  if (!cid) return res.status(400).json({ error: '缺少内容编号' });
  q.addFav.run(req.auth.user.id, cid, now());
  logEvent(req, 'fav_add', req.path, { cid });
  res.json({ ok: true, favorites: q.getFavs.all(req.auth.user.id).map(function (r) { return r.cid; }) });
});
app.delete('/api/favorites/:cid', requireAuthApi, function (req, res) {
  q.delFav.run(req.auth.user.id, req.params.cid);
  logEvent(req, 'fav_remove', req.path, { cid: req.params.cid });
  res.json({ ok: true, favorites: q.getFavs.all(req.auth.user.id).map(function (r) { return r.cid; }) });
});
app.delete('/api/favorites', requireAuthApi, function (req, res) {
  q.clearFavs.run(req.auth.user.id);
  logEvent(req, 'fav_clear', req.path, null);
  res.json({ ok: true, favorites: [] });
});

app.get('/api/mistakes', requireAuthApi, function (req, res) {
  res.json({ mistakes: q.getMistakes.all(req.auth.user.id) });
});
app.post('/api/mistakes', requireAuthApi, function (req, res) {
  const b = req.body || {};
  const step = String(b.step || '').trim();
  if (!step) return res.status(400).json({ error: '请写下错的步骤' });
  const info = q.addMistake.run({
    user_id: req.auth.user.id,
    chapter: String(b.chapter || '').slice(0, 100),
    step: step.slice(0, 1000),
    cid: String(b.cid || '').slice(0, 20),
    kind: String(b.kind || '').slice(0, 40),
    created_at: now(),
  });
  logEvent(req, 'mistake_add', req.path, { chapter: b.chapter, cid: b.cid, kind: b.kind });
  res.json({ ok: true, id: Number(info.lastInsertRowid), mistakes: q.getMistakes.all(req.auth.user.id) });
});
app.post('/api/mistakes/:id/toggle', requireAuthApi, function (req, res) {
  q.toggleMistake.run({ id: Number(req.params.id), user_id: req.auth.user.id });
  logEvent(req, 'mistake_toggle', req.path, { id: req.params.id });
  res.json({ ok: true, mistakes: q.getMistakes.all(req.auth.user.id) });
});
app.delete('/api/mistakes/:id', requireAuthApi, function (req, res) {
  q.delMistake.run(Number(req.params.id), req.auth.user.id);
  logEvent(req, 'mistake_delete', req.path, { id: req.params.id });
  res.json({ ok: true, mistakes: q.getMistakes.all(req.auth.user.id) });
});

app.get('/api/learning-state', requireAuthApi, function (req, res) {
  const id = req.auth.user.id;
  const checklist = q.getChecklist.get(id);
  res.json({
    favorites: q.getFavs.all(id).map(row => row.cid),
    mistakes: q.getMistakes.all(id),
    position: q.getPosition.get(id) || null,
    checklist: checklist ? JSON.parse(checklist.entries) : [],
  });
});

app.put('/api/checklist', requireAuthApi, function (req, res) {
  const entries = req.body && req.body.entries;
  if (!Array.isArray(entries) || entries.length !== 4 || entries.some(value => value !== 0 && value !== 1)) {
    return res.status(400).json({ error: '清单应包含四项状态。' });
  }
  q.setChecklist.run(req.auth.user.id, JSON.stringify(entries));
  res.json({ ok: true });
});

app.get('/api/position', requireAuthApi, function (req, res) {
  res.json({ position: q.getPosition.get(req.auth.user.id) || null });
});
app.post('/api/position', requireAuthApi, function (req, res) {
  const b = req.body || {};
  if (!['资源学习', '练习核对'].includes(b.module)) return res.json({ ok: true, skipped: true });
  const page = String(b.page || '');
  const anchor = String(b.anchor || '');
  if (!/^[a-z0-9]+(?:\.[a-z0-9]+)*$/.test(page) || page.length > 20 ||
      (anchor && !/^(?:slide|question)-\d{1,4}$/.test(anchor))) {
    return res.status(400).json({ error: '学习位置格式错误。' });
  }
  q.setPosition.run({
    user_id: req.auth.user.id,
    page,
    anchor,
    title: String(b.title || '').slice(0, 120),
    module: String(b.module || '').slice(0, 40),
    chapter: String(b.chapter || '').slice(0, 40),
    updated_at: now(),
  });
  res.json({ ok: true });
});

/* ---------------- 管理员 API ---------------- */
function requireAdminApi(req, res, next) {
  if (!req.auth) return res.status(401).json({ error: '未登录' });
  if (req.auth.user.role !== 'admin') return res.status(403).json({ error: '需要管理员权限' });
  next();
}
function pubUser(u) {
  return {
    id: u.id, username: u.username, name: u.name, role: u.role, status: u.status,
    reason: u.reason,
    created_at: u.created_at, approved_at: u.approved_at, last_login_at: u.last_login_at, last_ip: u.last_ip,
  };
}

app.get('/api/admin/overview', requireAdminApi, function (req, res) {
  const users = q.listUsers.all();
  const byStatus = { pending: 0, active: 0, disabled: 0, rejected: 0 };
  users.forEach(function (u) { if (byStatus[u.status] != null) byStatus[u.status]++; });
  const totalEvents = q.countEvents.get().n;
  const dayAgo = now() - 86400000;
  const activeToday = db.prepare('SELECT COUNT(DISTINCT user_id) AS n FROM events WHERE created_at > ? AND user_id IS NOT NULL').get(dayAgo).n;
  const eventsToday = db.prepare('SELECT COUNT(*) AS n FROM events WHERE created_at > ?').get(dayAgo).n;
  res.json({
    students: users.filter(function (u) { return u.role === 'student'; }).length,
    byStatus: byStatus, totalEvents: totalEvents,
    activeToday: activeToday, eventsToday: eventsToday,
  });
});

app.get('/api/admin/applications', requireAdminApi, function (req, res) {
  res.json({ applications: q.listApplications.all().map(pubUser) });
});
app.post('/api/admin/applications/:id/approve', requireAdminApi, function (req, res) {
  const u = q.userById.get(Number(req.params.id));
  if (!u) return res.status(404).json({ error: '无此申请' });
  if (u.status === 'active') return res.status(409).json({ error: '该账号已通过。' });
  const pw = A.randomPassword(10);
  q.approveUser.run({ id: u.id, hash: A.hashPassword(pw), approved_at: now() });
  logEvent(req, 'admin_approve', '/admin', { username: u.username }, u.id);
  res.json({ ok: true, username: u.username, initialPassword: pw,
    message: '请把账号和初始密码通过安全渠道告诉该学生，并提醒其首次登录后修改密码。' });
});
app.post('/api/admin/applications/:id/reject', requireAdminApi, function (req, res) {
  const u = q.userById.get(Number(req.params.id));
  if (!u) return res.status(404).json({ error: '无此申请' });
  q.setUserStatus.run({ id: u.id, status: 'rejected' });
  logEvent(req, 'admin_reject', '/admin', { username: u.username }, u.id);
  res.json({ ok: true });
});

app.get('/api/admin/users', requireAdminApi, function (req, res) {
  res.json({ users: q.listUsers.all().map(pubUser) });
});
app.post('/api/admin/users/:id/disable', requireAdminApi, function (req, res) {
  const id = Number(req.params.id);
  q.setUserStatus.run({ id: id, status: 'disabled' });
  q.deleteUserSessions.run(id);
  logEvent(req, 'admin_disable', '/admin', { id: id });
  res.json({ ok: true });
});
app.post('/api/admin/users/:id/enable', requireAdminApi, function (req, res) {
  const id = Number(req.params.id);
  q.setUserStatus.run({ id: id, status: 'active' });
  logEvent(req, 'admin_enable', '/admin', { id: id });
  res.json({ ok: true });
});
app.post('/api/admin/users/:id/reset-password', requireAdminApi, function (req, res) {
  const u = q.userById.get(Number(req.params.id));
  if (!u) return res.status(404).json({ error: '无此用户' });
  const pw = A.randomPassword(10);
  q.setPassword.run({ id: u.id, hash: A.hashPassword(pw) });
  q.deleteUserSessions.run(u.id);
  logEvent(req, 'admin_reset_password', '/admin', { username: u.username });
  res.json({ ok: true, username: u.username, initialPassword: pw });
});

app.get('/api/admin/events', requireAdminApi, function (req, res) {
  const limit = Math.min(500, Math.max(10, parseInt(req.query.limit || '100', 10) || 100));
  const offset = Math.max(0, parseInt(req.query.offset || '0', 10) || 0);
  let rows = q.recentEvents.all({ limit: limit, offset: offset });
  if (req.query.user_id) rows = rows.filter(function (r) { return String(r.user_id) === String(req.query.user_id); });
  if (req.query.type) rows = rows.filter(function (r) { return r.type === req.query.type; });
  res.json({ events: rows, total: q.countEvents.get().n });
});

app.get('/api/admin/analytics', requireAdminApi, function (req, res) {
  const topPages = db.prepare(`SELECT page, COUNT(*) AS n FROM events
    WHERE type='pageview' AND page IS NOT NULL GROUP BY page ORDER BY n DESC LIMIT 15`).all();
  const topSearches = db.prepare(`SELECT payload, COUNT(*) AS n FROM events
    WHERE type='search' GROUP BY payload ORDER BY n DESC LIMIT 15`).all()
    .map(function (r) { let t = r.payload; try { t = JSON.parse(r.payload).q || r.payload; } catch (e) {} return { q: t, n: r.n }; });
  const byType = db.prepare(`SELECT type, COUNT(*) AS n FROM events GROUP BY type ORDER BY n DESC LIMIT 20`).all();
  const perUser = db.prepare(`SELECT u.username, u.name, COUNT(e.id) AS n
    FROM users u LEFT JOIN events e ON e.user_id = u.id
    WHERE u.role='student' GROUP BY u.id ORDER BY n DESC LIMIT 30`).all();
  res.json({ topPages: topPages, topSearches: topSearches, byType: byType, perUser: perUser });
});

/* ---------------- 页面与静态托管 ---------------- */
app.get('/assets/js/runtime.js', function (req, res) {
  res.set('Cache-Control', 'no-cache').type('application/javascript').send('window.GYS_SERVER = true;');
});
app.get('/login.html', function (req, res) {
  const next = String(req.query.next || '/index.html');
  res.redirect('/login?next=' + encodeURIComponent(next.startsWith('/') ? next : '/' + next));
});
app.get('/login', function (req, res) {
  res.sendFile(path.join(WEB_DIR, 'login.html'));
});
app.get('/admin', function (req, res) {
  if (!req.auth || req.auth.user.role !== 'admin') {
    return res.redirect('/login?next=' + encodeURIComponent('/admin'));
  }
  logEvent(req, 'admin_view', '/admin', null);
  res.sendFile(path.join(WEB_DIR, 'admin.html'));
});

// 鉴权网关：内容页需登录；登录页/接口/基础样式开放
app.use(function (req, res, next) {
  const p = req.path;
  // 服务端源码、数据库与邮箱配置绝不对外暴露（即便已登录）
  if (p === '/server' || p.startsWith('/server/')) return res.status(404).send('Not Found');
  const open = p === '/login' || p.startsWith('/api/') || p === '/favicon.ico' ||
    p.startsWith('/assets/css/') || p.startsWith('/assets/vendor/') ||
    p.startsWith('/assets/img/') || p === '/robots.txt';
  if (open) return next();
  if (req.auth && req.auth.user) {
    if (isHtmlPage(p) && req.method === 'GET') logEvent(req, 'pageview', p === '/' ? '/index.html' : p, null);
    return next();
  }
  // 未登录
  if (p.startsWith('/assets/')) return next(); // 放行其余静态资源，避免登录页样式/脚本 404
  if (p === '/admin') return res.redirect('/login?next=%2Fadmin');
  const nx = encodeURIComponent(p === '/' && !req.originalUrl.includes('?') ? '/index.html' : req.originalUrl);
  return res.redirect('/login?next=' + nx);
});

app.use(express.static(SITE_ROOT, { extensions: ['html'], index: 'index.html' }));

// 404
app.use(function (req, res) { res.status(404).send('Not Found'); });

// 定期清理过期会话
setInterval(function () { try { q.purgeSessions.run(now()); } catch (e) {} }, 1000 * 60 * 30).unref();

const server = app.listen(PORT, HOST, function () {
  const activePort = server.address().port;
  console.log('概有数服务已启动： http://' + (HOST === '0.0.0.0' ? 'localhost' : HOST) + ':' + activePort + '/');
  console.log('数据库文件： ' + require('./db').DB_PATH);
  console.log('管理后台：   http://localhost:' + activePort + '/admin');
  require('./mail').start();
});
