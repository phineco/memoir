from models import get_session, Interview


def test_story_partial_dates_and_invalid_edit(client,login):
    login()
    data=dict(topic='旧时', content='记事', period_start='1980',period_end='1979',period_precision='year')
    r=client.post('/f/a/write',data=data)
    assert '结束日期不能早于' in r.text and '1979' in r.text
    assert not get_session().query(Interview).filter_by(topic='旧时').count()
    data['period_end']='1982'
    assert client.post('/f/a/write',data=data).status_code==302
    sid=get_session().query(Interview).filter_by(topic='旧时').one().id
    path='/f/a/story/'+sid
    assert '1980年 至 1982年' in client.get(path).text
    assert 'value="1980"' in client.get(path+'/edit').text
    data.update(base_version='1', period_end='1979')
    assert '结束日期不能早于' in client.post(path+'/edit',data=data).text
    assert get_session().get(Interview,sid).period_end.isoformat()=='1982-12-31'


def test_event_shows_only_known_parts(client,login):
    login()
    for precision,value,label in [('year','1961','1961 年'),('month','1962-05','1962年5月'),('day','1963-06-17','1963年6月17日')]:
        r=client.post('/f/a/person/pa/timeline/add',data=dict(title='上学',event_date=value,date_precision=precision))
        assert 'section=timeline' in r.location and label in client.get(r.location).text
