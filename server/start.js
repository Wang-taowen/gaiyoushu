'use strict';
// 教学开发舱启动器：固定使用已放行端口 8102（可用 PORT 环境变量覆盖）
process.env.PORT = process.env.PORT || '8102';
process.env.HOST = process.env.HOST || '0.0.0.0';
require('./index.js');
