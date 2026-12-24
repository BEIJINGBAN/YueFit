# 跃练越好 · YueFit

一个面向手机的周期训练计划网站。管理员维护一份共享计划，访客不需要账号。训练进度留在各自浏览器。

从 AGENTS.md 开始。首次接手见 [进度交接](docs/handoff.md)，产品约定见 [决策记录](docs/decisions.md)，回归测试见 [验收清单](docs/acceptance.md)。

## Windows 本地启动

解压后进入包含 main.go 和 go.mod 的目录。需要 Go 1.24 或更新版本。下方命令适用于 PowerShell。

```powershell
hostname
Get-Location
go version
go build -o yuefit.exe .
.\yuefit.exe
```

浏览器打开 http://127.0.0.1:8787/ 。按 Ctrl+C 停止。在同一目录重新启动可复用数据。前端是编译时嵌入的，改动 web/ 后必须重新编译。无需安装 Node、数据库或 Nginx。

首次运行在当前目录创建 data/，包含计划和管理员认证信息。计划初始值来自 seed.json，以服务器首次启动的北京时间日期为 A 日。管理员可随后调整日期和类型。后续修改种子不会自动覆盖现有计划。

## 文件索引

- main.go 管理 HTTP、Session、校验、并发版本、JSON 读写和静态资源。
- seed.json 包含 A/B/C 三份初始训练模板。
- web/index.html 包含原生前端、日期算法、管理面板和双模式训练。
- web/sw.js、manifest.webmanifest、icon-*.png 提供 PWA 支持。
- smoke.py 使用 Python 标准库，在临时工作目录测试服务。原脚本按 Linux 可执行文件名查找 yuefit，Windows 使用前需适配为 yuefit.exe。
- data/plan.json 为实际计划，data/plan.bak.json 保留上次写入前的版本。data/auth.json 为认证数据。备份需另行保管，勿公开 data/。

Linux 构建时可用 CGO_ENABLED=0 编译相应架构的独立二进制，目标机器无需安装 Go。公网访问计划使用现有 Nginx Proxy Manager 反代至 Go 服务根路径。若代理运行在 Docker 内，需确认网络可达性，容器回环地址不能代指宿主机。当前不执行生产部署。
