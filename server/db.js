'use strict';
/* 概有数后端 · 数据层
   使用 Node 内置 node:sqlite（Node >= 22.5），零原生依赖。
   所有表在服务启动时自动创建；管理员账号首次启动时引导创建。 */

const path = require('node:path');
const fs = require('node:fs');

let DatabaseSync;
try {
  ({ DatabaseSync } = require('node:sqlite'));
} catch (err) {
  console.error('\n[概有数] 无法加载 node:sqlite。');
  console.error('当前 Node 版本：' + process.version + '。本服务需要 Node 22.5 或更高版本。');
  console.error('请升级 Node 后重试。下载：https://nodejs.org/\n');
  process.exit(1);
}

const DATA_DIR = process.env.GYS_DATA_DIR || path.join(__dirname, 'data');
if (!fs.existsSync(DATA_DIR)) fs.mkdirSync(DATA_DIR, { recursive: true });
const DB_PATH = process.env.GYS_DB || path.join(DATA_DIR, 'gaiyoushu.db');

const db = new DatabaseSync(DB_PATH);
db.exec('PRAGMA journal_mode = WAL;');
db.exec('PRAGMA foreign_keys = ON;');

db.exec(`
CREATE TABLE IF NOT EXISTS users (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  username        TEXT UNIQUE NOT NULL,
  name            TEXT,
  password_hash   TEXT,
  role            TEXT NOT NULL DEFAULT 'student',
  status          TEXT NOT NULL DEFAULT 'pending',
  reason          TEXT,
  device_token_hash TEXT,
  device_label    TEXT,
  created_at      INTEGER NOT NULL,
  approved_at     INTEGER,
  last_login_at   INTEGER,
  last_ip         TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
  id          TEXT PRIMARY KEY,
  user_id     INTEGER NOT NULL,
  created_at  INTEGER NOT NULL,
  expires_at  INTEGER NOT NULL,
  ip          TEXT,
  user_agent  TEXT
);

CREATE TABLE IF NOT EXISTS events (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id     INTEGER,
  session_id  TEXT,
  type        TEXT NOT NULL,
  page        TEXT,
  payload     TEXT,
  ip          TEXT,
  user_agent  TEXT,
  created_at  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS favorites (
  user_id     INTEGER NOT NULL,
  cid         TEXT NOT NULL,
  created_at  INTEGER NOT NULL,
  PRIMARY KEY (user_id, cid)
);

CREATE TABLE IF NOT EXISTS mistakes (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id     INTEGER NOT NULL,
  chapter     TEXT,
  step        TEXT,
  cid         TEXT,
  kind        TEXT,
  done        INTEGER NOT NULL DEFAULT 0,
  created_at  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS positions (
  user_id     INTEGER PRIMARY KEY,
  page        TEXT,
  title       TEXT,
  module      TEXT,
  chapter     TEXT,
  anchor      TEXT,
  updated_at  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS checklists (
  user_id     INTEGER PRIMARY KEY,
  entries     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_user ON events(user_id);
CREATE INDEX IF NOT EXISTS idx_events_type ON events(type);
CREATE INDEX IF NOT EXISTS idx_events_time ON events(created_at);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_mistakes_user ON mistakes(user_id);

CREATE TABLE IF NOT EXISTS mail_state (
  k TEXT PRIMARY KEY,
  v TEXT
);
`);

// 邮件自动发号：记录账号来源邮箱（旧库平滑升级）
try { db.exec('ALTER TABLE users ADD COLUMN email TEXT'); } catch (e) { /* 列已存在 */ }

if (!db.prepare('PRAGMA table_info(positions)').all().some(column => column.name === 'anchor')) {
  db.exec('ALTER TABLE positions ADD COLUMN anchor TEXT');
}

const now = () => Date.now();

const q = {
  userByUsername: db.prepare('SELECT * FROM users WHERE username = ?'),
  userByEmail: db.prepare('SELECT * FROM users WHERE email = ?'),
  userById: db.prepare('SELECT * FROM users WHERE id = ?'),
  insertUser: db.prepare(`INSERT INTO users
    (username, name, password_hash, role, status, reason, created_at)
    VALUES (@username, @name, @password_hash, @role, @status, @reason, @created_at)`),
  countAdmins: db.prepare("SELECT COUNT(*) AS n FROM users WHERE role = 'admin'"),
  listApplications: db.prepare(
    "SELECT * FROM users WHERE status = 'pending' AND role = 'student' ORDER BY created_at DESC"),
  listUsers: db.prepare('SELECT * FROM users ORDER BY created_at DESC'),
  approveUser: db.prepare(`UPDATE users SET status='active', password_hash=@hash,
    approved_at=@approved_at WHERE id=@id`),
  setUserStatus: db.prepare('UPDATE users SET status=@status WHERE id=@id'),
  setPassword: db.prepare('UPDATE users SET password_hash=@hash WHERE id=@id'),
  touchLogin: db.prepare('UPDATE users SET last_login_at=@t, last_ip=@ip WHERE id=@id'),

  insertSession: db.prepare(`INSERT INTO sessions (id, user_id, created_at, expires_at, ip, user_agent)
    VALUES (@id, @user_id, @created_at, @expires_at, @ip, @user_agent)`),
  getSession: db.prepare('SELECT * FROM sessions WHERE id = ?'),
  deleteSession: db.prepare('DELETE FROM sessions WHERE id = ?'),
  deleteUserSessions: db.prepare('DELETE FROM sessions WHERE user_id = ?'),
  purgeSessions: db.prepare('DELETE FROM sessions WHERE expires_at < ?'),

  insertEvent: db.prepare(`INSERT INTO events (user_id, session_id, type, page, payload, ip, user_agent, created_at)
    VALUES (@user_id, @session_id, @type, @page, @payload, @ip, @user_agent, @created_at)`),
  recentEvents: db.prepare(`SELECT e.*, u.username, u.name FROM events e
    LEFT JOIN users u ON u.id = e.user_id
    ORDER BY e.created_at DESC LIMIT @limit OFFSET @offset`),
  countEvents: db.prepare('SELECT COUNT(*) AS n FROM events'),

  getFavs: db.prepare('SELECT cid FROM favorites WHERE user_id = ? ORDER BY created_at DESC'),
  addFav: db.prepare('INSERT OR IGNORE INTO favorites (user_id, cid, created_at) VALUES (?, ?, ?)'),
  delFav: db.prepare('DELETE FROM favorites WHERE user_id = ? AND cid = ?'),
  clearFavs: db.prepare('DELETE FROM favorites WHERE user_id = ?'),

  getMistakes: db.prepare('SELECT * FROM mistakes WHERE user_id = ? ORDER BY created_at DESC'),
  addMistake: db.prepare(`INSERT INTO mistakes (user_id, chapter, step, cid, kind, done, created_at)
    VALUES (@user_id, @chapter, @step, @cid, @kind, 0, @created_at)`),
  toggleMistake: db.prepare('UPDATE mistakes SET done = 1 - done WHERE id = @id AND user_id = @user_id'),
  delMistake: db.prepare('DELETE FROM mistakes WHERE id = ? AND user_id = ?'),

  getPosition: db.prepare('SELECT * FROM positions WHERE user_id = ?'),
  getChecklist: db.prepare('SELECT entries FROM checklists WHERE user_id = ?'),
  setChecklist: db.prepare(`INSERT INTO checklists (user_id, entries) VALUES (?, ?)
    ON CONFLICT(user_id) DO UPDATE SET entries=excluded.entries`),
  setPosition: db.prepare(`INSERT INTO positions (user_id, page, title, module, chapter, anchor, updated_at)
    VALUES (@user_id, @page, @title, @module, @chapter, @anchor, @updated_at)
    ON CONFLICT(user_id) DO UPDATE SET
      page=excluded.page, title=excluded.title, module=excluded.module,
      chapter=excluded.chapter, anchor=excluded.anchor, updated_at=excluded.updated_at`),

  getMailState: db.prepare('SELECT v FROM mail_state WHERE k = ?'),
  setMailState: db.prepare(`INSERT INTO mail_state (k, v) VALUES (@k, @v)
    ON CONFLICT(k) DO UPDATE SET v=excluded.v`),
};

module.exports = { db, q, now, DB_PATH };
