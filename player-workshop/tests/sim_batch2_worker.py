# -*- coding: utf-8 -*-
"""批次 2 完整隔离模拟 worker：复用 cache\\simulation\\batch2，不复制、不清理、不备份。

真正的契约测试在 `verify_batch2_contract.tier_b()` 里（与 T-B 同一套断言），
worker 额外检查 GUI 冒烟日志与组件自检，并把结果写成独立的
`output\\result-worker-<stamp>.json`（不覆盖旧 result.json）。
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import sim_env                       # noqa: E402


def _newest_gui_log():
    pattern = os.path.join(sim_env.LOGS, 'gui_smoke-*.log')
    files = glob.glob(pattern)
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def main():
    store = sim_env.setup()
    import verify_batch2_contract as V

    V.result['worker'] = {'card': V.CARD, 'component': V.FRENKIE}
    try:
        V.tier_b()

        # GUI 冒烟：simulate 先跑，日志必须是 PASS（只认最新一份）
        log = _newest_gui_log()
        text = ''
        if log:
            with open(log, encoding='utf-8', errors='replace') as fh:
                text = fh.read()
        V.ok('worker：GUI 冒烟日志存在且 PASS', True,
             bool(log) and 'BATCH2 GUI SMOKE PASSED' in text,
             {'log': log, 'tail': text.strip().splitlines()[-2:]})

        check = store.verify_components()
        V.ok('worker：组件自检全 OK', [],
             [line for line, okflag in check if not okflag])
        V.result['final'] = {
            'cpk_sha': sim_env.sha256(store.live_path()),
            'save_sha': sim_env.sha256(store.SAVE),
            'components': sorted(os.listdir(store.COMPONENTS_DIR)),
        }
        V.result['status'] = 'passed'
        rc = 0
    except Exception as exc:                 # noqa: BLE001  第一处未预期错误即停
        V.result['status'] = 'failed'
        V.result['error'] = str(exc)
        rc = 1
    path = sim_env.write_result('worker', V.result)
    print('RESULT', path)
    print('STATUS', V.result['status'], 'TESTS', len(V.result['tests']))
    if V.result.get('error'):
        print('ERROR', V.result['error'])
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
