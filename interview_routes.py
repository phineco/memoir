"""Interview pages use the same family membership and author-only material boundary."""
import secrets

from flask import Blueprint, abort, redirect, render_template, request, url_for, send_file, jsonify, current_app
import io
from forms import require_csrf
from werkzeug.exceptions import HTTPException
from models import InterviewSession, InterviewQuestion, InterviewClip, InterviewAsrTask, OrganizeRecord, Interview, Person, get_session
import interviewing
from views import _current_user, _family_or_404, _families_for_user

bp = Blueprint('interview', __name__)


@bp.before_request
def authenticate():
    if not _current_user():
        if request.method == 'GET': return redirect(url_for('main.login', next=request.full_path.rstrip('?')))
        abort(401)
    if request.method == 'POST':
        request.max_content_length = current_app.config['INTERVIEW_MAX_UPLOAD_BYTES']+128*1024 if request.endpoint=='interview.upload' else 1024*1024
        require_csrf()


@bp.after_request
def private(response):
    response.headers['Cache-Control'] = 'private, no-store'
    return response


@bp.route('/account/interviews')
@bp.route('/f/<family_id>/interviews')
def index(family_id=None):
    family = _family_or_404(family_id) if family_id else None
    families = [family] if family else _families_for_user(_current_user())
    query = get_session().query(InterviewSession).filter_by(
        user_id=_current_user().id, del_flag=0).filter(
        InterviewSession.family_id.in_([f.id for f in families]), InterviewSession.state!='deleted')
    from record_pages import next_steps, paginate
    rows, page, pages = paginate(query, InterviewSession)
    return render_template('interviews.html', family=family, rows=rows, families=families,
        steps=next_steps(get_session(), _current_user().id, interviews=rows), family_names={f.id:f.name for f in families}, page=page, pages=pages,
        page_url=lambda n: url_for('interview.index', family_id=family_id, page=n))


@bp.route('/f/<family_id>/interview/new', methods=['GET', 'POST'])
def new(family_id):
    family = _family_or_404(family_id); s = get_session()
    if request.method == 'POST':
        row = interviewing.start(s, family_id, _current_user().id, request.form, request.form.get('nonce'))
        return redirect(url_for('interview.detail', family_id=family_id, session_id=row.id))
    people = s.query(Person).filter_by(family_id=family_id, del_flag=0).order_by(Person.sort, Person.name).all()
    from interview_questions import enabled
    photo = interviewing.photo_hint(s, family_id, request.args.get('photo_id'))
    return render_template('interview_new.html', photo_hint=photo, ai_enabled=enabled(), family=family, people=people, topics=interviewing.TOPICS, nonce=secrets.token_urlsafe(24))


@bp.route('/f/<family_id>/interview/<session_id>')
def detail(family_id, session_id):
    return render_detail(family_id, session_id)


def render_detail(family_id, session_id, error=None):
    family = _family_or_404(family_id); s = get_session()
    row = interviewing.owned(s, family_id, _current_user().id, session_id, allow_deleted=True)
    if row.state in ('deleting','deleting_run','delete_failed','deleted'):
        return render_template('interview_deletion.html',family=family,interview=row)
    material=s.query(OrganizeRecord).filter_by(id=row.record_id,family_id=family_id,user_id=_current_user().id).first() if row.record_id else None
    material_deleted=bool(row.record_id and (not material or material.del_flag))
    can_edit_answers=not material_deleted and not (material and material.story_id)
    linked_story=s.query(Interview.id).filter_by(id=material.story_id,family_id=family_id,author_id=_current_user().id,del_flag=0).first() if material and material.story_id else None
    import interview_audio
    import interview_asr
    tasks=s.query(InterviewAsrTask).filter_by(session_id=row.id).order_by(InterviewAsrTask.create_date).all()
    asr_tasks={task.clip_id:task for task in tasks}
    clips=s.query(InterviewClip).filter_by(session_id=row.id,del_flag=0).filter(InterviewClip.status.notin_(('deleting','deleted'))).order_by(InterviewClip.create_date).all()
    pending_asr=any(clip.input_revision==row.revision and asr_tasks.get(clip.id) and asr_tasks[clip.id].status in ('queued','running') for clip in clips)
    latest = s.query(InterviewQuestion).filter_by(session_id=row.id).order_by(InterviewQuestion.create_date.desc()).first()
    photo = interviewing.photo_hint(s, family_id, row.photo_hint_id)
    return render_template('interview.html', photo_hint=photo, family=family, interview=row, material_deleted=material_deleted, can_edit_answers=can_edit_answers, linked_story_id=linked_story[0] if linked_story else None, clips=clips, asr_enabled=interview_asr.enabled(), asr_tasks=asr_tasks, pending_asr=pending_asr, local_identity=interview_audio.local_identity(_current_user().id), recorder_user=_current_user().id, answers=interviewing.answers(s, row.id),
        topics=interviewing.TOPICS, nonce=secrets.token_urlsafe(24), pending=interviewing.pending(s, row), latest_question=latest,
        error=error.description if error else None, values=request.form if error else {}), error.code if error else 200


@bp.route('/f/<family_id>/interview/<session_id>/action', methods=['POST'])
def action(family_id, session_id):
    name = request.form.get('action')
    args = (get_session(), family_id, _current_user().id, session_id, request.form.get('revision'))
    try:
        if name == 'remove-photo':
            row = interviewing.owned(get_session(),family_id,_current_user().id,session_id,lock=True)
            row.photo_hint_id = None
            get_session().commit()
        elif name in ('pause','resume'): interviewing.pause(*args, resume=name=='resume')
        elif name in ('answer','skip'):
            interviewing.answer(*args, request.form.get('nonce'), request.form.get('answer',''), skip=name=='skip')
        elif name == 'topic': interviewing.switch_topic(*args, request.form.get('topic'))
        elif name == 'template': interviewing.use_template(*args)
        elif name == 'edit': interviewing.edit_answer(*args, request.form.get('answer_id'), request.form.get('answer_version'), request.form.get('answer',''))
        elif name == 'asr':
            import interview_asr
            interview_asr.begin(get_session(),family_id,_current_user().id,session_id,request.form.get('clip_id'),request.form.get('nonce'),
                consent=request.form.get('consent_asr')=='yes',retry=request.form.get('retry')=='yes')
        elif name == 'asr-source':
            import interview_audio
            import organizing
            clip=interview_audio.owned_clip(get_session(),family_id,_current_user().id,session_id,request.form.get('clip_id'))
            if not clip.transcript:abort(400,'本段尚无可用转写，可先回听并文字记录。')
            row=interviewing.owned(get_session(),family_id,_current_user().id,session_id)
            record=organizing.create(get_session(),family_id,_current_user().id,dict(content='问：'+clip.question+'\n答：'+clip.transcript,topic='采访原声转写',
                recording_mode=row.recording_mode,narrator_id=row.narrator_id,subject_id=row.subject_id,narrator_label=row.narrator_label or ''),nonce='asr-source-'+clip.id)
            return redirect(url_for('organize.detail',family_id=family_id,record_id=record.id))
        elif name == 'finish':
            row = interviewing.finish(*args)
            return redirect(url_for('organize.detail',family_id=family_id,record_id=row.record_id))
        else: abort(400, '操作无效')
        return redirect(url_for('interview.detail', family_id=family_id, session_id=session_id))
    except HTTPException as exc:
        get_session().rollback()
        if exc.code not in (400,409,429): raise
        return render_detail(family_id, session_id, error=exc)


@bp.get('/account/interview-identity')
def identity():
    return jsonify(user_id=_current_user().id)


@bp.post('/f/<family_id>/interview/<session_id>/upload')
def upload(family_id,session_id):
    import interview_audio
    file=request.files.get('audio')
    if not file: abort(400,'请选择录音文件')
    try:
        clip=interview_audio.upload(get_session(),family_id,_current_user().id,session_id,request.form.get('revision'),
            request.form.get('nonce'),file.read(current_app.config['INTERVIEW_MAX_UPLOAD_BYTES']+1),request.form.get('consent_recording')=='yes')
    except HTTPException as exc:
        get_session().rollback()
        if request.headers.get('Accept')=='application/json': return jsonify(error=exc.description),exc.code
        raise
    task=None; note=None
    if request.form.get('consent_asr')=='yes' and clip.status not in ('uploading','upload_failed'):
        import interview_asr
        try:task=interview_asr.begin(get_session(),family_id,_current_user().id,session_id,clip.id,'initial-'+clip.id,consent=True)
        except HTTPException as exc:
            get_session().rollback();note='录音已保存。'+exc.description
    if request.headers.get('Accept')=='application/json': return jsonify(id=clip.id,status=task.status if task else clip.status,note=note)
    return redirect(url_for('interview.detail',family_id=family_id,session_id=session_id))


@bp.get('/f/<family_id>/interview/<session_id>/audio/<clip_id>')
def audio(family_id,session_id,clip_id):
    import interview_audio
    clip=interview_audio.owned_clip(get_session(),family_id,_current_user().id,session_id,clip_id)
    return send_file(io.BytesIO(interview_audio.read(clip.storage_key)),mimetype='audio/wav',as_attachment=request.args.get('download')=='1',download_name='采访原声-'+clip.id+'.wav')


@bp.get('/f/<family_id>/interview/<session_id>/asr/<clip_id>')
def asr_status(family_id,session_id,clip_id):
    import interview_audio
    clip=interview_audio.owned_clip(get_session(),family_id,_current_user().id,session_id,clip_id)
    task=get_session().query(InterviewAsrTask).filter_by(clip_id=clip.id).order_by(InterviewAsrTask.create_date.desc()).first()
    return jsonify(status=task.status if task else 'uploaded',accepted=bool(clip.answer_id))


@bp.get('/f/<family_id>/interview/<session_id>/progress')
def progress(family_id,session_id):
    row=interviewing.owned(get_session(),family_id,_current_user().id,session_id)
    return jsonify(revision=row.revision,state=row.state,pending=bool(interviewing.pending(get_session(),row)))


@bp.get('/f/<family_id>/interview/<session_id>/export')
def export(family_id,session_id):
    import interview_materials
    archive=interview_materials.export(get_session(),family_id,_current_user().id,session_id)
    response=send_file(archive,mimetype='application/zip',as_attachment=True,download_name='家音采访-'+session_id+'.zip')
    response.call_on_close(archive.close);return response


@bp.post('/f/<family_id>/interview/<session_id>/delete')
def delete(family_id,session_id):
    import interview_materials
    if request.form.get('retry')=='yes':interview_materials.retry(get_session(),family_id,_current_user().id,session_id)
    else:
        if request.form.get('confirm')!='yes':abort(400,'请确认删除原材料，已成稿故事单独保留。')
        interview_materials.request_delete(get_session(),family_id,_current_user().id,session_id)
    return redirect(url_for('interview.detail',family_id=family_id,session_id=session_id))
