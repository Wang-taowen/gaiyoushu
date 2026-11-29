# 概有数 · 把一门课收进一个网站

北京大学《概率统计（B）》学习网站，信息架构设计与实践第 1 小组（元组）作业四提交源代码。

## 快速浏览

1. 解压后直接双击根目录的 `index.html`，用浏览器打开即可浏览全站。
2. 全站为纯静态页面，不需要后端、数据库，也不需要联网。
3. 如需以 HTTP 方式浏览，可在本目录执行 `python -m http.server 8000`，再访问 `http://localhost:8000/`。

推荐使用 Chrome / Edge 最新版；移动端布局以 390px 宽度设计并实测。

## 演示账号与本地数据

- 登录页接受任意 10 位数字学号与任意密码；演示学号可用 `2500016649`。
- 收藏、错因、练习清单、阅读位置保存在浏览器 `localStorage`，不会上传服务器。
- 清除浏览器站点数据会同时清除个人记录。

## 目录结构

```
index.html                首页（全局页 0.0.1）
login.html                登录页（全局页 0.1.1）
search.html               检索结果页（全局页 0.2.1）
pages/                    109 个页面（23 个列表页 + 86 个内容页）
assets/css/site.css       全站设计系统：纸色、深蓝、橙色、四个模块色
assets/js/site.js         全站交互：导航、检索、筛选、收藏、错因、清单、灯箱、音频
assets/js/data.js         页面索引数据（由构建脚本生成）
assets/img/               站内图像与媒体封面
assets/media/             示例音频与视频
assets/vendor/katex/      KaTeX 样式与字体（公式已预渲染为静态 HTML）
build/                    构建与数据处理脚本
```

## 构建脚本说明

| 文件 | 作用 |
| --- | --- |
| `build/build_site.py` | 主构建器：读取 `build/data/data.json` 与正文，生成 112 个页面、`assets/js/data.js`，调用 KaTeX 预渲染公式。 |
| `build/lib_md.py` | Markdown 子集渲染、公式抽取与回填、链接检查。 |
| `build/extract.py` | 历史数据导入脚本：把作业二、作业三的 Excel 交付物转换为 `data.json`。需要原始 Excel，提交包未附带。 |
| `build/render_math.js` | 调用 KaTeX 批量渲染公式的 Node 脚本。 |
| `build/data/data.json` | 规范数据源：87 条内容、112 个页面、48 个术语及全部元数据。 |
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

## 部署到静态空间

将本目录（除 `build/` 外）整体上传到任意静态空间，保证 `index.html` 位于站点根目录即可。开发舱、课程展廊与 GitHub 仓库应使用同一份提交包，保证三处版本一致。

## 三处地址（v1.0）

- GitHub 仓库：https://github.com/Wang-taowen/gaiyoushu
- 课程开发舱：http://162.105.19.127:8100/
- 课程展廊：http://162.105.19.127:4173/learn/progress

三处使用同一份提交包与同一个入口页面 `index.html`。

## 已知边界

- 登录为本地演示，不做真实身份校验，不做多设备同步。
- 检索为客户端检索，适合当前 87 条内容规模。
- 课堂回放未取得公开链接，相关页面用课件页码替代时间段定位。
- 教材插图与部分往年题受版权与来源限制，正文以文字说明为主。
