"""Deterministic ordering even when many records share one timestamp."""
from flask import abort, request


def paginate(query, model, name='page'):
    value = request.args.get(name, '1')
    if not value.isascii() or not value.isdecimal() or len(value)>6 or int(value)<1:
        abort(400, '页码无效')
    pages = max(1, (query.count()+19)//20)
    page = min(int(value), pages)
    rows = query.order_by(model.update_date.desc(), model.id).offset((page-1)*20).limit(20).all()
    return rows, page, pages


def next_steps(s, uid, interviews=(), materials=()):
    """Resolve one page of explicit same-owner, same-family links in batches."""
    from models import Interview, OrganizeRecord, OrganizeTask

    records = {(r.family_id, r.id): r for r in materials}
    wanted = {(i.family_id, i.record_id) for i in interviews if i.state == 'ended' and i.record_id}
    if wanted:
        query = s.query(OrganizeRecord).filter_by(user_id=uid, del_flag=0).filter(
            OrganizeRecord.id.in_([rid for _, rid in wanted]))
        records.update({(r.family_id, r.id): r for r in query if (r.family_id, r.id) in wanted})
    if not records:
        return {}
    story_ids = [r.story_id for r in records.values() if r.story_id]
    stories = {(r.family_id, r.id): r for r in s.query(
        Interview.family_id, Interview.id, Interview.topic, Interview.publish_status
    ).filter_by(author_id=uid, del_flag=0).filter(Interview.id.in_(story_ids))} if story_ids else {}
    pending = [r.id for r in records.values() if not r.story_id]
    running = {(t.family_id, t.record_id, t.input_revision) for t in s.query(
        OrganizeTask.family_id, OrganizeTask.record_id, OrganizeTask.input_revision
    ).filter_by(user_id=uid, del_flag=0).filter(OrganizeTask.record_id.in_(pending),
        OrganizeTask.status.in_(('queued', 'running')))} if pending else set()

    steps = {}
    for key, record in records.items():
        story = stories.get((record.family_id, record.story_id))
        if story:
            action = '查看草稿' if story.publish_status == 'draft' else '查看已发布故事'
        elif record.story_id:
            action = '关联故事不可用，查看原稿'
        elif (*key, record.revision) in running:
            action = '查看整理进度'
        elif record.preview and record.preview_source_revision == record.revision:
            action = '继续核对'
        else:
            action = '整理成文'
        steps[key] = dict(record=record, story=story, action=action)
    return steps
