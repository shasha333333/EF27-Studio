# -*- coding: utf-8 -*-
r"""卡面队徽探针（只读，不改存档、不改容器）

目的：验证「卡面队徽由数据里的归属决定（俱乐部 vs 国家队），网关下发 national 标志」
      这条结论，并给出可复现证据。

做的事：
1. 从 data\gateway\pc-studio-auth.json 读网关地址与 token，确认 8086 在听；
2. 自动探测 hub 的 portraits 接口路径（hub.js 里是 <页面路径>/portraits）；
3. 从存档里挑卡（默认：2 张「俱乐部+国家队都有」、1 张「只有俱乐部」作对照）；
4. 打印每张卡的存档归属（initial_base_team_id / initial_base_national_team_id / _nation_id）
   与网关返回的 meta（重点看 national、card_type、agent）。

用法（游戏/网关跑起来之后执行）：
    python -B probe_emblem.py
    python -B probe_emblem.py --both 3 --control 0
    python -B probe_emblem.py --ids 89136409091415,88029649836770
    python -B probe_emblem.py --dump            # 打印完整 meta JSON
    python -B probe_emblem.py --paths /portraits,/hub/portraits   # 手指定接口路径

改完存档里的归属再跑一次，`national` 翻转就说明队徽跟着数据走。
"""
import argparse
import json
import os
import socket
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("EF27_ADD_CARD_ROOT") or HERE.parent.parent)
DB = Path(os.environ.get("EF27_ADD_CARD_DB") or (ROOT / "data" / "gateway" / "my-team.sqlite3"))
AUTH = Path(os.environ.get("EF27_ADD_CARD_AUTH") or (ROOT / "data" / "gateway" / "pc-studio-auth.json"))
TIMEOUT = 6.0


def die(msg):
    print("× %s" % msg)
    sys.exit(2)


def connect_db():
    """优先普通只读；打不开（比如目录被占用、WAL 需要 -shm）就退到 immutable 纯读。"""
    uri = "file:%s?mode=ro" % str(DB).replace(chr(92), "/")
    try:
        return sqlite3.connect(uri, uri=True, timeout=5)
    except sqlite3.OperationalError:
        return sqlite3.connect(uri + "&immutable=1", uri=True, timeout=5)


def card_rows(con):
    """卡号 -> (俱乐部 id, 国家队 id, _nation_id)，取 managed_cards 模板与已拥有实例的并集。"""
    rows = {}
    for cid, pay in con.execute("select card_id, payload from managed_cards"):
        try:
            p = json.loads(pay or "{}")
        except ValueError:
            continue
        rows[str(cid)] = (p.get("initial_base_team_id") or 0,
                          p.get("initial_base_national_team_id") or 0,
                          p.get("_nation_id") or 0,
                          p.get("name") or p.get("player_name") or "")
    for cid, pay in con.execute("select id, json from gameplayers"):
        try:
            p = json.loads(pay or "{}")
        except ValueError:
            continue
        rows.setdefault(str(cid), (p.get("initial_base_team_id") or 0,
                                   p.get("initial_base_national_team_id") or 0,
                                   p.get("_nation_id") or 0,
                                   p.get("name") or p.get("player_name") or ""))
    return rows


def load_names():
    """球员名：runtime 的官方名字表（46k），按 14 位卡号再按低 28 位球员号。"""
    import gzip
    p = ROOT / "runtime" / "root" / "outputs" / "reference" / "player_editor_names.json.gz"
    out = {}
    try:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for k, v in json.load(f).items():
                if isinstance(v, list) and v:
                    out[str(k)] = str(v[0])
    except Exception:                                          # noqa: BLE001
        pass
    return out


def pick(rows, both, control, names=None):
    """挑「两个归属都有」和「只有俱乐部」的两组卡；优先挑有名字的（游戏里能认出来）。"""
    names = names or {}

    def named(cid):
        return bool(names.get(cid) or names.get(str(int(cid) & 0xFFFFFFF)))

    def choose(pred):
        pool = [c for c, v in rows.items() if pred(*v[:3])]
        withname = [c for c in pool if named(c)]
        return (withname or pool)

    both_ids = choose(lambda club, nat, _n: club and nat)
    ctrl_ids = choose(lambda club, nat, _n: club and not nat)
    nat_ids = choose(lambda club, nat, _n: nat and not club)
    return both_ids[:both], ctrl_ids[:control], nat_ids[:1]


def port_open(host, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.5)
    try:
        return s.connect_ex((host, port)) == 0
    finally:
        s.close()


def post_json(url, token, body):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("X-PC-Hub-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:                                    # noqa: BLE001
        return None, str(e)


def discover_paths(base, token, ids):
    """探 hub 的 portraits 接口：先猜常见路径，再从首页链接里捡。"""
    candidates = ["/portraits", "/hub/portraits", "/tournament-hub/portraits",
                  "/studio/portraits", "/pc-hub/portraits", "/api/portraits"]
    # 首页里找带 hub 的链接
    try:
        with urllib.request.urlopen(base + "/", timeout=TIMEOUT) as r:
            html = r.read().decode("utf-8", "replace")
        import re
        for m in re.findall(r'href="([^"]+)"', html):
            if re.search(r"(?i)hub|tournament|squad", m):
                p = m.rstrip("/")
                if not p.startswith("http"):
                    candidates.insert(0, p + "/portraits")
    except Exception:                                          # noqa: BLE001
        pass
    for path in candidates:
        status, body = post_json(base + path, token, {"ids": ids})
        hint = "" if status == 200 else " | " + " ".join(body.split())[:70]
        print("   探测 %-28s -> %s%s" % (path, status if status else "", hint))
        if status == 200 and body.strip().startswith("{"):
            try:
                j = json.loads(body)
            except ValueError:
                continue
            if isinstance(j, dict) and j.get("players"):
                return path, j
    return None, None


def main(argv=None):
    ap = argparse.ArgumentParser(add_help=True, description="卡面队徽 / 归属探针（只读）")
    ap.add_argument("--ids", help="逗号分隔卡号，直接指定要查的卡")
    ap.add_argument("--both", type=int, default=2, help="自动挑「俱乐部+国家队都有」的卡数，默认 2")
    ap.add_argument("--control", type=int, default=1, help="自动挑「只有俱乐部」的对照卡数，默认 1")
    ap.add_argument("--dump", action="store_true", help="打印网关返回的完整 meta")
    ap.add_argument("--paths", help="逗号分隔的接口路径，覆盖自动探测")
    ap.add_argument("--url", help="覆盖网关地址（默认读 pc-studio-auth.json）")
    ap.add_argument("--token", help="覆盖 token（默认读 pc-studio-auth.json）")
    args = ap.parse_args(argv)

    if not DB.is_file():
        die("找不到存档：%s" % DB)
    con = connect_db()
    rows = card_rows(con)
    con.close()

    if args.ids:
        ids = [x.strip() for x in args.ids.split(",") if x.strip()]
    else:
        both, ctrl, nat = pick(rows, args.both, args.control, load_names())
        ids = both + ctrl + nat
    if not ids:
        die("没有可查的卡")

    names = load_names()
    print("存档：%s" % DB)
    print("%-17s %-6s %-6s %-6s %-12s %s" % ("卡号", "俱乐部", "国家队id", "_nation", "姓名", "用途"))
    for cid in ids:
        club, nat, nid, pname = rows.get(cid, (0, 0, 0, ""))
        name = names.get(cid) or names.get(str(int(cid) & 0xFFFFFFF)) or pname or "(无名)"
        tag = "两个都有" if (club and nat) else ("只有俱乐部" if club else ("只有国家队" if nat else "都没有"))
        print("%-17s %-6s %-6s %-6s %-12s %s" % (cid, club or "-", nat or "-", nid or "-",
                                                 name[:12], tag))

    base, token = args.url, args.token
    if not base or not token:
        if not AUTH.is_file():
            die("找不到网关授权文件：%s" % AUTH)
        auth = json.loads(AUTH.read_text(encoding="utf-8"))
        base = base or str(auth.get("gateway_url") or "").rstrip("/")
        token = token or str(auth.get("token") or "")
    if not base.startswith("http"):
        die("网关地址不可用：%r" % base)

    host_port = base.split("//", 1)[1]
    host, _, port = host_port.partition(":")
    port = int(port or 80)
    if not port_open(host, port):
        print("\n× 网关没在监听 %s:%d —— 先把游戏（养成版）启动起来再跑本脚本。" % (host, port))
        print("  （本脚本只读：只查存档字段 + 请求本地网关的 portraits，不改任何文件。）")
        return 1
    print("\n网关：%s 在听，开始探测 portraits 接口…" % base)

    path, payload = (None, None)
    if args.paths:
        for p in [x.strip() for x in args.paths.split(",") if x.strip()]:
            status, body = post_json(base + p, token, {"ids": ids})
            print("   探测 %-28s -> %s" % (p, status if status else body[:60]))
            if status == 200 and body.strip().startswith("{"):
                path, payload = p, json.loads(body)
                break
    else:
        path, payload = discover_paths(base, token, ids)

    if not payload:
        print("\n× 没探到 portraits 接口。")
        print("  已知情况：hub 页面要「锦标赛存在」才会挂出来（`data\\gateway\\pc-world.json` 的 `tournaments` 为空时")
        print("  hub 相关路由全是 404/403）；未登记的 POST 会被『请通过养成版启动器进入游戏』这道守卫挡回 403。")
        print("  网关可达性可以用 GET / 与 POST /growth/snapshot（X-Growth-Token）单独验证。")
        return 3

    print("\n接口：%s  命中 %d 张" % (path, len(payload.get("players") or {})))
    for cid in ids:
        meta = (payload.get("players") or {}).get(cid) or {}
        m = meta.get("meta") or {}
        if args.dump:
            print("\n== %s 完整 meta ==" % cid)
            print(json.dumps(meta, ensure_ascii=False, indent=1)[:4000])
        else:
            print("  %-17s national=%-5s card_type=%-18s agent=%-5s keys=%s" % (
                cid, m.get("national"), m.get("card_type"), m.get("agent"),
                ",".join(sorted(m))[:80]))

    print("\n判读：national=True 的那张应显示国家队队徽，False 显示俱乐部队徽。")
    print("      改存档里的归属（initial_base_national_team_id / initial_base_team_id）后重跑，")
    print("      national 翻转即证明「队徽由数据归属决定，网关侧可加/去第二个归属」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
