# 概有数 · 把一门课收进一个网站

北京大学《概率统计（B）》学习网站，信息架构设计与实践第 1 小组（元组）作业四提交源代码。

## 快速浏览

1. 纯浏览内容（课程定位、资源学习、练习核对、拓展资源、检索）不需要后端：解压后直接双击根目录的 `index.html` 即可，或在本目录执行 `python -m http.server 8000` 后访问 `http://localhost:8000/`。
2. 登录、收藏、错因、学习位置等个人记录功能需要服务端：见「服务端」一节，需 `cd server && npm install && npm start`。
3. GitHub Pages 等纯静态空间只能浏览公共内容；个人记录功能只在带服务端的部署上可用。

推荐使用 Chrome / Edge 最新版；移动端布局以 390px 宽度设计并实测。

## 账号与个人记录

- 账号由管理员审批发放：学生填学号申请，管理员在 `/admin` 批准后生成初始密码（只显示一次）。
- 收藏、错因、学习位置保存在服务端 SQLite 数据库，不依赖浏览器 `localStorage`，换设备登录后记录仍在。
- 全站行为统一埋点入库（检索、展开解析、媒体播放等），管理员后台可查看行为分析与活动流。

## 目录结构

```
index.html                首页（全局页 0.0.1）
search.html               检索结果页（全局页 0.2.1）
pages/                    119 个页面（课程定位 10 + 资源学习 50 + 练习核对 40 + 个人记录 4 + 拓展资源 12）
assets/css/site.css       全站设计系统：纸色、深蓝、橙色、五个模块色
assets/js/site.js         全站交互：导航、检索、筛选、收藏、错因、清单、灯箱、音频
assets/js/data.js         页面索引数据（由构建脚本生成）
assets/img/               站内图像与媒体封面
assets/media/             示例音频与视频
assets/vendor/katex/      KaTeX 样式与字体（公式已预渲染为静态 HTML）
server/                   Node + Express + SQLite 服务端（登录、审批、个人记录、行为库）
  server/web/login.html   登录页（由服务端托管在 /login）
build/                    构建与数据处理脚本
```

## 服务端

```bash
cd server
npm install          # 仅安装 express 一个依赖（数据库用 Node 内置 node:sqlite）
npm start            # 默认 http://localhost:8080/
```

要求 Node.js >= 22.5。首次启动自动建库（`server/data/gaiyoushu.db`），创建初始管理员并在控制台打印随机密码。环境变量（`PORT`、`ADMIN_USERNAME`、`ADMIN_PASSWORD`、`GYS_DB` 等）与部署步骤详见 `server/README.md`。

## 构建脚本说明

| 文件 | 作用 |
| --- | --- |
| `build/build_site.py` | 主构建器：读取 `build/data/data.json` 与正文，生成 119 个页面（含 `index.html`、`search.html`）与 `assets/js/data.js`，调用 KaTeX 预渲染公式。 |
| `build/lib_md.py` | Markdown 子集渲染、公式抽取与回填、链接检查。 |
| `build/extract.py` | 历史数据导入脚本：把作业二、作业三的 Excel 交付物转换为 `data.json`。需要原始 Excel，提交包未附带。 |
| `build/render_math.js` | 调用 KaTeX 批量渲染公式的 Node 脚本。 |
| `build/data/data.json` | 规范数据源：94 条内容、119 个页面、48 个术语及全部元数据。 |
| `build/data/stats.json` | 构建统计：模块、类型、难度、对象、模板等计数。 |
| `build/data/bodies/` | 各内容页正文源文件（Markdown 子集）。 |
| `build/data/notes/` | 各内容页的编写说明与来源备注。 |
| `build/package.json` | 构建期依赖：KaTeX。 |

## 重新构建（可选）

浏览网站不需要构建。只有在修改 `build/data/` 下的内容后，才需要重新生成页面：

```bash
cd build
npm install
python build_site.py
```

要求 Python 3.10+、Node.js 18+。构建会覆盖 `pages/` 与 `assets/js/data.js`，并在 `build/` 下生成 `math_in.json`、`math_out.json`、`link_report.txt` 三个中间/检查文件。

## 部署

- 纯静态空间（如 GitHub Pages）：上传本目录（除 `build/`、`server/` 外），保证 `index.html` 位于站点根目录。仅公共内容可用，登录与个人记录不可用。
- 完整部署：以 `server/` 为工作目录运行服务端，服务端同时托管 `pages/`、`assets/` 等静态资源与 `/api/*` 接口；登录页在 `/login`。开发舱部署记录见 `server/README.md`。

## 三处地址（v1.0）

- GitHub 仓库：https://github.com/Wang-taowen/gaiyoushu
- 课程开发舱：http://162.105.19.127:8102/（小组舱 2026002，含完整服务端）
- 课程展廊：http://162.105.19.127:4173/learn/progress

三处使用同一份提交包与同一个入口页面 `index.html`。

## 已知边界

- 账号需管理员审批，无开放自助注册；静态部署（GitHub Pages）上登录与个人记录不可用。
- 检索为客户端检索，适合当前 94 条内容规模。
- 课堂回放未取得公开链接，相关页面用课件页码替代时间段定位。
- 教材插图与部分往年题受版权与来源限制，正文以文字说明为主。
