#!/usr/bin/env python3
"""Read both generated objects without application fallback or changing storage."""
import io
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import Config
from storage import get_storage
from storage_diagnostics import storage_error_details


def region_check(region, endpoint):
    """Only compare the conventional regional host. Do not guess for custom endpoints."""
    if not region or region != region.strip() or region.startswith('oss-') or '.' in region:
        return 'check_region_id'
    if not endpoint:
        return 'sdk_default'
    host = urlsplit(endpoint if '://' in endpoint else '//' + endpoint).hostname or ''
    match = re.fullmatch(r'oss-([a-z]{2}-[a-z0-9-]+?)(?:-internal)?\.aliyuncs\.com', host)
    if not match:
        return 'unverified_endpoint'
    return 'matches_endpoint' if match[1] == region else 'mismatch'


def check_pair(key):
    info = {}
    if not re.fullmatch(r'album/[A-Za-z0-9_-]{1,64}/[a-f0-9]{32}\.(?:jpg|png)', key):
        return dict(ok=False, error='invalid_album_key')
    try:
        from PIL import Image
        if Config.STORAGE_BACKEND not in ('local', 'oss'):
            return dict(ok=False, error='invalid_backend')
        if Config.STORAGE_BACKEND == 'oss':
            info['region_check'] = region_check(Config.OSS_REGION, Config.OSS_ENDPOINT)
        backend = get_storage()
        info['backend'] = type(backend).__name__
    except Exception as error:
        return dict(info, ok=False, error=type(error).__name__)
    stem, extension = key.rsplit('.', 1)
    limit = 10 * 1024 * 1024
    for name, path in [('original', key), ('thumbnail', stem+'-thumb.'+extension)]:
        try:
            data = backend.read(path, limit + 1)
            if not data or len(data) > limit:
                raise ValueError()
            with Image.open(io.BytesIO(data)) as image:
                if image.format not in ('JPEG','PNG') or image.width * image.height > 30_000_000:
                    raise ValueError()
                image.load()
            info[name] = dict(ok=True, bytes=len(data))
        except Exception as error:
            info[name] = dict(ok=False, error=type(error).__name__, **storage_error_details(error))
    info['ok'] = info['original']['ok'] and info['thumbnail']['ok']
    return info


if __name__ == '__main__':
    result = check_pair(sys.argv[1] if len(sys.argv) == 2 else '')
    print(json.dumps(result))
    raise SystemExit(0 if result['ok'] else 1)
