'use strict';
/* 概有数后端 · 认证 / 会话 / 密码哈希
   密码用 Node 内置 scrypt 加盐哈希；不引入额外依赖。 */

const crypto = require('node:crypto');
const { q, now } = require('./db');

const SESSION_COOKIE = 'gys_sid';
const SESSION_TTL_MS = 1000 * 60 * 60 * 12; // 12 小时

/* ---------------- 密码 ---------------- */
function hashPassword(pw) {
  const salt = crypto.randomBytes(16).toString('hex');
  const hash = crypto.scryptSync(String(pw), salt, 64).toString('hex');
  return salt + ':' + hash;
}
function verifyPassword(pw, stored) {
  if (!stored || stored.indexOf(':') < 0) return false;
  const [salt, hash] = stored.split(':');
  const a = Buffer.from(hash, 'hex');
  const b = crypto.scryptSync(String(pw), salt, 64);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}
function randomPassword(len = 10) {
  // 去掉易混淆字符，方便管理员口头/线下转告学生
  const alphabet = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789';
  let out = '';
  const bytes = crypto.randomBytes(len);
  for (let i = 0; i < len; i++) out += alphabet[bytes[i] % alphabet.length];
  return out;
}

/* ---------------- token / hash ---------------- */
function token() { return crypto.randomBytes(24).toString('base64url'); }
function sha(s) { return crypto.createHash('sha256').update(String(s)).digest('hex'); }

/* ---------------- cookie ---------------- */
function parseCookies(req) {
  const out = {};
  const raw = req.headers.cookie;
  if (!raw) return out;
  raw.split(';').forEach(function (part) {
    const i = part.indexOf('=');
    if (i < 0) return;
    const k = part.slice(0, i).trim();
    const v = part.slice(i + 1).trim();
    try { out[k] = decodeURIComponent(v); } catch (e) { out[k] = v; }
  });
  return out;
}
function cookieHeader(name, value, opts) {
  opts = opts || {};
  let s = name + '=' + encodeURIComponent(value);
  s += '; Path=' + (opts.path || '/');
  s += '; HttpOnly';
  s += '; SameSite=Lax';
  if (opts.maxAge != null) s += '; Max-Age=' + Math.floor(opts.maxAge);
  if (opts.secure) s += '; Secure';
  return s;
}
function clearCookie(name) { return cookieHeader(name, '', { maxAge: 0 }); }

/* ---------------- 会话 ---------------- */
function createSession(userId, req) {
  const id = token();
  const t = now();
  q.insertSession.run({
    id: id,
    user_id: userId,
    created_at: t,
    expires_at: t + SESSION_TTL_MS,
    ip: reqIp(req),
    user_agent: (req.headers['user-agent'] || '').slice(0, 300),
  });
  return { id: id, expires_at: t + SESSION_TTL_MS };
}
function loadSession(req) {
  const cookies = parseCookies(req);
  const sid = cookies[SESSION_COOKIE];
  if (!sid) return null;
  const s = q.getSession.get(sid);
  if (!s) return null;
  if (s.expires_at < now()) { q.deleteSession.run(sid); return null; }
  const user = q.userById.get(s.user_id);
  if (!user || user.status !== 'active') { q.deleteSession.run(sid); return null; }
  return { session: s, user: user };
}
function destroySession(req) {
  const cookies = parseCookies(req);
  const sid = cookies[SESSION_COOKIE];
  if (sid) q.deleteSession.run(sid);
}

function reqIp(req) {
  const xf = req.headers['x-forwarded-for'];
  if (xf) return String(xf).split(',')[0].trim();
  return (req.socket && req.socket.remoteAddress) || '';
}

module.exports = {
  SESSION_COOKIE, SESSION_TTL_MS,
  hashPassword, verifyPassword, randomPassword, token, sha,
  parseCookies, cookieHeader, clearCookie,
  createSession, loadSession, destroySession,
  reqIp,
};
