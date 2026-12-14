"""Uncertain dates use inclusive storage bounds and precision-aware display."""
import calendar
import datetime
import re


def parse_date(value, precision, end=False):
    date = datetime.date.fromisoformat(value + {'year': '-01-01', 'month': '-01', 'day': ''}[precision])
    if end and precision == 'year': return datetime.date(date.year, 12, 31)
    if end and precision == 'month': return datetime.date(date.year, date.month, calendar.monthrange(date.year, date.month)[1])
    return date


def known_date(value, precision, end=False):
    value = (value or '').strip()
    patterns = {'year': r'[0-9]{4}', 'month': r'[0-9]{4}-[0-9]{2}', 'day': r'[0-9]{4}-[0-9]{2}-[0-9]{2}'}
    if precision not in patterns:
        raise ValueError('请选择时间精度。')
    if not value:
        return None
    if not re.fullmatch(patterns[precision], value):
        raise ValueError('请按所选精度填写，例如 1980、1980-06 或 1980-06-12。')
    try:
        return parse_date(value, precision, end)
    except ValueError:
        raise ValueError('日期不存在，请核对年月日。') from None


def period(form):
    precision = form.get('period_precision', 'day')
    start = known_date(form.get('period_start'), precision)
    end = known_date(form.get('period_end'), precision, end=True)
    if start and end and end < start:
        raise ValueError('结束日期不能早于开始日期。')
    return start, end, precision


def date_text(date, precision, display=False):
    if not date:
        return ''
    if not display:
        return date.isoformat()[:{'year':4, 'month':7, 'day':10}.get(precision, 4)]
    text = f'{date.year}年'
    if precision in ('month','day'):
        text += f'{date.month}月'
    if precision == 'day':
        text += f'{date.day}日'
    return text


def story_dates(story):
    start, end = (date_text(d, story.period_precision, True) for d in (story.period_start,story.period_end))
    return start if start == end else (start+' 至 '+end if start and end else start or end)
