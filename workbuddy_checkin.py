#!/usr/bin/env python3
"""WorkBuddy 每日签到（云端版，支持多账号）。token 从环境变量读取，不落盘。

凭证约定（credentials / GitHub Secrets）：
  账号1: WORKBUDDY_ACCESS_TOKEN  / WORKBUDDY_UID
  账号2: WORKBUDDY_ACCESS_TOKEN_2 / WORKBUDDY_UID_2
  账号N: WORKBUDDY_ACCESS_TOKEN_N / WORKBUDDY_UID_N
脚本自动发现所有 WORKBUDDY_ACCESS_TOKEN* 变量并逐个签到，单个账号失败不影响其它账号。
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime

API_BASE = "https://www.codebuddy.cn"
CHECKIN_URL = f"{API_BASE}/v2/billing/meter/daily-checkin"
STATUS_URL = f"{API_BASE}/v2/billing/meter/checkin-status"


def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def post(url, headers):
    req = urllib.request.Request(url, data=b"{}", method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        log(f"HTTP {e.code}: {body[:300]}")
        try:
            return json.loads(body)
        except Exception:
            return None
    except Exception as e:
        log(f"请求失败: {e}")
        return None


def discover_accounts():
    """发现所有 WORKBUDDY_ACCESS_TOKEN[,_N] 账号，返回 [(label, token, uid), ...]。"""
    pat = re.compile(r"^WORKBUDDY_ACCESS_TOKEN(?:_(\d+))?$")
    found = []
    for k, v in os.environ.items():
        m = pat.match(k)
        if not m:
            continue
        tok = (v or "").strip()
        if not tok:
            continue
        suffix = m.group(1) or "1"
        uid_key = "WORKBUDDY_UID" if suffix == "1" else f"WORKBUDDY_UID_{suffix}"
        uid = (os.environ.get(uid_key, "") or "").strip()
        label = f"账号{suffix}"
        if uid:
            label += f"({uid[:8]})"
        found.append((int(suffix), label, tok, uid))
    found.sort(key=lambda x: x[0])
    return [(label, tok, uid) for _, label, tok, uid in found]


def checkin_one(label, token, uid):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "WorkBuddy-Checkin/1.0",
        "X-Domain": "www.codebuddy.cn",
    }
    if uid:
        headers["X-User-Id"] = uid

    # checkin-status 的 today_checked_in 实测不可靠，以 daily-checkin 返回码为准：
    # 0=签到成功，10001=今天已签。
    r = post(CHECKIN_URL, headers)
    if r is None:
        log(f"[{label}] [x] 签到请求失败")
        return False
    code = r.get("code")
    msg = r.get("msg", "")
    if code == 0:
        log(f"[{label}] 签到成功: {json.dumps(r.get('data') or {}, ensure_ascii=False)[:300]}")
    elif code == 10001:
        log(f"[{label}] 今天已签到: {msg}")
    else:
        log(f"[{label}] [x] 签到失败 code={code} msg={msg}")
        return False

    st = post(STATUS_URL, headers)
    if st and st.get("code") == 0:
        d = st.get("data") or {}
        log(f"[{label}] 账户状态: 连续{d.get('streak_days')}天 本周{d.get('week_checkin_days')}天")
    return True


def main():
    accounts = discover_accounts()
    if not accounts:
        log("[x] 未找到任何 WORKBUDDY_ACCESS_TOKEN")
        sys.exit(1)
    log(f"共发现 {len(accounts)} 个 WorkBuddy 账号")
    failed = 0
    for label, token, uid in accounts:
        try:
            if not checkin_one(label, token, uid):
                failed += 1
        except Exception as e:
            log(f"[{label}] [x] 异常: {e}")
            failed += 1
    if failed:
        log(f"[x] {failed}/{len(accounts)} 个账号签到失败")
        sys.exit(1)
    log(f"全部 {len(accounts)} 个账号完成")


if __name__ == "__main__":
    main()
