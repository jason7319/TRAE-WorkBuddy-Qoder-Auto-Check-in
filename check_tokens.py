#!/usr/bin/env python3
"""检查 WorkBuddy / TRAE token 到期情况，临近过期时创建或更新 GitHub Issue 提醒。

由 .github/workflows/token-expiry-check.yml 每天定时调用。
token 只从环境变量读取，不打印、不落盘。
"""
import base64
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

WARN_DAYS = int(os.environ.get("WARN_DAYS", "5"))
REPO = os.environ.get("GITHUB_REPOSITORY", "jason7319/TRAE-WorkBuddy-Qoder-Auto-Check-in")
GH_TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
ISSUE_TITLE = "Token 到期提醒（自动签到）"

import re


def build_tokens():
    """动态发现所有 WORKBUDDY_ACCESS_TOKEN[,_N] 账号 + TRAE_JWT。"""
    tokens = []
    pat = re.compile(r"^WORKBUDDY_ACCESS_TOKEN(?:_(\d+))?$")
    wb = []
    for k in os.environ:
        m = pat.match(k)
        if m and (os.environ.get(k, "") or "").strip():
            wb.append((int(m.group(1) or "1"), k))
    wb.sort()
    for idx, name in wb:
        tokens.append((name, "WorkBuddy" if idx == 1 else f"WorkBuddy-{idx}"))
    tokens.append(("TRAE_JWT", "TRAE"))
    return tokens


TOKENS = build_tokens()


def log(msg):
    print(msg, flush=True)


def jwt_exp(token):
    """返回 JWT 的 exp 时间戳；失败返回 None。"""
    try:
        part = token.split(".")[1]
        part += "=" * (-len(part) % 4)
        payload = json.loads(base64.urlsafe_b64decode(part))
        return payload.get("exp")
    except Exception:
        return None


def gh_api(path, method="GET", data=None):
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        data=json.dumps(data).encode() if data is not None else None,
        method=method,
        headers={
            "Authorization": f"Bearer {GH_TOKEN}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "token-expiry-check",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, json.loads(r.read().decode() or "{}")


def main():
    now = datetime.now(timezone.utc).timestamp()
    statuses = []  # (name, state, detail)
    alerts = []

    for env_name, label in TOKENS:
        token = os.environ.get(env_name, "").strip()
        if not token:
            statuses.append((label, "MISSING", "Secret 未设置"))
            alerts.append(f"- **{label}**：Secret `{env_name}` 未设置，签到无法运行")
            continue
        exp = jwt_exp(token)
        if exp is None:
            statuses.append((label, "INVALID", "无法解析到期时间"))
            alerts.append(f"- **{label}**：token 无法解析，请检查 Secret `{env_name}`")
            continue
        days = (exp - now) / 86400
        exp_str = datetime.fromtimestamp(exp, timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")
        if days < 0:
            statuses.append((label, "EXPIRED", f"已过期 {abs(days):.1f} 天 ({exp_str})"))
            alerts.append(f"- **{label}**：已过期（{exp_str}），签到会失败，请立即更新 `{env_name}`")
        elif days <= WARN_DAYS:
            statuses.append((label, "EXPIRING", f"剩余 {days:.1f} 天 ({exp_str})"))
            alerts.append(f"- **{label}**：将在 {days:.1f} 天后过期（{exp_str}），请尽快更新 `{env_name}`")
        else:
            statuses.append((label, "OK", f"剩余 {days:.1f} 天 ({exp_str})"))

    log("=== Token 到期检查 ===")
    for label, state, detail in statuses:
        log(f"[{state:9}] {label:10} {detail}")

    if not alerts:
        log(f"所有 token 正常（阈值 {WARN_DAYS} 天），无需提醒。")
        # 若有此前打开的提醒 Issue，自动关闭
        try:
            _, issues = gh_api(f"/repos/{REPO}/issues?state=open&per_page=100")
            for it in issues:
                if it.get("title") == ISSUE_TITLE and "pull_request" not in it:
                    gh_api(f"/repos/{REPO}/issues/{it['number']}",
                           method="PATCH", data={"state": "closed", "body": "所有 token 已恢复正常，自动关闭。"})
                    log(f"已自动关闭提醒 Issue #{it['number']}")
        except Exception as e:
            log(f"关闭旧 Issue 失败（非致命）：{e}")
        return

    body = (
        "## 自动签到 Token 到期提醒\n\n"
        f"检查时间：{datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')}　"
        f"提醒阈值：{WARN_DAYS} 天\n\n"
        "以下 token 需要更新：\n\n" + "\n".join(alerts) + "\n\n"
        "---\n"
        "**更新方法**：Windows 下需重新提取 token 并写入仓库 Secrets。\n"
        "- WorkBuddy：带 `--remote-debugging-port=9222` 重启客户端，"
        "运行 `node tools/extract_workbuddy_token_cdp.js` 取 token，"
        "更新 Secret `WORKBUDDY_ACCESS_TOKEN`\n"
        "- TRAE：运行 `python tools/decrypt_trae_token.py --storage \"%APPDATA%\\Trae CN\\User\\globalStorage\\storage.json\" --stdout` 取 token，"
        "更新 Secret `TRAE_JWT`\n\n"
        "更新完成后，此 Issue 会在下次检查时自动关闭。\n\n"
        "> 本 Issue 由 `token-expiry-check` workflow 自动创建/更新，请勿手动修改标题。"
    )

    try:
        _, issues = gh_api(f"/repos/{REPO}/issues?state=open&per_page=100")
        existing = next((it for it in issues
                         if it.get("title") == ISSUE_TITLE and "pull_request" not in it), None)
        if existing:
            gh_api(f"/repos/{REPO}/issues/{existing['number']}",
                   method="PATCH", data={"body": body})
            log(f"已更新提醒 Issue #{existing['number']}")
        else:
            status, created = gh_api(f"/repos/{REPO}/issues", method="POST",
                                     data={"title": ISSUE_TITLE, "body": body})
            log(f"已创建提醒 Issue #{created.get('number')} (HTTP {status})")
    except Exception as e:
        log(f"创建/更新 Issue 失败：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
