"""Maintain the SQLite publication catalog and its sanitized evidence snapshots."""
import argparse
import json
import re
import sqlite3
import zlib
from datetime import date
from math import isfinite
from pathlib import Path

from sanitize import clean, CREDENTIAL

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
DATABASE = TOOLS / 'site.sqlite3'


def relative_path(value):
    path = Path(value)
    if path.is_absolute() or '..' in path.parts or path.as_posix() != value or not path.parts:
        raise ValueError(f'无效相对路径：{value}')
    return path


def store_file(db, name, source):
    path = relative_path(source)
    target = relative_path(name)
    if target.parts[0] not in {'cards', 'evidence'} or len(target.parts) < 2:
        raise ValueError(f'无效站点目录：{name}')
    original = (ROOT / path).resolve()
    original.relative_to(ROOT)
    if target.suffix == '.png':
        data = original.read_bytes()
        if not data.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError(f'无效 PNG：{source}')
    else:
        aliases = dict(db.execute('SELECT alias, original FROM redactions'))
        text = clean(original.read_text(encoding='utf-8', errors='replace'), aliases)
        if CREDENTIAL.search(text):
            raise ValueError(f'检查疑似凭据后再导入 {source}')
        data = text.encode()
    db.execute('''INSERT INTO files(path, source, content) VALUES (?, ?, ?)
                  ON CONFLICT(path) DO UPDATE SET source=excluded.source, content=excluded.content''',
               (name, source, zlib.compress(data)))


def decode_report(text):
    report = json.loads(text)
    for key in ('values', 'rounds', 'tpot_ms'):
        if key in report and isinstance(report[key], dict):
            report[key] = {int(count): tuple(value) if isinstance(value, list) else value
                           for count, value in report[key].items()}
    return report


def load(db, stage):
    for path, content in db.execute('SELECT path, content FROM files'):
        target = stage / relative_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(zlib.decompress(content))
    reports = []
    supplemental = []
    performance = {}
    for key, kind, payload, metadata in db.execute(
            'SELECT id, kind, payload, performance FROM reports ORDER BY rowid'):
        report = decode_report(payload)
        if kind == 'featured':
            report['id'] = key
            reports.append(report)
            performance[key] = decode_report(metadata)
        else:
            supplemental.append(report)
    settings = {key: json.loads(value) for key, value in db.execute('SELECT key,value FROM settings')}
    archived = [decode_report(value) for value, in db.execute('SELECT payload FROM archive_runs ORDER BY rowid')]
    images = {key: (label, path, note) for key, label, path, note in db.execute('SELECT * FROM images ORDER BY rowid')}
    return reports, supplemental, performance, images, archived, settings


def import_report(db, manifest):
    key, report = manifest['id'], manifest['report']
    allowed = {'family', 'model', 'source', 'precision', 'note', 'date', 'tp', 'values', 'rounds'}
    if report.keys() - allowed:
        raise ValueError(f'未知报告字段：{sorted(report.keys() - allowed)}')
    if not re.fullmatch(r'[\w.-]+', key) or not all(isinstance(report[field], str) for field in
            ('family', 'model', 'source', 'precision', 'note')):
        raise ValueError('报告标识或字段无效')
    if date.fromisoformat(report['date']).isoformat() != report['date']:
        raise ValueError('日期格式应为 YYYY-MM-DD')
    settings = {key: json.loads(value) for key, value in db.execute('SELECT key,value FROM settings')}
    if report['family'] not in settings['gpus'] or not any(report['model'].startswith(p) for p in settings['vendors']):
        raise ValueError('请先在数据库 settings 中登记硬件和厂商')
    if type(report['tp']) is not int or report['tp'] not in settings['counts']:
        raise ValueError('TP 必须是已登记的硬件数量')
    for concurrency, value in report['values'].items():
        if concurrency not in {'1', '8'} or type(value) not in (int, float) or not isfinite(value) or value <= 0:
            raise ValueError('values 应填写有效的 C1 / C8 合计输出')
    for concurrency, count in report.get('rounds', {}).items():
        if concurrency not in report['values'] or type(count) is not int or count < 1:
            raise ValueError('rounds 应为对应有效档位的正整数轮数')
    for name, source in manifest.get('files', {}).items():
        store_file(db, 'evidence/' + name, source)
    source = relative_path(report['source'])
    if source.suffix != '.md' or not db.execute('SELECT 1 FROM files WHERE path=?',
            ('evidence/' + str(source),)).fetchone():
        raise ValueError('缺少报告正文')
    existing = db.execute('SELECT kind FROM reports WHERE id=?', (key,)).fetchone()
    if existing and existing[0] != 'supplemental':
        raise ValueError('此 ID 已用于精选报告')
    db.execute('''INSERT INTO reports(id,kind,payload) VALUES (?, 'supplemental', ?)
                  ON CONFLICT(id) DO UPDATE SET payload=excluded.payload''',
               (key, json.dumps(report, ensure_ascii=False, allow_nan=False)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path, help='待入库报告的 JSON 文件')
    parser.add_argument('--database', type=Path, default=DATABASE)
    args = parser.parse_args()
    with sqlite3.connect(args.database.resolve().as_uri() + '?mode=rw', uri=True) as connection:
        connection.execute('BEGIN IMMEDIATE')
        import_report(connection, json.loads(args.manifest.read_text(encoding='utf-8')))
