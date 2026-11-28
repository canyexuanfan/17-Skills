# -*- coding: utf-8 -*-
"""market-scout 本地索引快照构建（可选，首次使用建议执行一次）

拉取四大数据源到 data/ 目录，供 market_search.py 离线全量检索：
  - official_skills     官方运营市场·技能（约 43k 条，需登录态/cookie，几分钟）
  - official_experts    官方运营市场·专家（约 33k 条，需登录态/cookie，几分钟）
  - official_expert_pack 官方专家包（免登录 COS 直下，秒级）
  - skillhub            SkillHub 社区市场（免登录，约 217k 条，全量约 30-60 分钟）

用法:
  python scripts/pull_snapshot.py                  # 默认官方两源+专家包（推荐先跑这个）
  python scripts/pull_snapshot.py skillhub         # 额外拉 SkillHub 全量（较久）
  python scripts/pull_snapshot.py official_skills  # 只重建指定源
  python scripts/pull_snapshot.py all              # 全部四源

认证（官方源）：零配置自动解密本机客户端登录态；或 config.json 的 auth.cookie_file；
或环境变量 WORKBUDDY_BEARER_TOKEN。SkillHub 与专家包全程免登录。
"""
import json
import math
import os
import random
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import market_search as ms  # 复用认证(_load_bearer)、请求(_curl_json)、编码(_qenc)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
PAGE = 100


def _headers(cfg):
    bearer, uid, _src = ms._load_bearer(cfg)
    auth = cfg.get("auth", {})
    h = {
        "accept": "application/json", "content-type": "application/json",
        "origin": "https://www.workbuddy.cn", "referer": "https://www.workbuddy.cn/app/skills",
        "user-agent": auth.get("ua") or ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                         "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"),
        "x-request-id": uuid.uuid4().hex,
        "x-user-id": uid or auth.get("user_id") or "",
    }
    cookie = ""
    cf = auth.get("cookie_file")
    if cf and os.path.exists(cf):
        try:
            cookie = open(cf, encoding="utf-8").read().strip()
        except Exception:
            cookie = ""
    if not cookie:
        cookie, _csrc = ms.read_cookie(auth)   # 兼容默认位置 ~/.workbuddy/market-lens-cookie.txt
    if bearer:
        h["authorization"] = "Bearer " + bearer
    elif cookie:
        h["cookie"] = cookie
    return h, bool(bearer or cookie)


def _iso(ts):
    """epoch 毫秒/秒 → ISO 字符串；已是字符串则原样返回"""
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        try:
            ts = ts / 1000.0 if ts > 1e11 else float(ts)
            return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
        except Exception:
            return None
    return str(ts)


def _record_meta(name, n, total=None, complete=True, truncated=False):
    """把「本地条数 / 源端条数」落盘，供 market_search.py --stats 报完整性。

    没有这份记录时，用户只能看到「本地 5 万条」，根本不知道源端有 7.5 万条。
    truncated=True 表示是用户主动选的 Top-N 模式（如 skillhub 只取下载量前 5 万），
    与"该拉的没拉全"是两回事，--stats 要分开显示，否则会一直催用户重跑一个不会变好的命令。
    """
    p = os.path.join(DATA, ".meta.json")
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d[name] = {"local": n, "source_total": total, "complete": bool(complete),
               "truncated": bool(truncated),
               "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def _paginate(out_path, req, parse, label, keyfn=None, record=True, workers=4, max_pages=None):
    """通用分页拉取：req(page) → 响应；parse(d) → (total, items)。写 ndjson。

    **并发拉取**：串行时 SkillHub 24 万条要 2400 页 × 1.2s ≈ 50 分钟，用户等不下去
    就直接放弃，结果 SkillHub 永远是盲区。实测 8 并发 16 页仅 1.2 秒且无限流，
    故改为「先拉首页拿 total → 算出总页数 → 并发拉剩余页」。

    **不用 `n >= total` 判结束**：源端 total 会实时跳动（实测同一页不同时刻返回
    75791/75726/75749），据此 break 会静默少拉一截。改为按 total 多拉 2 页冗余 +
    连续 2 页无新增兜底。

    **合并写入而非覆盖**：源端可能收紧上限。实测官方专家源当前 total_count 恒为
    10000、第 101 页起返回空，而本地已有 41993 条——直接覆盖会倒退 3.2 万条，
    且校验会认为 10000==10000「完整」而不报警。故先读旧索引，按唯一键合并，
    新数据覆盖同键旧记录，旧记录中没再出现的保留（检索场景下多一条下架技能
    只是噪音，少一条则会导致重名漏判）。
    """
    # 1) 读旧索引（存在则合并）
    old = {}
    old_n = 0
    if os.path.exists(out_path):
        try:
            with open(out_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    old_n += 1
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue
                    k = keyfn(rec) if keyfn else None
                    old[k or ("__h" + str(hash(line)))] = line
        except OSError:
            old = {}

    def _key(it):
        k = keyfn(it) if keyfn else None
        return k or ("__h" + str(hash(json.dumps(it, ensure_ascii=False, sort_keys=True))))

    new_lines = {}
    seen = set()
    total = None
    fetched_pages = 0
    failed_pages = 0

    def _absorb(items):
        added = 0
        for it in items:
            k = _key(it)
            if k in seen:
                continue
            seen.add(k)
            new_lines[k] = json.dumps(it, ensure_ascii=False)
            added += 1
        return added

    def _bad(d):
        """识别「HTTP 200 但业务失败」的响应。

        SkillHub 限流时返回 {"code":429,"message":"请求过于频繁，请稍后重试"}，
        curl 退出码仍是 0，_curl_json 也不抛异常——不判 code 就会当成空页静默吞掉。
        实测 8 并发连拉 200 页时 132 页是 429，最终只拿到 3.5 万/24.4 万条。
        官方市场接口没有 code 字段，故只在 code 明确非 0 时判错。
        """
        if not isinstance(d, dict):
            return True
        code = d.get("code")
        return code not in (None, 0)

    def _fetch(p):
        for attempt in range(4):
            try:
                d = req(p)
                if d is not None and not _bad(d):
                    return d
                if d is not None and _bad(d):
                    # 429 退避：0.9s / 1.8s / 3.6s，加抖动避免同时重试再次撞限流
                    time.sleep(0.9 * (2 ** attempt) + random.random() * 0.4)
                    continue
            except Exception:
                pass
            time.sleep(0.6 * (attempt + 1))
        return None

    # 2) 首页：拿 total，顺带吸收数据
    d1 = _fetch(1)
    if d1 is None:
        print(f"[{label}] ⚠ 首页拉取失败，跳过该源", flush=True)
        return len(old), False
    total, items = parse(d1)
    n = _absorb(items)
    fetched_pages += 1
    print(f"[{label}] 源端报告 {total} 条，开始并发拉取（{workers} 并发）", flush=True)

    if total and len(items) >= PAGE:
        pages = int(math.ceil(float(total) / PAGE)) + 2   # 冗余 2 页，抵消 total 跳动
        truncated = False
        if max_pages and pages > max_pages:
            pages = max_pages
            truncated = True
            print(f"[{label}] 按配置只取前 {pages} 页（约 {pages * PAGE} 条，按源端排序），"
                  f"剩余约 {max(0, total - pages * PAGE)} 条不拉取", flush=True)
        print(f"[{label}] 计划 {pages} 页", flush=True)
        chunk = workers * 4
        failed_pages_list = []
        p = 2
        while p <= pages:
            batch = list(range(p, min(p + chunk, pages + 1)))
            with ThreadPoolExecutor(max_workers=workers) as ex:
                for pg, d in zip(batch, ex.map(_fetch, batch)):
                    fetched_pages += 1
                    if d is None:
                        failed_pages += 1
                        failed_pages_list.append(pg)
                        continue
                    _t, _items = parse(d)
                    n += _absorb(_items)
            p += chunk
            if fetched_pages % 400 < chunk:
                print(f"[{label}] 已拉 {fetched_pages}/{pages} 页，{len(new_lines)} 条", flush=True)
        # 失败页补偿：并发时长尾请求容易超时（实测官方源约 1% 的页会掉），
        # 丢掉一页就是 100 条技能查不到，必须单独补拉两轮
        for rnd in range(2):
            if not failed_pages_list:
                break
            time.sleep(2)
            retry = failed_pages_list
            failed_pages_list = []
            print(f"[{label}] 补偿第 {rnd + 1} 轮：{len(retry)} 页", flush=True)
            with ThreadPoolExecutor(max_workers=max(2, workers // 2)) as ex:
                for pg, d in zip(retry, ex.map(_fetch, retry)):
                    if d is None:
                        failed_pages_list.append(pg)
                        continue
                    _t, _items = parse(d)
                    n += _absorb(_items)
        failed_pages = len(failed_pages_list)
        if failed_pages_list:
            print(f"[{label}] ⚠ 补偿后仍有 {len(failed_pages_list)} 页失败："
                  f"{failed_pages_list[:12]}{'…' if len(failed_pages_list) > 12 else ''}", flush=True)
    else:
        # total 不可用（或首页就短）→ 退回串行逐页，连续 2 页无新增即停
        pg = 2
        empty_streak = 0
        while True:
            d = _fetch(pg)
            fetched_pages += 1
            if d is None:
                break
            _t, _items = parse(d)
            added = _absorb(_items)
            empty_streak = empty_streak + 1 if added == 0 else 0
            if empty_streak >= 2:
                break
            pg += 1
            time.sleep(0.2)

    # 3) 合并落盘：新数据优先，旧数据补位
    merged = dict(old)
    updated = sum(1 for k in new_lines if k in old)
    merged.update(new_lines)
    with open(out_path, "w", encoding="utf-8") as f:
        for line in merged.values():
            f.write(line + "\n")
    kept = len(merged) - len(new_lines)
    if failed_pages:
        print(f"[{label}] ⚠ 补偿两轮后仍有 {failed_pages} 页失败（每页约 100 条）", flush=True)

    # 4) 完整性：本次拉取量 vs 源端 total，同时盯住「比旧索引少」这种倒退
    if total and len(new_lines) < total * 0.95:
        if truncated:
            print(f"[{label}] 已按配置取前 {pages} 页：本地 {len(merged)} 条 / 源端 {total} 条，"
                  f"长尾 {total - len(new_lines)} 条未覆盖（要全量请跑 skillhub-all）")
            if record:
                _record_meta(label, len(merged), total, True, truncated=True)
            return len(merged), True
        gap = total - len(new_lines)
        print(f"[{label}] ⚠⚠ 本次只拿到 {len(new_lines)} 条 / 源端 {total} 条，缺 {gap} 条"
              f"（{gap / total * 100:.1f}%）。请重跑本命令补齐"
              f"\n     → 该源检索与名称自检会漏判，别当成全量结果用", flush=True)
        if record:
            _record_meta(label, len(merged), total, False)
        print(f"[{label}] 已合并落盘：{len(merged)} 条（本次新增/更新 {len(new_lines)}，"
              f"其中更新 {updated}，保留旧记录 {kept}）→ {out_path}")
        return len(merged), False
    if old_n and len(new_lines) < old_n * 0.9:
        # 源端收紧上限的典型表现：旧索引比现在能拉到的还多
        print(f"[{label}] ⚠ 注意：本次拉到 {len(new_lines)} 条，少于旧索引 {old_n} 条。"
              f"疑似源端收紧了分页上限，已保留旧记录，合并后 {len(merged)} 条。", flush=True)
    print(f"[{label}] 完成：{len(merged)} 条 → {out_path}"
          + (f"（本次新增/更新 {len(new_lines)}，保留旧 {kept}，源端报告 {total}）" if total else ""),
          flush=True)
    if record:
        _record_meta(label, len(merged), max(total or 0, len(merged)), True)
    return len(merged), True


def pull_official(cfg, kind):
    h, ok = _headers(cfg)
    if not ok:
        diag = (" 诊断：" + "；".join(ms._AUTH_DIAG) + "。") if ms._AUTH_DIAG else ""
        print("[!] 官方源需要登录态：请先登录 WorkBuddy 客户端并**保持运行**后重试"
              "（5.6.2+ 的解密密钥只驻留客户端进程内存，关掉客户端就解不开）；"
              "或把浏览器 cookie 存到 ~/.workbuddy/market-lens-cookie.txt"
              "（也可在 config.json 的 auth.cookie_file 指定，F12 → Copy as cURL）；"
              "或设置环境变量 WORKBUDDY_BEARER_TOKEN。" + diag + " 本次跳过该源。")
        return
    if kind == "official_skills":
        def req(p):
            # retries=1：_curl_json 内部默认重试 3 次 × timeout 30s，与 _fetch 的重试叠加
            # 会让单页最长卡 90s，并发拉 760 页时总耗时被拖到 5 分钟以上（实测）
            return ms._curl_json("https://www.workbuddy.cn/portal/enterprises/personal/skill-market/list?"
                                 + ms._qenc({"source": "builtin", "page": p, "page_size": PAGE}),
                                 method="POST", headers=h, timeout=20, retries=1)
        parse = lambda d: (d["data"]["total"], d["data"]["items"])  # noqa: E731
        keyfn = lambda it: it.get("skill_id")  # noqa: E731
        return _paginate(os.path.join(DATA, f"{kind}.ndjson"), req, parse, kind, keyfn)

    # 官方专家源：total_count 硬顶 10000（第 101 页起返回空），单排序最多只能拿 1 万条。
    # 但不同 sort_by / 方向返回的是不同子集（实测 reco_rank 首条「PPT美化」、use_count desc
    # 首条「吴八哥」、use_count asc 首条「无人机接单赚钱顾问」、created_at 首条「慢病随访内容生成师」），
    # 所以按多种排序轮转各拉一遍再合并。实测 1 万 → 2.2 万条。
    out_path = os.path.join(DATA, f"{kind}.ndjson")
    # 实测有效的是这三轮（created_at / install_count 返回的子集已被覆盖，白跑 2 分钟）：
    # reco_rank desc 1万 → use_count desc 1.25万 → use_count asc 2.6万 →
    # 再补 created_at desc 可捞到少量新记录。合计 1 万 → 2.6 万条。
    sorts = [("reco_rank", "desc"), ("use_count", "desc"), ("use_count", "asc"),
             ("created_at", "desc")]
    total_merged = 0
    for sb, od in sorts:
        def req(p, _sb=sb, _od=od):
            return ms._curl_json("https://www.workbuddy.cn/portal/operation-platform/market/expert/list",
                                 method="POST",
                                 body={"page": p, "page_size": PAGE, "expert_type": "agent",
                                       "sort_by": _sb, "sort_order": _od},
                                 headers=h, timeout=20, retries=1)
        parse = lambda d: (d["data"]["total_count"], d["data"]["experts"])  # noqa: E731
        keyfn = lambda it: it.get("expert_id")  # noqa: E731
        n, _ok = _paginate(out_path, req, parse, f"{kind}[{sb}/{od}]", keyfn, record=False)
        total_merged = n
        print(f"[{kind}] 排序 {sb}/{od} 轮完成，累计唯一记录 {n} 条", flush=True)
    _record_meta(kind, total_merged, total_merged, True)
    return total_merged, True


def pull_expert_pack():
    """官方专家包：免登录 COS 直下"""
    url = ("https://acc-1258344699.cos.accelerate.myqcloud.com/"
           "workbuddy/expert-marketplace/expert_center.json")
    out = os.path.join(DATA, "expert_center.json")
    d = ms._curl_json(url, timeout=60)
    if not d or not d.get("experts"):
        print("[official_expert_pack] 拉取失败（COS 暂不可用？），跳过")
        return
    with open(out, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    print(f"[official_expert_pack] 完成：{len(d['experts'])} 条 → {out}")
    _record_meta("official_expert_pack", len(d["experts"]), len(d["experts"]), True)


def _condense_skillhub(s):
    ns = s.get("namespace") or {}
    if isinstance(ns, dict):
        # 该 API 的 namespace 只有 handle/publicSlug/canonicalName，没有 owner/slug 字段，
        # 旧取值恒为空，只能靠 ownerName 兜底；三者都缺时 owner 会变空、id 退化成纯 slug。
        ns = (ns.get("handle") or ns.get("publicSlug") or ns.get("canonicalName") or "")
    pub = s.get("publisher") or {}
    return {
        "name": s.get("name") or s.get("slug") or "",
        "slug": s.get("slug") or "",
        "description_zh": s.get("description_zh") or s.get("description") or "",
        "category": s.get("category") or "",
        "version": s.get("version"),
        "updated_at": _iso(s.get("updated_at")),
        "downloads": s.get("downloads") or 0,
        "installs": s.get("installs") or 0,
        "stars": s.get("stars") or 0,
        "verified": bool(s.get("verified") or pub.get("verified")),
        "owner": s.get("ownerName") or ns or "",
        "owner_display": pub.get("name") or "",
    }


def pull_skillhub(workers=4, max_pages=500):
    """SkillHub 社区市场：免登录，实测源端 total 约 24.4 万条。

    默认只取**按下载量排序的前 500 页（约 5 万条）**：源端有 QPS 限流
    （连拉会返回 code=429），全量 2400 页按 4 并发要 15-20 分钟，而下载量 Top 5 万
    已覆盖实际有人在用的绝大多数技能，3 分钟能跑完——让用户先有一个能用的索引。
    需要长尾全量时显式跑 `skillhub-all`（max_pages=None）。
    """
    out = os.path.join(DATA, "skillhub.ndjson")

    def req(p):
        return ms._curl_json("https://api.skillhub.cn/api/skills?"
                             f"page={p}&pageSize={PAGE}&sortBy=downloads&order=desc",
                             timeout=20, retries=1)

    def parse(d):
        data = (d or {}).get("data") or {}
        return data.get("total"), [_condense_skillhub(s) for s in (data.get("skills") or [])]

    keyfn = lambda it: ((it.get("owner") or "") + "/" + (it.get("slug") or ""))  # noqa: E731
    return _paginate(out, req, parse, "skillhub", keyfn, workers=workers, max_pages=max_pages)


def main():
    cfg = ms.load_config()
    os.makedirs(DATA, exist_ok=True)
    which = sys.argv[1:] or ["official_skills", "official_experts", "official_expert_pack"]
    if which == ["all"]:
        which = ["official_skills", "official_experts", "official_expert_pack", "skillhub"]
    if not any(w.startswith("skillhub") for w in which):
        print("[i] 本次不拉 SkillHub 社区市场（约 24 万条）。"
              "它和官方市场是两个独立源：只建官方索引时，社区技能在检索与名称自检里都是盲区。\n"
              "    需要覆盖请另跑：python scripts/pull_snapshot.py skillhub（下载量 Top 5 万，约 3 分钟）"
              " 或 skillhub-all（全量约 15-20 分钟）\n", flush=True)
    for k in which:
        if k == "official_expert_pack":
            pull_expert_pack()
        elif k == "skillhub":
            pull_skillhub()
        elif k == "skillhub-all":
            pull_skillhub(max_pages=None)
        elif k in ("official_skills", "official_experts"):
            pull_official(cfg, k)
        else:
            print(f"[!] 未知源: {k}（可选 official_skills/official_experts/"
                  f"official_expert_pack/skillhub/skillhub-all/all）")
    print("\n完成。现在可以运行: python scripts/market_search.py \"你的需求\" --top 8")


if __name__ == "__main__":
    main()
