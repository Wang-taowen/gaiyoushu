# 概有数 · 服务端运行与部署说明

网站已从纯静态改为 **Node + Express + SQLite** 服务端架构：
账号需管理员审批发放，可在任意电脑登录，全站行为入库，个人记录（收藏/错因/学习位置）存服务器数据库。

## 1. 环境要求

- **Node.js >= 22.5**（使用内置 `node:sqlite`，无需编译原生模块）。本地开发机为 Node v24。
- 无需 Python（仅在重新生成页面内容时需要，见第 6 节）。

## 2. 安装与启动

```bash
cd server
npm install          # 仅安装 express 一个依赖
npm start            # 默认 http://localhost:8080/
```

首次启动会自动：
1. 建库（`server/data/gaiyoushu.db`，WAL 模式）；
2. 创建初始管理员并在控制台打印一次账号密码（随机生成，请立刻保存）：

```
==================================================
 概有数 · 已创建初始管理员账号（请妥善保存）
   用户名：admin
   密  码：xxxxxxxxxxxx   (随机生成)
 登录后请进入 /admin 审批学生申请。
==================================================
```

## 3. 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PORT` | 8080 | 监听端口 |
| `HOST` | 0.0.0.0 | 监听地址 |
| `ADMIN_USERNAME` | admin | 初始管理员用户名（仅首次建库生效） |
| `ADMIN_PASSWORD` | 随机 | 初始管理员密码（不设则随机生成并打印） |
| `SECURE_COOKIES` | 空 | 设为 `1` 时 Cookie 加 Secure（HTTPS 部署时开启） |
| `GYS_DB` | server/data/gaiyoushu.db | 数据库文件路径 |
| `GYS_DATA_DIR` | server/data | 数据目录 |

## 4. 使用流程

1. **学生**：打开网站任意内容页 → 被引导到 `/login` → 切到「申请账号」→ 填学号（6–12 位数字），昵称与理由选填（不填昵称默认显示学号）。
2. **管理员**：登录 `/admin` → 「待审申请」→ 批准 → 系统生成初始密码（**只显示一次**，通过安全渠道发给学生）。
3. **学生**：用学号 + 初始密码登录，可在任意电脑使用（无设备绑定）。建议首登后修改密码。
4. **管理员后台**：概览 / 待审申请 / 用户管理（停用、启用、重置密码）/ 行为分析（热门页面、检索词、事件类型、每生活动量）/ 活动流（全部行为记录，可筛选）。

## 5. 部署到服务器

### 已部署：信架构教学开发舱（2026-12-01）

- **线上地址：http://162.105.19.127:8102/**（小组舱 2026002，端口 8102 已放行）
- 代码在舱内 `~/2026002/gys2/`，数据库 `gys2/server/data/gaiyoushu.db`
- 管理员 `admin`，初始密码为首次启动时随机生成（见部署记录），登录后请尽快修改
- 舱重启后恢复服务：平台启动小组舱 → 开发舱终端执行
  ```
  cd gys2/server
  run node start.js as gys
  ```
- 舱内限制：工作区配额 20MB；上传接口会打平目录结构（部署时用内嵌 base64 的 .js 自解包绕过）；`.py/.cjs` 不允许上传；`rm` 只支持 `-r/-rf`
- 旧的 8100 静态服务已停止，旧文件已清理（本地与 GitHub 仍有完整备份）

### 部署到自己的服务器

```bash
# 服务器上
git clone / scp 整个项目目录
cd gaiyoushu-main/server
npm install --omit=dev
PORT=4173 ADMIN_USERNAME=admin ADMIN_PASSWORD='强密码' node index.js
```

- 生产建议用 `pm2 start index.js --name gaiyoushu` 或 systemd 常驻，并放在 Nginx/Caddy 反代之后（反代需转发 `X-Forwarded-For`）。
- HTTPS 下设置 `SECURE_COOKIES=1`。
- 备份只需拷走 `server/data/gaiyoushu.db*`。
- 注意：`http://162.105.19.127:4173/` 本身是信架构平台前端，不能直接挂本后端；但平台的小组开发舱可以（见上节，已部署到 8102 端口）。

## 6. 内容与页面再生成

- 页面由 `build/build_site.py` 从 `build/data/` 生成；改内容后执行：
  ```bash
  cd build && npm install && python build_site.py
  ```
- `assets/js/site.js`、`assets/css/site.css`、`server/` 下所有文件为手写，**不要**用生成器覆盖。

## 7. 目录结构

```
server/
  index.js      Express 主程序（API + 鉴权网关 + 静态托管）
  db.js         node:sqlite 建库与语句
  auth.js       scrypt 密码、会话、Cookie
  web/login.html  登录/申请页（服务端直发）
  web/admin.html  管理员后台（服务端直发）
  data/           SQLite 数据库（运行时生成）
```
