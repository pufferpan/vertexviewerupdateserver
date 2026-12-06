# 发布校验清单

2026-12-05 按发布者指示轮换签名密钥，并吊销已识别的旧构建。`signing-public-key.txt` 是新客户端使用的公钥；旧公钥不能验证新签名。新清单沿用并递增既有序号，不能从 1 重新开始。关闭了启动校验或没有校验模块的旧客户端不受远端状态控制。旧公钥验签失败只会暂停校验，不会授权删除 EXE。

从 `1.0+2026-12-05.content-launcher.4` 起重新启用启动联网校验，每次启动须读取签名清单并核对最终 EXE 的大小和 SHA-256。当前放行 `1.0+2026-12-06.batch-export-click.1`，此前构建均登记为吊销。

非洲之心检视修复按发布者要求分两阶段发布：先登记新包并保留 `.4` 放行；在新包完成原生挂点、动画和两次真实联网启动验证后，再吊销 `.4`。对应清单序号分别为 7、8，不能在新包验证完成前提前吊销旧包。

批量导出点击修复同样先登记新版并保留 `africa-inspect.1`，在单击导出、取消重试、勾选过滤、停止队列及两次真实联网启动验证通过后才吊销旧版。对应清单序号分别为 9、10。

发布新版时，`publisher.py release` **保留其他已登记构建的授权**。只有发布者明确要求吊销旧版时，才能使用 `--retire-others` 或 `revoke`。2026-12-03 修复版按发布者要求暂时禁用启动联网校验；不要因此修改现有版本的有效状态。

1. 先完成 EXE 打包和测试，使用新的、唯一的构建号。
2. 运行 `python publisher.py release --build <完整构建号> --exe <最终EXE路径> --days 30`。
3. 检查新版哈希和文件大小与最终 EXE 一致，旧版授权状态保持不变；仅在明确要求吊销时检查吊销结果。
4. 一并提交并推送 `policy/manifest.json` 与 `policy/manifest-readable.json`。
5. 从 GitHub 重新读取签名清单，确认新版及保留的旧版仍通过；明确吊销的版本才应被拒绝。

推送后还应刷新两个备用来源的清单缓存，再逐个验签并核对序号。以下请求仅清理本仓库公开清单的 CDN 缓存，不删除仓库文件：

```powershell
curl.exe --fail --silent --show-error "https://purge.jsdelivr.net/gh/pufferpan/vertexviewerupdateserver@main/policy/manifest.json"
curl.exe --fail --silent --show-error -X PURGE "https://fastly.jsdelivr.net/gh/pufferpan/vertexviewerupdateserver@main/policy/manifest.json"
```

不能只凭刷新接口返回成功就宣布完成：还要重新读取 GitHub Raw、GitHub API、cdn.jsdelivr.net 和 fastly.jsdelivr.net，确认实际取得的是新清单。GitHub Raw 缓存也可能短暂延迟，等待同步后再完成发布验证。

仅修正旧版授权时，可以运行 `python publisher.py revoke --build <旧构建号>`，重新签名后同样提交两个清单文件。失败的发布不会修改已有清单；已吊销构建不能重新激活，相同构建号不能换用不同的 EXE。

用户重新启动时才检查新清单。已运行的程序没有心跳检查。未内置联网校验的更早版本不受此仓库控制。GitHub/CDN 的旧缓存仍可能短暂返回历史清单，应以客户端实际读取到的已验证清单序号为准。

发布者私钥只留在本机 DPAPI 文件中，不提交到仓库。仓库只保存签名后的公开清单。
