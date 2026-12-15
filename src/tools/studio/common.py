# -*- coding: utf-8 -*-
"""Studio 管理工具公共函数：根路径、错误、秘密脱敏、哈希。"""
import hashlib
import os
import re
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[3]


class ConfigError(Exception):
    """配置/接口错误：调用方应返回 3（doctor）或中止 release。"""


_SECRET_NAME_RE = re.compile(r'(KEY|TOKEN|SECRET|PASSWORD|PASSWD|AES)', re.I)


def secret_values():
    """当前环境中名字像密钥的变量值；只用于从输出中抹除，不写入任何文件/JSON。"""
    values = set()
    for name, value in os.environ.items():
        if value and len(value) >= 4 and _SECRET_NAME_RE.search(name):
            values.add(value)
    return values


def redact(value):
    """把文本里出现的密钥类环境变量值替换为 ***。"""
    text = '' if value is None else str(value)
    for secret in sorted(secret_values(), key=len, reverse=True):
        text = text.replace(secret, '***')
    return text


def redact_obj(obj):
    """递归脱敏字符串值，用于最终 JSON 输出。"""
    if isinstance(obj, str):
        return redact(obj)
    if isinstance(obj, list):
        return [redact_obj(v) for v in obj]
    if isinstance(obj, dict):
        return {k: redact_obj(v) for k, v in obj.items()}
    return obj


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()
