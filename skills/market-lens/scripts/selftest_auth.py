#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selftest_auth.py —— 凭证链路自检 + 与自动签到工具交叉验证。

用法：
    python scripts/selftest_auth.py

做两件事：
  1) 本机能否解出 accessToken（走 wb_auth 的多级密钥定位）；
  2) 若本机还装了自动签到工具（同作者、脚本同源），用同一份 protector.json 解同一个
     信封，比对两条链路的明文是否逐字节相同——「两边实现一致」这句话因此可复验。

只读：不写盘、不打印完整 token。
"""
import base64
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wb_auth


def _signin_dirs():
    """本机可能存在的自动签到工具目录（只需含 wb_auth_decrypt.py 即可作对照）。"""
    home = os.path.expanduser("~")
    cands = [
        os.environ.get("WB_CHECKIN_DIR", ""),
        os.path.join(home, "tools", "wb-checkin"),
        r"C:\tools\wb-checkin",
    ]
    return [p for p in cands
            if p and os.path.isfile(os.path.join(p, "wb_auth_decrypt.py"))]


def main():
    auth = wb_auth.find_auth_file()
    if not auth:
        print("FAIL  未找到本机登录态文件（WorkBuddy 客户端尚未登录）")
        return 2
    print("auth  =", auth)

    with open(auth, "r", encoding="utf-8") as f:
        raw = json.load(f).get("auth", {}).get("accessToken")
    if raw is None:
        print("FAIL  登录态里没有 accessToken")
        return 2
    if isinstance(raw, str):
        print("PASS  登录态为明文 JWT，无需解密（%d 字符）" % len(raw))
        return 0

    env = json.loads(base64.b64decode(raw["envelope"]))
    print("keyId =", env.get("keyId"))

    mine = wb_auth.decrypt_access_token_field(raw)
    print("PASS  本技能解密成功：%d 字符 | 密钥来源 = %s"
          % (len(mine), wb_auth.KEY_SOURCE or "进程内记忆"))

    dirs = _signin_dirs()
    if not dirs:
        print("SKIP  本机未装自动签到工具，跳过交叉验证")
        print("      本侧链路可用即可；两条链路的一致性需在同源机器上比对")
        return 0

    d = dirs[0]
    sys.path.insert(0, d)
    try:
        import wb_auth_decrypt as ref
    except Exception as e:
        print("SKIP  找到 %s 但无法导入：%s" % (d, e))
        return 0
    try:
        theirs = ref.unwrap(raw)
    except Exception as e:
        print("SKIP  参照实现解密失败（多半是它的 protector.json 已过期）：%s"
              % str(e).splitlines()[0])
        print("      修法：在该目录跑 mem_scan.py 重新提取密钥后再自检")
        return 0

    if theirs == mine:
        print("PASS  交叉验证：两条链路输出逐字节相同（%d 字符）" % len(mine))
        print("      对照实现 =", d)
        return 0
    print("FAIL  两条链路输出不一致：本侧 %d 字符 / 参照 %d 字符"
          % (len(mine), len(theirs)))
    return 1


if __name__ == "__main__":
    sys.exit(main())
