"""Package reports and their downloadable attachments as static HTML pages."""
import base64
import shutil
from functools import lru_cache
from html import escape
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit, urlunsplit

from bs4 import BeautifulSoup
from PIL import Image


def data_uri(content, mime):
    return f'data:{mime};base64,' + base64.b64encode(content).decode('ascii')


@lru_cache(maxsize=32)
def thumbnail(path):
    with Image.open(path) as image:
        image.thumbnail((840, 600))
        buffer = BytesIO()
        image.convert('RGB').save(buffer, format='WEBP', quality=85)
    return data_uri(buffer.getvalue(), 'image/webp')


def attachment(path):
    name = escape(path.name)
    if path.suffix == '.png':
        uri = data_uri(path.read_bytes(), 'image/png')
        body = f'<img alt="{name}" src="{uri}" style="max-width:100%;height:auto">'
        download = 'document.querySelector("img").src'
    else:
        body = f'<pre>{escape(path.read_text(encoding="utf-8"))}</pre>'
        download = 'URL.createObjectURL(new Blob([document.querySelector("pre").textContent], {type:"text/plain;charset=utf-8"}))'
    return f'''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name}</title><h1>{name}</h1><a download="{name}">下载原文件</a>{body}
<script>document.querySelector("a").href = {download}</script></html>'''


def inline_resources(path):
    soup = BeautifulSoup(path.read_text(encoding='utf-8'), 'html.parser')
    for link in soup.select('link[rel=stylesheet]'):
        style = soup.new_tag('style')
        style.string = (path.parent / link['href']).read_text(encoding='utf-8')
        link.replace_with(style)
    for script in soup.select('script[src]'):
        script.string = (path.parent / script['src']).read_text(encoding='utf-8')
        del script['src']
        script.attrs.pop('defer', None)
        soup.body.append(script.extract())
    for image in soup.select('img[src]'):
        image['src'] = thumbnail(path.parent / unquote(image['src']))
    for link in soup.select('a[href]'):
        parts = urlsplit(link['href'])
        if parts.scheme or parts.netloc or not parts.path:
            continue
        target = path.parent / unquote(parts.path)
        if not target.is_file() or target.suffix == '.md':
            raise ValueError(f'{path}: missing publication target {parts.path}')
        if target.suffix != '.html':
            link['href'] = urlunsplit(parts._replace(path=parts.path + '.html'))
    return str(soup)


def publish_html(stage, destination):
    with TemporaryDirectory(dir=stage.parent) as temporary:
        pages = Path(temporary)
        for path in sorted(stage.rglob('*')):
            if not path.is_file() or path.suffix in {'.md', '.css', '.js'}:
                continue
            relative = path.relative_to(stage)
            if path.suffix == '.html':
                content = inline_resources(path)
            else:
                relative = relative.with_name(relative.name + '.html')
                content = attachment(path)
            target = pages / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding='utf-8')
        for page in pages.rglob('*.html'):
            target = destination / page.relative_to(pages)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(page, target)
        for old in destination.rglob('*.html'):
            if not (pages / old.relative_to(destination)).exists():
                old.unlink()
