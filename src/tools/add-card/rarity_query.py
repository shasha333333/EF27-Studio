# -*- coding: utf-8 -*-
"""按球员名查询卡片的 default_rarity（参考集 vs 模板池），可选详细模式。

用法：
  python -B rarity_query.py 名字 [名字...]
  python -B rarity_query.py --detail Messi
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import addcard


def main(args):
    detail = "--detail" in args
    names = [a for a in args if not a.startswith("--")]
    rows = addcard.load_rows()
    if detail:
        import json, sqlite3
        refs = addcard.reference_payloads()
        con = sqlite3.connect(addcard.DB)
        tpl = {}
        for cid, pay in con.execute("select card_id, payload from managed_cards"):
            try:
                tpl[int(cid)] = json.loads(pay or "{}").get("default_rarity")
            except ValueError:
                pass
        con.close()
        for name in names:
            hits = [r for r in rows if name.lower() in (r["name"] or "").lower()]
            print("== %s: %d 张" % (name, len(hits)))
            for r in hits:
                cid = int(r["card_id"])
                ref_r = (refs.get(cid) or {}).get("default_rarity")
                print("  %s | %-8s | OVR %-3s | 设计 %-12s | 参考rarity=%s | 模板rarity=%s | has_ref=%s"
                      % (cid, r["type"], r["ovr"], r["design_code"], ref_r, tpl.get(cid), r["has_ref"]))
        return
    for name in names:
        hits = [r for r in rows if name.lower() in (r["name"] or "").lower()]
        if not hits:
            print("%s: 模板池里没找到" % name)
            continue
        vals = [str(r["rarity"]) for r in hits]
        print("%s: %d 张 -> default_rarity: %s" % (name, len(hits), ", ".join(vals)))


if __name__ == "__main__":
    main(sys.argv[1:])
