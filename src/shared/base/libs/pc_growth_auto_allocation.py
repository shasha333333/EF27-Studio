
import json
import logging

REVISION = 'designed-auto-allocation-v5-intent'


def _true_total(base, counts, contribution, keys):
    from pc_ai_policy import max_overall
    params = max_overall.allocate(base, counts)
    return sum(contribution(i, params[i]) for i in keys)


def _greedy(base, budget, floors, contribution, keys):
    from pc_ai_policy import max_overall
    names, _, cost = max_overall.groups()
    counts = {g: int(floors.get(g, 0)) for g in names if floors.get(g, 0)}
    spent = sum(cost(n) for n in counts.values())
    score = _true_total(base, counts, contribution, keys)
    while True:                                                   # greedy: best true gain per point
        best = None
        for g in names:
            n = counts.get(g, 0)
            price = cost(n + 1) - cost(n)
            if n >= 40 or spent + price > budget:
                continue
            trial = dict(counts)
            trial[g] = n + 1
            gain = _true_total(base, trial, contribution, keys) - score
            if gain > 0 and (best is None or gain / price > best[0]):
                best = (gain / price, g, price, gain)
        if best is None:
            break
        counts[best[1]] = counts.get(best[1], 0) + 1
        spent += best[2]
        score += best[3]
    return counts


def _knapsack(base, budget, floors, contribution):
    """Exact split over the groups with each group's own gains (from its floor), as max_overall._search."""
    from pc_ai_policy import max_overall
    names, indices, cost = max_overall.groups()
    limit = 0
    while limit < 40 and cost(limit + 1) <= budget:
        limit += 1
    table = {0: (0, {}, 0)}                                       # spent -> (score, counts, upgrades)
    for g in names:
        low = int(floors.get(g, 0))
        gains = {}
        for n in range(low, max(low, limit) + 1):
            gains[n] = sum(contribution(i, max(base[i], min(max_overall.STAT_CAP, base[i] + n)) if n else base[i])
                           - contribution(i, base[i]) for i in indices[g])
        nxt = {}
        for spent, (score, counts, upgrades) in table.items():
            for n in range(low, max(low, limit) + 1):
                key = spent + cost(n)
                if key > budget:
                    break
                value = score + gains[n]
                old = nxt.get(key)
                if old is None or value > old[0] or (value == old[0] and upgrades + n < old[2]):
                    nxt[key] = (value, {**counts, g: n} if n else counts, upgrades + n)
        table = nxt
        if not table:
            return None
    return max(table.values(), key=lambda row: (row[0], -row[2]))[1]


def _improve(base, counts, budget, floors, contribution, keys):
    """Exchanges of 1..4 upgrades between groups above their floors, then leftover points, while the true sum rises."""
    from pc_ai_policy import max_overall
    names, _, cost = max_overall.groups()
    counts = {g: n for g, n in counts.items() if n}
    score = _true_total(base, counts, contribution, keys)
    improved = True
    while improved:
        improved = False
        for a in names:
            for b in names:
                if a == b:
                    continue
                for step in (1, 2, 3, 4):
                    if counts.get(a, 0) - step < floors.get(a, 0):
                        break
                    trial = dict(counts)
                    trial[a] -= step
                    trial[b] = min(40, trial.get(b, 0) + step)
                    trial = {g: n for g, n in trial.items() if n}
                    if sum(cost(n) for n in trial.values()) > budget:
                        continue
                    value = _true_total(base, trial, contribution, keys)
                    if value > score:
                        counts, score, improved = trial, value, True
        for b in names:                                           # leftover points
            if counts.get(b, 0) >= 40:
                continue
            trial = dict(counts)
            trial[b] = trial.get(b, 0) + 1
            if sum(cost(n) for n in trial.values()) <= budget:
                value = _true_total(base, trial, contribution, keys)
                if value > score:
                    counts, score, improved = trial, value, True
    return counts, score


def split(base, position, budget, floors, boosts=None, factor=None):
    """Counts per group (>= floors) with the highest overall for `budget` points; with `boosts` (card + coach booster
    effects) and `factor` (the coach's team-style factor) the overall the game shows under that coach."""
    from pc_ai_policy import max_overall
    names, indices, cost = max_overall.groups()
    contribution = max_overall._scorer(position, dict(boosts or {}), factor)
    keys = sorted({i for g in names for i in indices[g]})
    floors = {g: int(floors.get(g, 0)) for g in names if floors.get(g, 0)}
    if sum(cost(n) for n in floors.values()) > budget:
        return None
    best, best_score = _improve(base, _greedy(base, budget, floors, contribution, keys), budget, floors, contribution, keys)
    exact = _knapsack(base, budget, floors, contribution)
    if exact is not None:
        counts, score = _improve(base, exact, budget, floors, contribution, keys)
        if score > best_score:
            best, best_score = counts, score
    return {g: n for g, n in best.items() if n}


def _counts_from_points(points, cost):
    n = 0
    while cost(n + 1) <= points:
        n += 1
    return n


def _main_squad_id(conn):
    try:
        import club_store
        return club_store.main_squad_id(conn)
    except Exception:
        row = conn.execute("select value from meta where key='main_squad_id'").fetchone()
        return int(row[0]) if row and str(row[0]).isdigit() else 1


def coach_context(conn, document=None):
    """The main squad's coach as the game rates with it: dict(name, style, proficiency, factor, effects), or None."""
    from pc_ai_policy.division_squads import STYLE_WIRE, proficiency_factor
    row = conn.execute('select json from squads where squad_id=?', (_main_squad_id(conn),)).fetchone()
    if not row:
        return None
    data = json.loads(row[0]).get('squad_data') or {}
    cid = ((data.get('coach') or [{}])[0] or {}).get('coach_id') or {}
    formation = ((data.get('squad_gameplan') or {}).get('formation') or [{}])[0] or {}
    style = {v: k for k, v in STYLE_WIRE.items()}.get(formation.get('team_style'))
    if not cid.get('id') or style is None:
        return None
    payload = None
    for raw, in conn.execute('select json from coaches'):
        p = json.loads(raw)
        if (p.get('coach_id') or {}).get('id') == cid['id'] and (p.get('coach_id') or {}).get('serial') == cid.get('serial'):
            payload = p
            break
    if payload is None or not isinstance(payload.get(style), int):
        return None
    effects = {}
    for c in (document or {}).get('coaches', []):          # workshop coaches: their own booster effects
        if str(c.get('id')) == str(cid['id']):
            effects = dict(c.get('effects') or {})
            break
    else:
        for c in (document or {}).get('pc_coach_effects', []):
            if str(c.get('coach_id')) == str(cid['id']):
                effects = dict(c.get('effects') or {})
                break
    return dict(name=payload.get('name'), style=style, proficiency=payload[style],
                factor=proficiency_factor(payload[style]), effects={int(i): int(n) for i, n in effects.items()})


def _read_plan(use, names):
    # Each point value includes points already spent in this category. Leave
    # malformed commands (including the level-up overflow case) to the handler.
    rows = use.get('use_list')
    params = use.get('parameters')
    if not isinstance(rows, list) or not rows or not isinstance(params, list) or len(params) != 147:
        return None
    plan = {}
    for row in rows:
        if not isinstance(row, dict) or row.get('type') != 'PARAMETER':
            return None
        group, points = row.get('parameter_type'), row.get('point')
        if group not in names or group in plan or type(points) is not int or not 0 <= points <= 1000:
            return None
        plan[group] = points
    return plan


def _is_recommendation(request, use, plan, previous, budget):
    # careerplan_allocate_type is also present on manual saves. 6.2 sends
    # the action in use_auto_allocate_point and the preview in auto_point.
    # Require positive intent. Never infer it from position, budget or OVR.
    if request.get('use_auto_allocate_point') != 'YES' or request.get('careerplan_allocate_type') != 'AUTO':
        return False
    if budget <= sum(previous.values()) or sum(plan.values()) != budget:
        return False
    if any(plan.get(g, 0) < paid for g, paid in previous.items()):
        return False
    return all('auto_point' not in row or
               (type(row['auto_point']) is int and row['auto_point'] == row['point'])
               for row in use['use_list'])


def rewrite(conn, request, document=None):
    """Prepare the transaction's private copy. Return the number of optimised players."""
    uses = request.get('gameplayer_use_list') if isinstance(request, dict) else None
    if not isinstance(uses, list) or not 1 <= len(uses) <= 23:
        return 0
    import club_store
    import player_operations
    from pc_ai_policy import max_overall
    names, indices, cost = max_overall.groups()
    abilities = {i for group in names for i in indices[group]}
    coach = None
    if request.get('use_auto_allocate_point') == 'YES':
        try:
            coach = coach_context(conn, document)
        except Exception:
            logging.exception('自动加点：未能读取当前主教练，按无主教练计算')
    rating_boosters = (document or {}).get('preview_boosters') or {}
    rewritten = 0
    for use in uses:
        if not isinstance(use, dict) or not isinstance(use.get('use_list'), list) or not all(
                isinstance(row, dict) for row in use['use_list']):
            raise ValueError('invalid career plan rows')
        gid = use.get('gameplayer_id')
        if not isinstance(gid, dict) or type(gid.get('id')) is not int or type(gid.get('serial')) is not int:
            continue
        client = _read_plan(use, names)
        if client is None:
            continue
        player = club_store.player_by_key(conn, gid['id'], gid['serial'])
        if not player:
            continue
        previous = club_store.careerplan_counts(conn, gid['id'], gid['serial'])
        budget = player_operations._customize_point_balance(player) + sum(previous.values())
        spent = sum(client.values())
        if spent > budget:
            continue
        base = player.get('_careerplan_base_parameters')
        if not base and any(previous.values()):
            # A developed player is not a trustworthy level-one baseline.
            raise ValueError('missing original parameters for previously allocated player')
        base = list(base or player_operations.owned_parameters(player))
        if len(base) < 147 or type(base[0]) is not int or not 0 <= base[0] <= 12:
            raise ValueError('invalid career plan base')
        if not spent:
            continue  # The bundled reset restores the original parameters.
        if not all(type(use['parameters'][i]) is int and 0 <= use['parameters'][i] <= 127 for i in abilities):
            raise ValueError('invalid allocated ability value')
        counts = {g: _counts_from_points(points, cost) for g, points in client.items() if points}
        if any(cost(n) != client[g] for g, n in counts.items()):
            raise ValueError('career plan amount does not buy a whole upgrade')
        if _is_recommendation(request, use, client, previous, budget):
            try:
                floors = {g: _counts_from_points(previous.get(g, 0), cost) for g in names}
                owned = player.get('parameters') or base
                boosts = max_overall.booster_effects(owned, rating_boosters)
                if coach:
                    for i, n in coach['effects'].items():
                        boosts[i] = boosts.get(i, 0) + n
                best = split(base[:147], base[0], budget, floors, boosts, coach['factor'] if coach else None)
            except Exception:
                logging.exception('自动加点计算失败，保留客户端分配')
                best = None
            if best is not None:
                counts = best
                use['use_list'] = [{'type': 'PARAMETER', 'parameter_type': g, 'point': cost(n)}
                                   for g, n in counts.items()]
                rewritten += 1
                logging.info('自动加点(均衡总评,主教练=%s %s %s): 球员=%s/%s 预算=%d 原有=%r 客户端=%r 改为=%r',
                             coach and coach['name'], coach and coach['style'], coach and coach['proficiency'],
                             gid['id'], gid['serial'], budget, previous, client, {g: cost(n) for g, n in counts.items()})
        # The bundled handler persists the ledger and the preview independently.
        # Use one source of truth for all 26 abilities. Preserve non-training fields.
        values = max_overall.allocate(base[:147], counts)
        current = player_operations.owned_parameters(player)
        # Some legacy cards have uncapped values. Editing an unrelated category
        # must not lower them. Do not mint new above-cap values on a new split.
        unchanged = {g for g in names if previous.get(g, 0) == cost(counts.get(g, 0))}
        for i in abilities:
            if (values[i] == max_overall.STAT_CAP and len(current) == 147
                    and max_overall.STAT_CAP < current[i] <= min(127, base[i] + spent)
                    and all(g in unchanged for g in names if i in indices[g])):
                values[i] = current[i]
            use['parameters'][i] = values[i]
    return rewritten


def _recover_spending(base, values, spent):
    """Return a uniquely proved, equal-cost plan, or None if caps hide any spending."""
    from pc_ai_policy import max_overall
    names, indices, cost = max_overall.groups()
    # Jump is shared by AERIAL and GK1. Only the non-shared attributes
    # prove a lower bound for each category. A lower bound using the entire
    # budget leaves no unobserved upgrades, even at the ability cap.
    counts = {g: max(values[i] - base[i] for i in indices[g] if i != 39) for g in names}
    if any(n < 0 or n > 40 for n in counts.values()):
        return None
    paid = {g: cost(n) for g, n in counts.items() if n}
    if sum(paid.values()) != spent:
        return None
    rebuilt = max_overall.allocate(base, counts)
    return paid if all(rebuilt[i] == values[i] for group in names for i in indices[group]) else None


def repair_legacy(store):
    """Repair only the pre-v5 split-ledger bug, without changing a player's abilities or balance."""
    import club_store
    from pc_ai_policy import max_overall
    names, indices, cost = max_overall.groups()
    abilities = {i for group in names for i in indices[group]}
    conn = store.conn
    fixed = 0
    seen = set()
    # New receipts hold the original intent, not the applied plan. Older
    # optimizer receipts hold a rewritten plan paired with the original preview.
    with store.transaction():
        rows = conn.execute("""select json_extract(request,'$.gameplayer_use_list')
            from growth_receipts where scope='training:career' and request_id not like '["career-v2",%'
            and json_valid(request) order by rowid desc""")
        for raw, in rows:
            if not isinstance(raw, str):
                continue
            try:
                uses = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(uses, list):
                continue
            for use in uses:
                gid = use.get('gameplayer_id') if isinstance(use, dict) else None
                if not isinstance(gid, dict):
                    continue
                key = gid.get('id'), gid.get('serial')
                if not all(type(i) is int and 0 < i < 2**63 for i in key) or key in seen:
                    continue
                seen.add(key)
                plan = _read_plan(use, names)
                if not plan or any('auto_point' in row for row in use['use_list']):
                    continue
                paid = {g: n for g, n in plan.items() if n}
                if not paid or paid != club_store.careerplan_counts(conn, *key):
                    continue
                player = club_store.player_by_key(conn, *key)
                if not player:
                    continue
                base = player.get('_careerplan_base_parameters')
                values = player.get('parameters')
                level = player.get('level_info') or {}
                if not all(isinstance(p, list) and len(p) == 147 for p in (values, base)):
                    continue
                if not isinstance(level, dict) or type(level.get('level')) is not int or type(level.get('customize_point')) is not int:
                    continue
                if level['customize_point'] < 0 or sum(paid.values()) + level['customize_point'] != 2 * (level['level'] - 1):
                    continue
                if not all(type(values[i]) is int and type(base[i]) is int and 0 <= base[i] <= values[i] <= 99
                           and values[i] == use['parameters'][i] for i in abilities):
                    continue
                counts = {g: _counts_from_points(n, cost) for g, n in paid.items()}
                if any(cost(n) != paid[g] for g, n in counts.items()):
                    continue
                current = max_overall.allocate(base, counts)
                if all(current[i] == values[i] for i in abilities):
                    continue
                restored = _recover_spending(base, values, sum(paid.values()))
                if not restored:
                    continue
                conn.execute('delete from careerplan where id=? and serial=?', key)
                for group, points in restored.items():
                    club_store.record_careerplan(conn, *key, group, points)
                club_store.log_event(conn, 'careerplan_reconciled', dict(player=key, before=paid, after=restored))
                fixed += 1
    if fixed:
        logging.info('已按现有能力恢复 %d 张卡的旧加点记录，未改变能力和剩余点数', fixed)
    return fixed

