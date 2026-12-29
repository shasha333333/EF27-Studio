# -*- coding: utf-8 -*-
"""EF27-Studio 管理命令：doctor / release（不做 deps 子命令）。"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import ConfigError, STUDIO_ROOT, redact, redact_obj  # noqa: E402
from doctor import format_doctor_text, run_doctor  # noqa: E402
from release import ReleaseError, ReleaseRunner  # noqa: E402


def _error_result(tool, strict, message):
    return {
        'tool': tool,
        'strict': bool(strict),
        'overall': 'error',
        'exit_code': 3,
        'checks': [],
        'summary': {'ok': 0, 'warn': 0, 'fail': 0, 'error': 0, 'skip': 0,
                    'not_executed': 0, 'total': 0},
        'error': message,
    }


def _cmd_doctor(args):
    try:
        result = run_doctor(STUDIO_ROOT, args.tool, strict=args.strict)
    except ConfigError as exc:
        result = _error_result(args.tool, args.strict, redact(exc))
    except Exception as exc:  # noqa: BLE001
        result = _error_result(args.tool, args.strict, redact(exc))
    if args.json:
        print(json.dumps(redact_obj(result), ensure_ascii=False, indent=2))
    else:
        if result.get('overall') == 'error' and result.get('error'):
            print('[ERROR] %s' % redact(result['error']))
        print(format_doctor_text(result))
    return int(result.get('exit_code', 3))


def main(argv=None):
    ap = argparse.ArgumentParser(prog='studio', description='EF27-Studio 统一管理命令')
    sub = ap.add_subparsers(dest='cmd', required=True)

    d = sub.add_parser('doctor', help='只读环境检查')
    d.add_argument('--tool', help='只检查指定工具（例如 add-card）')
    d.add_argument('--strict', action='store_true', help='WARN 也返回 1')
    d.add_argument('--json', action='store_true', dest='json', help='输出 JSON')
    d.set_defaults(func=_cmd_doctor)

    r = sub.add_parser('release', help='按 release.json 发版')
    r.add_argument('tool', help='工具 ID（例如 add-card）')

    args = ap.parse_args(argv)
    if args.cmd == 'release':
        try:
            runner = ReleaseRunner(STUDIO_ROOT, args.tool)
            runner.run()
            return 0
        except ConfigError as exc:
            print('[ERROR] %s' % redact(exc))
            return 3
        except ReleaseError as exc:
            print('[FAIL] %s' % redact(exc))
            return 1
        except Exception as exc:  # noqa: BLE001
            print('[ERROR] %s' % redact(exc))
            return 1
    return args.func(args)


if __name__ == '__main__':
    raise SystemExit(main())
