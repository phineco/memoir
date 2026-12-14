import datetime
from models import Draft,Interview,get_session
from reporting import current_period


def publish_token(client):
    client.get('/account/drafts')
    with client.session_transaction() as session:
        return session['_csrf']


def test_quick_publish_requires_confirmation_form(client, login):
    login()
    assert client.post('/f/a/story/draft-a/publish', data=dict(base_version='1', visibility='public')).status_code == 400
    assert get_session().get(Interview,'draft-a').publish_status == 'draft'


def test_late_draft_published_in_current_week_and_timestamp_stable(client,login):
    login();s=get_session();iv=s.query(Interview).filter_by(id='draft-a').one();iv.create_date=datetime.datetime.now()-datetime.timedelta(days=14);s.commit()
    assert client.post('/f/a/story/draft-a/publish',data=dict(csrf_token=publish_token(client),base_version='1',visibility='public')).status_code==302
    first=get_session().query(Interview).filter_by(id='draft-a').one().published_at
    year,week=current_period();data=client.get(f'/api/weekly-report?family_id=a&year={year}&week={week}').get_json()
    story=next(x for x in data['stories'] if x['id']=='draft-a')
    assert not story['publication_time_inferred']
    client.post('/f/a/story/draft-a/publish',data=dict(csrf_token=publish_token(client),visibility='public',base_version='1'))
    assert get_session().query(Interview).filter_by(id='draft-a').one().published_at==first
    assert client.post('/f/a/story/draft-a/edit',data={'topic':'revised','content':'<p>changed</p>','visibility':'public','revision_reason':'checked','base_version':'1'}).status_code==302
    assert get_session().query(Interview).filter_by(id='draft-a').one().published_at==first
    data=client.get(f'/api/weekly-report?family_id=a&year={year}&week={week}').get_json()
    assert 'draft-a' in {r['id'] for r in data['revisions']}


def test_legacy_timestamps_remain_explicit_estimates(client,login):
    login();data=client.get('/api/weekly-report?family_id=a').get_json()
    story=next(x for x in data['stories'] if x['id']=='public-a')
    assert story['publication_time_inferred']
    assert get_session().query(Interview).filter_by(id='public-a').one().published_at is None


def test_publication_clock_follows_configured_timezone(monkeypatch):
    import reporting
    from zoneinfo import ZoneInfo
    monkeypatch.setattr(reporting.Config,'APP_TIMEZONE','America/Los_Angeles')
    before=datetime.datetime.now(ZoneInfo('America/Los_Angeles')).replace(tzinfo=None)
    value=reporting.local_now()
    after=datetime.datetime.now(ZoneInfo('America/Los_Angeles')).replace(tzinfo=None)
    assert before<=value<=after and value.tzinfo is None


def test_newly_published_old_draft_appears_first_in_story_list(client,login):
    login();s=get_session();s.query(Interview).filter_by(id='draft-a').one().create_date=datetime.datetime.now()-datetime.timedelta(days=40);s.commit()
    client.post('/f/a/story/draft-a/publish',data=dict(csrf_token=publish_token(client),visibility='public',base_version='1'))
    html=client.get('/f/a/stories').get_data(as_text=True)
    assert html.index('/story/draft-a')<html.index('/story/public-a')


def test_reader_preconditions_and_stale_quick_publish(client, login):
    from models import FamilyMember
    login()
    post = dict(topic='不可误发', content='一段话', action='publish')
    for extra in ({}, {'visibility':'bad'}, {'visibility':'specific'},
                  {'visibility':'specific','viewer_ids':['member-a','owner-b']}):
        r = client.post('/f/a/write', data={**post, **extra})
        assert '不可误发' in r.text and not get_session().query(Interview).filter_by(topic='不可误发').count()
    path = '/f/a/story/draft-a'
    data = dict(post, action='draft', base_version='1', visibility='specific', viewer_ids='member-a')
    assert client.post(path+'/edit',data=data).status_code == 302
    data['csrf_token'] = publish_token(client)
    html = client.get('/account/drafts').text
    assert '草稿 · 仅自己可见' in html and 'Alpha Member' in html
    assert client.post(path+'/publish',data=data).status_code == 409
    data['base_version']='2'
    s = get_session()
    s.get(FamilyMember,'member').del_flag=1
    s.commit()
    assert client.post(path+'/publish',data=data).status_code == 409
    assert get_session().get(Interview,'draft-a').publish_status=='draft'
