# 第三阶段训练预览与迁移记录

基线为 develop 5d19e54。独立分支 feature/training-3-4 仅实现第三阶段。预览按请求读取 web/index.html 并内联训练脚本、样式。未修改现役资源、Go、种子或数据结构。

## 本机运行

项目根目录执行 `python -B frontend/training-preview/preview.py`，浏览器访问 http://127.0.0.1:18789/ 。本机只读服务使用 seed.json 的原 26 项，启动日为 A 日。此端口与线上存储隔离，无管理员写入和 Service Worker。Ctrl+C 结束。

构建端在 Python 里将 frontend/training-preview 加入 sys.path 后执行 `from preview import page`。调用 `page(production=True)` 返回可写入临时构建目录的完整 HTML，保留 Go API、管理员入口和 /sw.js 注册。沿用原 web 下的图标、清单和 SW。生产 HTML 不包含预览服务或模拟接口。

## 行为与边界

- #17 清单主体左滑下一天、右滑前一天，周栏仍切周。训练主体左滑下一动作、右滑上一动作，到边界停住。控件、屏幕边缘、多指、短滑和明显纵向滑动不触发。有效滑动后 350 毫秒内抑制主体误点击。滑动只改变浏览位置。
- #12 保留全部热身段的负荷和次数提示，合并为一个可撤销的热身组。热身可跳过，独立于正式组，不推进动作。
- #13 进入未完成的训练时开始全程计时，回清单仍计时，可手动暂停和继续。全部动作完成自动停表。休息倒计时沿用 V7。
- 热身与全程计时仅存于页面内存，刷新、跨日、计划版本切换时重置。正式组、完成状态和位置均由 V7 负责，沿用原键及字段语义。没有逐组重量或历史功能。

## 验证

- Windows 原版和临时目录中嵌入生产 HTML 的 Go 构建均通过 smoke.py，测试使用临时数据和 Windows 可执行文件路径。覆盖静态资源、26 项计划、登录、鉴权、保存、冲突、注销和重启恢复。
- 本机已安装 Python Playwright 和 Chrome。执行 `python -B frontend/training-preview/test_preview.py` 通过。Chrome 390×844 模拟触摸，覆盖双向滑动、短滑和取消、误点击、首项边界、两段热身计一组与撤销、计时独立与停表、正式组三组推进、刷新恢复及原进度字段比对。验证生产 HTML 保留接口与 SW 注册。
- 未验收手机真机手势、后台节流、PWA 更新与离线、微信开发者工具及小程序真机。未部署。本次是 V7 增量预览，后续 uni-app 迁移仍按日期与模型、清单、训练、管理顺序推进。

## 第三阶段发布

用 python -B deploy/build_training.py <新输出路径> 构建 Linux amd64 程序。脚本在临时目录内生成首页并根据首页摘要更新 SW 缓存名。直接 go build 仍构建原版 V7。计时用例改为等待显示实际变化后，Chrome 模拟测试连续三次通过。发布页面 SHA256 为 bfe4dc70ba4242651dc087c6d9a5b7c7cfdf27118ec3c77a395f136bd764cadd。部署结果以 ZPlan #12、#13、#17 为准。
