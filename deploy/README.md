# 稳定运行与公网访问方案

当前 `tunnelmole` / Quick Tunnel 地址只适合临时演示，重启后可能变化。既然电脑可以持续开机，推荐把应用做成 Windows 开机后台服务，并使用固定域名隧道。

## 先选方案

| 方案 | 适合 | 稳定性 | 成本 | 公网 |
|---|---|---|---|---|
| Cloudflare Named Tunnel + 自有域名 | 希望给别人一个固定网址 | 高 | 域名费用，隧道本身免费 | 是 |
| Tailscale Serve / Funnel | 主要自己多设备访问 | 高 | 免费或低 | Serve 为私有，Funnel 可公开 |
| 云服务器部署 | 不依赖家用电脑 | 最高 | 月租服务器 + 域名 | 是 |
| Quick Tunnel / tunnelmole | 临时验收 | 低 | 免费 | 临时 |

**推荐：有域名就用 Cloudflare Named Tunnel；暂时没有域名，先用 Tailscale Serve。**

## 一、准备应用后台运行

以管理员身份打开 PowerShell：

```powershell
cd "<你的产品目录>"
Set-ExecutionPolicy -Scope Process Bypass
.\deploy\install_local_runtime.ps1
```

脚本会创建：

- PM2 守护的后台进程。
- 登录 Windows 后自动恢复的启动项。
- 应用只监听 `127.0.0.1:8787`，不直接暴露到局域网。
- 进程异常退出后自动重启。
- 日志写入 `logs/`。

验证：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\health_check.ps1
```

## 二、方案 A：Cloudflare 固定域名

### 1. 准备

- 拥有一个域名。
- 将域名托管到 Cloudflare。
- 安装 cloudflared：

```powershell
winget install --id Cloudflare.cloudflared -e
```

### 2. 在 Cloudflare 创建命名隧道

1. 登录 Cloudflare Zero Trust。
2. 进入 `Networks → Tunnels`。
3. 创建 Tunnel，选择 Windows。
4. 复制官方给出的 Windows 安装命令。
5. 以管理员 PowerShell 执行类似：

```powershell
cloudflared service install <你的隧道Token>
```

不要把自己的 Tunnel Token 发到聊天、代码仓库或截图中。

### 3. 配置 Public Hostname

在 Tunnel 的 Public Hostname 中添加：

| 字段 | 值 |
|---|---|
| Subdomain | `app` |
| Domain | 你的域名 |
| Service Type | `HTTP` |
| URL | `127.0.0.1:8787` |

最终地址类似：

```text
https://app.your-domain.com
```

Cloudflare 会自动提供 HTTPS。确认通过后再停掉临时 tunnelmole。

### 4. 故障恢复

```powershell
Get-Service cloudflared
pm2 status
pm2 restart ai-pm-growth
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\health_check.ps1
```

## 三、方案 B：Tailscale

适合自己手机、平板和电脑跨网络访问，不需要域名。

```powershell
winget install --id Tailscale.Tailscale -e
```

登录 Tailscale 后：

```powershell
tailscale up
tailscale serve --bg 8787
tailscale serve status
```

会得到一个固定的 `*.ts.net` 私有 HTTPS 地址。其他设备安装 Tailscale 并登录同一账号后即可访问。

如果确实需要公开给任何人，且 Tailscale 管理后台已开启 Funnel：

```powershell
tailscale funnel --bg 8787
tailscale funnel status
```

停止公开：

```powershell
tailscale funnel --https=443 off
```

Tailscale 在部分中国大陆网络下可能受限。若连接不稳定，改用 Cloudflare Named Tunnel 或其他固定公网代理。

## 四、每日备份

```powershell
cd "<你的产品目录>"
python .\deploy\backup_database.py
```

备份写入 `backups/`。建议再同步到移动硬盘或受控云存储。

注意：

- `data/.model_encryption_key` 丢失后，用户保存的模型密钥无法解密，但账号和业务数据不受影响。
- 可将该文件单独备份到密码管理器或受控保险库，不要与公开仓库一起上传。
- 不要只备份数据库而不测试恢复。

## 五、上线前检查

- [ ] 应用由后台任务运行，不依赖当前终端。
- [ ] `http://127.0.0.1:8787/api/health` 返回 200。
- [ ] 固定域名使用 HTTPS。
- [ ] 关闭临时隧道后固定地址仍可访问。
- [ ] 手机蜂窝网络可访问。
- [ ] 模型密钥不在页面、日志和源码中。
- [ ] 数据库每天有备份。
- [ ] 已做一次恢复演练。
- [ ] 用户数据目录和密钥目录只有必要账户可读。
