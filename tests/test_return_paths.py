from html import unescape
from models import get_session, Interview, Photo


def test_reader_and_filtered_photo_return(app, client, login):
    app.config['EASY_ENABLED']=True
    login()
    s=get_session()
    for n in range(21):
        s.add(Interview(id=f'old{n}',family_id='a',author_id='owner-a',visibility='public',publish_status='published'))
    s.add(Photo(id='image',family_id='a',person_id='pa',location='garden'))
    s.commit()
    for path,source in [('story/public-a','/easy/listen?family_id=a&page=2'),
                        ('photo/image','/easy/photos?family_id=a&person=pa&location=garden')]:
        body=unescape(client.get('/easy/f/a/'+path,query_string={'source':source}).text)
        assert 'data-restore-list href="'+source+'"' in body
        assert 'family_id=b' not in client.get('/easy/f/a/'+path,query_string={'source':source.replace('id=a','id=b')}).text


def test_week_correction_and_unavailable_source(client,login):
    login()
    path='/f/a/story/public-a'
    source='/f/a/weekly/2026/12'
    r=client.post(path+'/corrections',query_string={'return_to':source},data={'proposal':'需核对'})
    assert 'href="'+source+'">← 返回周报' in client.get(r.location).text
    for source in ['/f/b/weekly/2026/12','/f/a/weekly/2026/99','/f/a/person/gone']:
        assert 'data-restore-list href="/f/a/stories"' in client.get(path,query_string={'return_to':source}).text


def test_tools_and_exports_are_scoped(client,login):
    login()
    for page in ['shares','sync']:
        body=client.get('/f/a/'+page).text
        assert 'href="/f/a/manage/tools"' in body and 'aria-current="page">家人' in body
    for suffix,active in [('',False),('?scope=family',True)]:
        body=client.get('/f/a/exports/articles'+suffix).text
        assert ('aria-current="page">更多' in body)==active
        assert body.count('name="mode"')==1 and '文章导出范围' not in body
