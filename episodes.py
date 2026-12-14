"""Local episode storage used by the web studio and file-based assistant workflow."""
from pathlib import Path
import json
import re
from tempfile import NamedTemporaryFile

from drama import validate

ROOT = Path(__file__).resolve().parent / 'productions'


def episodes(root=ROOT):
    return sorted({p.parent for pat in ('*/*/script.txt', '*/*/board.json', '*/board.json', '*/script.txt') for p in root.glob(pat) if p.is_file() and p.parent.resolve().is_relative_to(root.resolve())})


def create(series, number, root=ROOT):
    for name in (series, number):
        if not re.fullmatch(r'[\w -]{1,64}', name) or not name.strip() or name.endswith(' ') or name.upper() in {'CON','AUX','NUL','PRN', *(f'{p}{n}' for p in ('COM','LPT') for n in range(1,10))}:
            raise ValueError('剧名与集号只支持文字、数字、空格、短横线和下划线 / Invalid episode name')
    folder = root / series / number
    if not folder.resolve().is_relative_to(root.resolve()):
        raise ValueError('Invalid folder')
    folder.mkdir(parents=True, exist_ok=False)
    (folder/'script.txt').touch()
    return folder


def store(path, text):
    with NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, delete=False) as f:
        f.write(text)
    Path(f.name).replace(path)


def save_board(path, board):
    store(path, json.dumps(validate(board), ensure_ascii=False, indent=2) + '\n')
