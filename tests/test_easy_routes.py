import re

import interviewing
import organizing
from models import FamilyMember,get_session


def test_easy_disabled_and_login_return(client,app):
    assert client.get('/easy').status_code==404
    app.config['EASY_ENABLED']=True
    response=client.get('/easy')
    assert response.status_code==302 and '/login?next=/easy' in response.location


def test_valid_family_resolution_and_account_switch(client,login,app):
    app.config['EASY_ENABLED']=True
    s=get_session();s.add(FamilyMember(id='member-both',family_id='b',user_id='member-a',role='member'));s.commit()
    login('member-a')
    assert '先选择一个家庭' in client.get('/easy').get_data(as_text=True)
    assert 'Alpha Family' in client.get('/easy?family_id=a').get_data(as_text=True)
    s.get(FamilyMember,'member').del_flag=1;s.commit()
    response=client.get('/easy')
    assert 'Beta Secret Family' in response.get_data(as_text=True) and 'Alpha Family' not in response.get_data(as_text=True)
    assert client.get('/easy?family_id=a').status_code==404
    login('owner-a')
    assert 'Alpha Family' in client.get('/easy').get_data(as_text=True)


def test_continue_private_interview_with_same_services_and_navigation(client,login,app):
    app.config['EASY_ENABLED']=True;s=get_session()
    row=interviewing.start(s,'a','member-a',{},'easy-session');sid=row.id
    organizing.create(s,'a','member-a',{'content':'仅自己的原稿','topic':'本人私有题目'})
    login('member-a')
    home=client.get('/easy').get_data(as_text=True)
    assert '继续上次讲述' in home and '/easy/f/a/interview/'+sid in home
    path='/easy/f/a/interview/'+sid
    html=client.get(path).get_data(as_text=True)
    assert 'easy-body' in html and 'site-menu-toggle' not in html
    csrf=re.search(r'name="csrf_token" value="([^"]+)"',html)[1]
    response=client.post(path+'/action',data={'csrf_token':csrf,'revision':1,'action':'pause'})
    assert response.status_code==302 and response.location==path
    assert interviewing.owned(s,'a','member-a',sid).state=='paused'
    assert '本人私有题目' in client.get('/easy/records').get_data(as_text=True)
    login('owner-a')
    assert client.get(path).status_code==404
    assert '本人私有题目' not in client.get('/easy/records').get_data(as_text=True)


def test_easy_reading_reuses_story_visibility_and_excludes_drafts(client,login,app):
    app.config['EASY_ENABLED']=True;login('member-a')
    listing=client.get('/easy/listen').get_data(as_text=True)
    assert 'public-a' in listing and 'specific-a' in listing
    assert 'private-a' not in listing and 'draft-a' not in listing and 'public-b' not in listing
    assert client.get('/easy/f/a/story/private-a').status_code==404
    assert client.get('/easy/f/a/story/specific-a').status_code==200
    assert client.get('/easy/f/b/story/public-b').status_code==404
    login('owner-a')
    assert client.get('/easy/f/a/story/private-a').status_code==200
    assert client.get('/easy/f/a/story/draft-a').status_code==404
    for path in ['/easy/settings','/easy/help','/easy/photos','/easy/families']:
        response=client.get(path)
        assert response.status_code==200 and 'no-store' in response.headers['Cache-Control']
    assert '当前版本' not in client.get('/easy').get_data(as_text=True)
    assert '版本：' in client.get('/easy/help').get_data(as_text=True)


def test_record_steps_only_follow_exact_private_links(app, client, login):
    from models import OrganizeRecord, Interview
    app.config['EASY_ENABLED'] = True
    login('member-a')
    s = get_session()
    sid = interviewing.start(s,'a','member-a',{},'next-steps').id
    interviewing.answer(s,'a','member-a',sid,1,'saved-test','只有我知道的故事。')
    rid = interviewing.finish(s,'a','member-a',sid,2).record_id
    topic = s.get(OrganizeRecord,rid).topic
    other_id = organizing.create(s,'a','member-a',{'content':'另一段','topic':topic}).id
    path = '/easy/f/a/organize/'+rid
    listing = client.get('/easy/records').text
    assert listing.count('整理成文') == 2 and path in listing and other_id in listing
    data = {k:re.search(r'name="'+k+r'" value="([^"]+)"', client.get(path).text)[1]
            for k in ('csrf_token','nonce')}
    assert client.post(path+'/action', data=dict(data,action='manual',revision=1,preview_revision=0)).status_code==302
    assert client.get('/easy/records').text.count('继续核对') == 1
    assert client.post(path+'/action',data=dict(data,action='confirm',revision=1,preview_revision=1,confirm_review='yes')).location==path
    story_id = get_session().get(OrganizeRecord,rid).story_id
    for url in ('/easy/records','/account/interviews','/account/organize'):
        assert client.get(url).text.count('查看草稿') == 1
    assert '打开草稿（完整版）' not in client.get('/easy/records').text
    assert '只有我知道的故事' in client.get(path).text
    assert sid in client.get(path).text
    login('owner-a')
    for url in ('/easy/records','/account/interviews','/account/organize'):
        html = client.get(url).text
        assert all(key not in html for key in (sid, rid, other_id, story_id))
    assert client.get(path).status_code == 404
    login('member-a')
    s = get_session()
    s.get(Interview, story_id).publish_status = 'published'
    s.commit()
    assert '/easy/f/a/story/'+story_id in client.get('/easy/records').text
    s = get_session()
    s.get(Interview, story_id).publish_status = 'draft'
    s.get(OrganizeRecord,rid).del_flag = 1
    s.commit()
    html = client.get('/easy/records').text
    assert story_id in html and sid in html and rid not in html
