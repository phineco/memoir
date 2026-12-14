import pytest
from werkzeug.exceptions import HTTPException

import interviewing
from models import InterviewSession, get_session, FamilyMember


def test_session_idempotency_pause_and_membership(app):
    s = get_session()
    row = interviewing.start(s, 'a', 'member-a', {'recording_mode': 'accompany', 'narrator_label': '妈妈'}, 'interview-1')
    sid = row.id
    assert interviewing.start(s, 'a', 'member-a', {}, 'interview-1').id == sid
    assert s.query(InterviewSession).count() == 1 and row.narrator_id is None
    interviewing.pause(s, 'a', 'member-a', sid, 1)
    assert row.state == 'paused'
    interviewing.pause(s, 'a', 'member-a', sid, 2, True)
    assert row.state == 'active'
    with pytest.raises(HTTPException): interviewing.pause(s, 'a', 'member-a', sid, 2)
    s.rollback()
    with pytest.raises(HTTPException): interviewing.owned(s, 'a', 'owner-a', sid)
    s.get(FamilyMember, 'member').del_flag = 1; s.commit()
    with pytest.raises(HTTPException): interviewing.owned(s, 'a', 'member-a', sid)


def test_interview_pages_and_account_entry(client, login):
    login('member-a')
    html = client.get('/f/a/interview/new').get_data(as_text=True)
    import re
    data = {k: re.search(r'name="'+k+r'" value="([^"]+)"',html)[1] for k in ('csrf_token','nonce')}
    response = client.post('/f/a/interview/new',data=dict(data, topic='work', recording_mode='self'))
    assert response.status_code == 302
    path = response.location
    assert '第一次工作' in client.get(path).get_data(as_text=True)
    assert client.get('/account/interviews').status_code == 200
    login('owner-a')
    assert client.get(path).status_code == 404
    assert get_session().query(InterviewSession).one().id not in client.get('/account/interviews').get_data(as_text=True)


def test_same_timestamp_paging_and_active_scope(app,client,login):
    import datetime
    import re
    app.config['EASY_ENABLED']=True
    login()
    s=get_session()
    s.add(FamilyMember(id='shared',user_id='owner-a',family_id='b',role='member'))
    for n in range(52):
        s.add(InterviewSession(id=f'rec-{n:02}',family_id='b' if n==51 else 'a',user_id='owner-a',
            question='问题',update_date=datetime.datetime(2026,1,1),narrator_label=f'称谓{n:02}'))
    s.commit()
    for path, key, count in [('/account/interviews?', 'page',52),('/f/a/interviews?', 'page',51),
                             ('/easy/records?family_id=a&','interviews',51)]:
        found=[]
        for page in (1,2,3):
            r=client.get(path+key+'='+str(page))
            assert r.status_code==200 and ('下一页' in r.text)==(page<3)
            found+=re.findall(r'称谓([0-9]{2})',r.text)
        assert found==[f'{n:02}' for n in range(count)]
    s=get_session()
    s.get(FamilyMember,'shared').del_flag=1
    s.commit()
    assert '称谓51' not in client.get('/account/interviews?page=3').text


def test_photo_is_private_removable_hint_and_never_material(app,client,login):
    from models import Photo,OrganizeRecord
    import re
    app.config['EASY_ENABLED']=True
    login()
    s=get_session()
    for fid in ['a','b']:
        s.add(Photo(id='pic-'+fid,family_id=fid,title='提示照片'+fid))
    s.commit()
    assert 'pic-b' not in client.get('/easy/tell?family_id=a&photo_id=pic-b',follow_redirects=True).text
    response=client.get('/easy/tell?family_id=a&photo_id=pic-a',follow_redirects=True)
    assert '提示照片a' in response.text
    data={k:re.search(r'name="'+k+r'" value="([^"]+)"',response.text)[1] for k in ('csrf_token','nonce','photo_id')}
    path=client.post('/easy/f/a/interview/new',data=data).location
    assert '提示照片a' in client.get(path).text
    sid=path.split('/')[-1]
    login('member-a')
    assert client.get(path).status_code==404
    login()
    row=interviewing.answer(get_session(),'a','owner-a',sid,1,'answer-test','我记得院子里有棵树。')
    row=interviewing.finish(get_session(),'a','owner-a',sid,2)
    record=get_session().get(OrganizeRecord,row.record_id)
    assert '棵树' in record.content and '提示照片' not in record.content and 'pic-a' not in record.content
    client.get(path)
    with client.session_transaction() as sess:
        csrf=sess['_csrf']
    assert client.post(path+'/action',data=dict(csrf_token=csrf,action='remove-photo')).status_code==302
    assert '提示照片a' not in client.get(path).text
    assert get_session().get(Photo,'pic-a').del_flag==0
