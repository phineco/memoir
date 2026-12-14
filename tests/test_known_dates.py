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


def test_legacy_precision_and_boundaries_survive_text_revision(client,login):
    import datetime as dt
    login()
    s=get_session()
    story=s.get(Interview,'draft-a')
    story.period_start=dt.date(1984,5,19)
    story.period_precision=None
    s.commit()
    path='/f/a/story/draft-a/edit'
    assert 'value="1984-05-19"' in client.get(path).text
    data=dict(topic='改题',content='内容',base_version='1',period_start='1984-05-19',period_precision='day')
    assert client.post(path,data=data).status_code==302
    story=get_session().get(Interview,'draft-a')
    assert story.period_start==dt.date(1984,5,19) and story.period_precision is None


def test_partial_dates_match_any_day_in_known_month_or_year(client,login):
    login()
    for key,precision,value,day in [('period_start','year','1985','1985-10-30'),
                                     ('period_end','month','1986-02','1986-02-01')]:
        data=dict(topic='日期查找',content='内容',period_precision=precision)
        data[key]=value
        assert client.post('/f/a/write',data=data).status_code==302
        result=client.get('/f/a/stories',query_string=dict(period_from=day,period_to=day))
        assert '日期查找' in result.text
    assert '日期查找' not in client.get('/f/a/stories?period_from=1986-03-01').text
