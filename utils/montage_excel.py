"""Выгрузка графика монтажа в Excel в формате образца avid 1–8."""

import os
import tempfile
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.page import PageMargins

WEEKDAYS = [
    'Понедельник',
    'Вторник',
    'Среда',
    'Четверг',
    'Пятница',
    'Суббота',
    'Воскресенье',
]

_thin = Side(style='thin', color='000000')
_border = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
_green = PatternFill('solid', fgColor='CCFFCC')
_white = PatternFill('solid', fgColor='FFFFFF')
_font_title = Font(name='Arial', size=18, bold=True)
_font_header = Font(name='Arial', size=14, bold=True)
_font_bold = Font(name='Arial', size=14, bold=True)
_font_time = Font(name='Arial', size=14, bold=False)
_center_top = Alignment(horizontal='center', vertical='top', wrap_text=True)
_left_top = Alignment(horizontal='left', vertical='top', wrap_text=True)
_center_center = Alignment(horizontal='center', vertical='center', wrap_text=True)


def montage_excel_filename(schedule_date) -> str:
    return schedule_date.strftime('%d.%m.%y.xlsx')


def _title_date(schedule_date) -> str:
    return f"{WEEKDAYS[schedule_date.weekday()]} {schedule_date.strftime('%d.%m.%Y')}"


def _format_range(row: dict) -> str:
    start = str(row.get('timeStart') or '').strip()
    end = str(row.get('timeEnd') or '').strip()
    if start and end:
        return f'{start} - {end}'
    return start or end or ''


def _break_label(room_number, row: dict) -> str:
    label = str(row.get('label') or '').strip()
    upper = label.upper()
    if upper == 'ОБЕД':
        pretty = 'ОБЕД'
    elif upper == 'УЖИН':
        pretty = 'УЖИН' if int(room_number or 0) == 8 else 'ужин'
    else:
        pretty = label
    return f'{_format_range(row)} - {pretty}'.strip(' -')


def _correspondent_label(row: dict) -> str:
    if row.get('isNightActual'):
        return 'НОЧНАЯ АКТУАЛКА'
    if row.get('isActual'):
        return 'АКТУАЛКА'
    return str(row.get('correspondent') or '').strip()


def _slot_filled(row: dict) -> bool:
    return bool(
        _correspondent_label(row)
        or str(row.get('title') or '').strip()
        or str(row.get('airDate') or '').strip()
        or str(row.get('storyEditor') or '').strip()
    )


def _air_value(row: dict, schedule_date):
    raw = str(row.get('airDate') or '').strip()
    if row.get('isActual') or row.get('isNightActual'):
        raw = schedule_date.isoformat()
    if not raw:
        return None, None
    if raw == 'По готовности':
        return raw, None
    for fmt in ('%Y-%m-%d', '%d.%m.%Y'):
        try:
            return datetime.strptime(raw[:10] if fmt == '%Y-%m-%d' else raw, fmt), 'd-mmm'
        except ValueError:
            continue
    return raw, None


def _editor_name(value: str) -> str:
    parts = [part for part in str(value or '').split() if part]
    if len(parts) >= 2:
        return f"{parts[0]}   {' '.join(parts[1:])}"
    return ' '.join(parts)


def _apply_range_border(ws, start_row, end_row, start_col, end_col):
    for row in range(start_row, end_row + 1):
        for col in range(start_col, end_col + 1):
            ws.cell(row, col).border = Border(
                left=_thin if col == start_col else Side(style=None),
                right=_thin if col == end_col else Side(style=None),
                top=_thin if row == start_row else Side(style=None),
                bottom=_thin if row == end_row else Side(style=None),
            )


def _write_room(ws, schedule_date, room: dict):
    number = room.get('number')
    note = str(room.get('note') or '').strip()
    left = f'График монтажа аппаратной AVID № {number}'
    right = _title_date(schedule_date)
    if note:
        right = f'{right} {note}'
    spaces = max(8, 92 - len(left) - len(right))
    title = f'{left}{" " * spaces}{right}'

    ws.merge_cells('A1:J2')
    title_cell = ws.cell(1, 1, title)
    title_cell.font = _font_title
    title_cell.alignment = _center_top
    _apply_range_border(ws, 1, 2, 1, 10)
    ws.row_dimensions[1].height = 20
    ws.row_dimensions[2].height = 48 if note else 40

    for col, header in enumerate(['корреспондент', 'время', 'название сюжета', 'дата эфира'], start=1):
        cell = ws.cell(3, col, header)
        cell.font = _font_header
        cell.alignment = _left_top
        cell.border = _border
    ws.row_dimensions[3].height = 40

    current = 4
    show_night = False
    for row in room.get('rows') or []:
        if not isinstance(row, dict):
            continue
        if row.get('type') == 'break':
            ws.merge_cells(start_row=current, start_column=1, end_row=current, end_column=4)
            cell = ws.cell(current, 1, _break_label(number, row))
            cell.font = _font_bold
            cell.alignment = _center_center
            _apply_range_border(ws, current, current, 1, 4)
            for col in range(1, 5):
                ws.cell(current, col).fill = _green
            ws.row_dimensions[current].height = 18
            current += 1
            continue

        filled = _slot_filled(row)
        if row.get('isNightActual'):
            show_night = True
        ws.cell(current, 1, _correspondent_label(row) or None)
        ws.cell(current, 2, _format_range(row) or None)
        ws.cell(current, 3, str(row.get('title') or '').strip() or None)
        air, number_format = _air_value(row, schedule_date)
        ws.cell(current, 4, air)
        ws.cell(current, 4).number_format = number_format or 'd-mmm'
        for col in range(1, 5):
            cell = ws.cell(current, col)
            cell.border = _border
            cell.fill = _white
            cell.alignment = _center_top if col == 2 else _left_top
            cell.font = _font_time if col == 2 and not filled else _font_bold
        title_text = str(row.get('title') or '').strip()
        corr_text = _correspondent_label(row)
        ws.row_dimensions[current].height = 35 if max(len(title_text), len(corr_text)) > 28 else 18
        current += 1

    ws.row_dimensions[current].height = 11
    current += 1

    editor = _editor_name(room.get('editor'))
    ws.merge_cells(start_row=current, start_column=1, end_row=current, end_column=4)
    editor_cell = ws.cell(current, 1, editor or None)
    editor_cell.font = _font_bold
    editor_cell.alignment = _center_center
    _apply_range_border(ws, current, current, 1, 4)
    for col in range(1, 5):
        ws.cell(current, col).fill = _green
    ws.row_dimensions[current].height = 20
    current += 1

    if show_night:
        ws.row_dimensions[current].height = 11
        current += 1
        night = _editor_name(room.get('nightEditor'))
        ws.merge_cells(start_row=current, start_column=1, end_row=current, end_column=4)
        night_cell = ws.cell(current, 1, f'Ночной монтажёр: {night}' if night else 'Ночной монтажёр')
        night_cell.font = _font_bold
        night_cell.alignment = _center_center
        _apply_range_border(ws, current, current, 1, 4)
        for col in range(1, 5):
            ws.cell(current, col).fill = _green
        ws.row_dimensions[current].height = 20

    widths = {
        'A': 24, 'B': 18.5, 'C': 32, 'D': 14, 'E': 9,
        'F': 13, 'G': 13, 'H': 13, 'I': 13, 'J': 13,
    }
    for col, width in widths.items():
        ws.column_dimensions[col].width = width

    ws.page_setup.orientation = 'portrait'
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.scale = 90
    ws.page_setup.fitToPage = False
    ws.page_margins = PageMargins(left=0.75, right=0.75, top=1.0, bottom=1.0, header=0.5, footer=0.5)
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.pageSetUpPr.fitToPage = False


def create_montage_excel(schedule_date, day_payload: dict) -> str:
    rooms_by_number = {
        int(room.get('number') or 0): room
        for room in (day_payload.get('rooms') or [])
        if isinstance(room, dict) and int(room.get('number') or 0) > 0
    }
    rooms = [
        rooms_by_number.get(number, {'number': number, 'rows': [], 'editor': ''})
        for number in range(1, 9)
    ]

    workbook = Workbook()
    first = True
    for room in rooms:
        title = f"avid {room.get('number')}"
        if first:
            worksheet = workbook.active
            worksheet.title = title
            first = False
        else:
            worksheet = workbook.create_sheet(title)
        _write_room(worksheet, schedule_date, room)

    handle, path = tempfile.mkstemp(suffix='.xlsx')
    os.close(handle)
    workbook.save(path)
    return path
