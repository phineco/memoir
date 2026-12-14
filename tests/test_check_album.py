import json
from alibabacloud_oss_v2 import exceptions as errors

from tools import check_album
from tests.test_album import picture
from tests.test_storage_diagnostics import service


KEY = 'album/test-family/' + 'a'*32 + '.jpg'


def test_read_both_objects_without_fallback_or_sensitive_output(monkeypatch):
    calls = []

    class Storage:
        def read(self, key, limit):
            calls.append(key)
            if key.endswith('-thumb.jpg'):
                raise errors.OperationError(name='GetObject',error=service(status_code=400,ec='0002-00000226'))
            return picture()

    monkeypatch.setattr(check_album, 'get_storage', Storage)
    assert not check_album.check_pair('../other.jpg')['ok'] and not calls
    result = check_album.check_pair(KEY)
    assert calls == [KEY,KEY.replace('.jpg','-thumb.jpg')]
    assert not result['ok'] and result['original']['ok']
    assert result['thumbnail']['oss_ec'] == '0002-00000226'
    assert 'SECRET' not in json.dumps(result) and KEY not in json.dumps(result)


def test_check_real_files_read_only_and_distinguish_region_ids(tmp_path,monkeypatch):
    from storage import LocalStorageBackend
    storage = LocalStorageBackend(str(tmp_path))
    monkeypatch.setattr(check_album, 'get_storage', lambda:storage)
    for path in [KEY,KEY.replace('.jpg','-thumb.jpg')]:
        storage.save(picture(), path)
    assert check_album.check_pair(KEY)['ok']
    assert check_album.region_check('cn-hangzhou','https://oss-cn-hangzhou-internal.aliyuncs.com') == 'matches_endpoint'
    assert check_album.region_check('oss-cn-hangzhou','') == 'check_region_id'
    assert check_album.region_check('cn-hangzhou','oss-cn-beijing.aliyuncs.com') == 'mismatch'
    assert check_album.region_check('cn-hangzhou','example.test') == 'unverified_endpoint'
