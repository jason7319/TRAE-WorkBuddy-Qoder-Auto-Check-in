# TRAE 与 WorkBuddy 自动签到

通过 GitHub Actions 每天为 TRAE 和 WorkBuddy 签到。

> 自 2026 年 12 月 16 日起，本项目停止支持 Qoder CN 签到和登录凭证同步。旧版用户请同步更新 Mac 上实际执行的脚本，停用相关外部定时任务，并移除不再使用的仓库密钥。

## 签到时间

| 产品 | 北京时间 | 说明 |
|------|---------|------|
| WorkBuddy | 10:13 | codebuddy.cn |
| TRAE | 10:23 | api.trae.cn |

如需下午补签，可按 [GUIDE.md](GUIDE.md) 第二章配置外部定时任务。

## 文件结构

```
├── trae_checkin.py              # TRAE 签到
├── workbuddy_checkin.py         # WorkBuddy 签到
├── tools/
│   ├── decrypt_trae_token.py            # TRAE token 解密（byteCrypto AES-128-CBC）
│   ├── decrypt_workbuddy_token.py       # WorkBuddy token 读取（明文 accessToken）
│   ├── sync_tokens.sh                   # 本地 token → Secrets 自动同步（macOS）
│   └── extract_workbuddy_token_cdp.js   # WorkBuddy CDP 兜底取值（需 Node 22+）
├── .github/workflows/
│   ├── trae_checkin.yml
│   └── workbuddy_checkin.yml
└── GUIDE.md
```

## 本地 token 同步

GitHub Actions 从仓库 Secrets 读取凭证。macOS 用户可运行以下脚本定期同步凭证。

```bash
./tools/sync_tokens.sh                  # 目标仓库从 git remote 推导
GH_REPO=owner/repo ./tools/sync_tokens.sh
```

凭证剩余有效期不足 2 天时，脚本会尝试在后台启动 WorkBuddy 或 Trae CN 刷新凭证。同步日志保存在 `token_sync.log`。配置每日定时同步的步骤见 [GUIDE.md](GUIDE.md) 第三章。

> WorkBuddy 5.9.2 起 `workbuddy-desktop.info` 中的 token 改为加密信封，脚本优先读取 `Tencent-Cloud.coding-copilot.info` 中的明文 token。

## Secrets

| 名称 | 说明 |
|------|------|
| `TRAE_JWT` | TRAE 登录 token（约 7 天有效期） |
| `TRAE_DEVICE_ID` | TRAE 设备指纹 ID |
| `WORKBUDDY_ACCESS_TOKEN` | WorkBuddy JWT（约 28 天有效期） |
| `WORKBUDDY_UID` | WorkBuddy 用户 ID |
