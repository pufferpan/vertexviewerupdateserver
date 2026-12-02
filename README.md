# VertexViewer 测试版本校验

这是公开的签名清单仓库。软件每次启动先访问 GitHub Raw，失败后尝试 GitHub API、jsDelivr 和 Fastly 镜像。下载来源只能提供清单，不能指定本地文件路径或执行命令。

客户端内置 Ed25519 公钥。只有 `policy/manifest.json` 中通过验签的内容有效，`manifest-readable.json` 仅方便人工检查。

直连会校验系统信任链中的 HTTPS 证书和准确主机名，要求 TLS 1.2 以上；域名使用内置白名单，禁止 HTTP 降级、跨域跳转和跳转到其他清单路径。不接受名字里仅包含“github”的仿冒站。CDN 连接也需要证书校验，但不会把 CDN 当成 GitHub 身份，下载内容仍独立验签。

- 登记为 active：校验当前 EXE 的 SHA-256、文件大小和版本有效期，通过后启动。
- 明确过期、吊销，或签名清单中的 EXE 哈希/大小不匹配：提示“请前往测试群组中获取最新版本。”，退出后移除当前 EXE。
- 网络失败、空仓库、无效签名、过旧清单、未登记构建：暂停启动，可重试，保留 EXE。
- 删除只针对发起校验的当前 EXE；不删除安装目录、模型、GLB、VRM、方案、配置、缓存、密钥或用户文件。

## 发布者操作

安装 `requirements.txt`，使用 Windows Python 运行 `publisher.py`。私钥保存在发布者本机 `%LOCALAPPDATA%\VertexViewerPublisher\manifest-signing-key.dpapi`，由当前 Windows 账户保护。私钥不会上传，也不能提交到本仓库；备份必须保留该 Windows 账户的解密能力。

新部署才运行 `python publisher.py init-key`。已部署客户端固定了公钥，不能随意重新生成密钥。

打包完成后登记最终文件：

```powershell
python publisher.py release --build '1.0+2026-12-02.selection-camera.1' --exe 'G:\path\VertexViewer.exe' --days 30
git diff -- policy/manifest-readable.json
git add policy/manifest.json policy/manifest-readable.json
git commit -m 'Register tested build'
git push origin main
```

吊销单个已登记构建：`python publisher.py revoke --build '完整版本号'`，检查并提交两个清单文件。只有明确要停用其他构建时才在 release 时加 `--retire-others`。

清单自身有效 90 天。`python publisher.py refresh` 递增序号并续签清单，不延长构建的有效期。更新后同样需要提交推送。同一构建号不能更换 EXE，也不能重新激活已吊销构建；应使用新的构建号。仅镜像可达时，不会仅凭本机时间触发到期删除。

CDN 可能缓存旧清单；客户端优先直连 GitHub，已见过更高序号时拒绝回退。

## 边界

这是 GitHub 静态发布清单，不是动态授权服务器，不提供设备封禁或设备指纹上传。GitHub 直连响应的 HTTPS Date 辅助时间校验；仅镜像可达时使用本地时间和此前记录的时间下限。静态清单无法保证抵抗客户端补丁、重装后的时钟回拨或有效期内的镜像重放。旧版未内置校验的 EXE 不受这份清单控制。

仓库中没有软件 EXE、游戏资产、AES 密钥或签名私钥。
