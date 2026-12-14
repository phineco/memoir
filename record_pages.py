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
