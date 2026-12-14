"""剧本 → 可编辑分镜 → 16:9 横屏动态分镜短剧。Python 3.10+，无第三方 Python 依赖。"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # Never forward credentials to a different endpoint.


HTTP = build_opener(NoRedirect())


def post(url, headers, data):
    req = Request(url, json.dumps(data).encode(), {'Content-Type': 'application/json', **headers})
    try:
        with HTTP.open(req, timeout=300) as r:
            return r.read()
    except HTTPError as e:
        raise ValueError(f'服务返回 HTTP {e.code}：' + e.read(1500).decode(errors='replace')) from e


def key(name):
    if not os.getenv(name):
        raise ValueError('请先设置环境变量 ' + name)
    return os.environ[name]


def validate(p):
    if not isinstance(p, dict) or not isinstance(p.get('shots'), list) or not 1 <= len(p['shots']) <= 60:
        raise ValueError('shots 必须包含 1 至 60 个镜头')
    for field in ('title', 'style'):
        if not isinstance(p.get(field), str) or not p[field].strip():
            raise ValueError('缺少 ' + field)
    for i, s in enumerate(p['shots'], 1):
        for field in ('visual', 'speaker', 'line'):
            if not isinstance(s, dict) or not isinstance(s.get(field), str) or not s[field].strip():
                raise ValueError(f'镜头 {i} 缺少 {field}')
        for field in ('framing', 'prompt', 'voice'):
            if field in s and not isinstance(s[field], str):
                raise ValueError(f'镜头 {i} 的 {field} 应为文本')
        if 'duration' in s and (type(s['duration']) is not int or not 1 <= s['duration'] <= 60):
            raise ValueError(f'镜头 {i} 的 duration 应为 1–60 的整数')
    return p


def plan(a, *, provider='Anthropic', model=None, api_key='', base_url=''):
    if a.out.exists():
        raise ValueError('分镜文件已存在，请换一个输出文件名')
    script = a.script.read_text(encoding='utf-8-sig').strip()
    if not script:
        raise ValueError('剧本为空')
    prompt = (Path(__file__).resolve().parent/'skills/short-drama-director/director.md').read_text(encoding='utf-8')
    if provider == 'Anthropic':
        result = json.loads(post('https://api.anthropic.com/v1/messages',
            {'x-api-key': api_key or key('ANTHROPIC_API_KEY'), 'anthropic-version': '2023-06-01'},
            {'model': model or os.getenv('DRAMA_TEXT_MODEL', 'claude-fable-5-2'), 'max_tokens': 8192, 'system': prompt,
             'messages': [{'role': 'user', 'content': script}]}))
        text = ''.join(x['text'] for x in result['content'] if x['type'] == 'text').strip()
    elif provider in ('OpenAI', 'DeepSeek', 'Custom'):
        if not model or not model.strip():
            raise ValueError('请输入模型 ID / Enter a model ID')
        if provider == 'Custom':
            base = base_url.strip().rstrip('/')
            u = urlsplit(base)
            local = u.hostname in ('127.0.0.1', 'localhost', '::1')
            if not u.hostname or u.username is not None or u.query or u.fragment or not (u.scheme == 'https' or (local and u.scheme == 'http')):
                raise ValueError('请输入 HTTPS Base URL；本机支持 HTTP / Use HTTPS, or HTTP on localhost')
            token = api_key  # Never send an environment key to a custom endpoint.
        else:
            base, env = {'OpenAI': ('https://api.openai.com/v1', 'OPENAI_API_KEY'),
                         'DeepSeek': ('https://api.deepseek.com/v1', 'DEEPSEEK_API_KEY')}[provider]
            token = api_key or key(env)
        result = json.loads(post(base + '/chat/completions', {'Authorization': 'Bearer ' + token} if token else {},
            {'model': model.strip(), 'messages': [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': script}]}))
        text = result['choices'][0]['message']['content'].strip()
    else:
        raise ValueError('Unknown provider')
    if text.startswith('```') and text.endswith('```'):
        text = text.partition('\n')[2][:-3].strip()
    data = validate(json.loads(text))
    with a.out.open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print('请检查分镜后再运行 render：', a.out)


def asset_info(folder, board, shot, kind):
    if kind == 'image':
        visual = '，'.join(filter(None, (shot.get('framing'), shot['visual'], shot.get('prompt'))))
        data = {'model': os.getenv('DRAMA_IMAGE_MODEL', 'gpt-image-1'), 'size': '1536x1024', 'prompt': board['style'] + '\n本镜：' + visual + '\n16:9 横屏构图，人物居中，不要文字、水印或字幕。'}
        suffix = '.png'
    elif kind == 'audio':
        data = {'model': 'tts-1', 'voice': shot.get('voice') or 'alloy', 'input': shot['line'], 'response_format': 'wav'}
        suffix = '.wav'
    else:
        raise ValueError('Unknown asset type')
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return data, folder / '.drama-assets' / (digest + suffix)


def generate_asset(folder, board, shot, kind, force=False):
    data, path = asset_info(folder, board, shot, kind)
    if force or not path.exists():
        headers = {'Authorization': 'Bearer ' + key('OPENAI_API_KEY')}
        if kind == 'image':
            result = json.loads(post('https://api.openai.com/v1/images/generations', headers, data))
            raw = base64.b64decode(result['data'][0]['b64_json'], validate=True)
        else:
            raw = post('https://api.openai.com/v1/audio/speech', headers, data)
        if not raw:
            raise ValueError('素材服务返回空文件')
        path.parent.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp.write(raw)
        Path(tmp.name).replace(path)
    return path.resolve()


def render(a):
    p = validate(json.loads(a.board.read_text(encoding='utf-8-sig')))
    dest = a.out.resolve()
    if dest.exists():
        raise ValueError('视频已存在，请换一个输出文件名')
    for cmd in ('ffmpeg', 'ffprobe'):
        if not shutil.which(cmd):
            raise ValueError('找不到 ' + cmd + '，请安装 FFmpeg 并加入 PATH')
    folder = a.board.resolve().parent
    print(f'即将处理 {len(p["shots"])} 镜，未缓存素材会调用付费 API。', flush=True)
    def ff(args, wd):
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', *args], cwd=wd, check=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        wd = Path(tmp)
        clips = []
        for i, shot in enumerate(p['shots'], 1):
            print(f'镜头 {i}/{len(p["shots"])}：{shot["speaker"]}', flush=True)
            pic = generate_asset(folder, p, shot, 'image')
            sound = generate_asset(folder, p, shot, 'audio')
            seconds = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(sound)], text=True))
            name = f'clip{i:03d}.mp4'
            # A frame-based zoom keeps motion independent of the TTS speaking rate.
            ff(['-i', str(pic), '-i', str(sound), '-vf', "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,zoompan=z='min(1+on*0.0004,1.08)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=" + str(int(seconds*25)+15) + ':s=1280x720:fps=25,setsar=1',
                '-af', 'apad', '-t', str(seconds+0.4), '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-ar', '48000', '-ac', '2', name], wd)
            clips.append(name)
        (wd/'list.txt').write_text(''.join(f"file '{n}'\n" for n in clips), encoding='ascii')
        ff(['-f', 'concat', '-safe', '1', '-i', 'list.txt', '-c', 'copy', '-movflags', '+faststart', 'episode.mp4'], wd)
        if dest.exists():
            raise ValueError('输出文件已存在')
        (wd/'episode.mp4').rename(dest)
    print('已导出：', dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('plan', help='从剧本生成分镜 JSON')
    a.add_argument('script', type=Path); a.add_argument('--out', type=Path, default=Path('board.json'))
    b = sub.add_parser('render', help='按分镜生成素材并合成视频')
    b.add_argument('board', type=Path); b.add_argument('--out', type=Path, default=Path('episode.mp4'))
    args = parser.parse_args()
    try:
        (plan if args.cmd == 'plan' else render)(args)
    except (ValueError, OSError, KeyError, IndexError, subprocess.SubprocessError) as e:
        sys.exit(f'未完成：{e}')


if __name__ == '__main__':
    main()
