"""DJFlow local studio."""
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import streamlit as st
from drama import asset_info, generate_asset, plan, render, validate
from episodes import ROOT, create, episodes, save_board, store

st.set_page_config(page_title='DJFlow', page_icon='🎬', layout='wide')
chinese = st.sidebar.selectbox('界面语言 / Language', ['简体中文', 'English']) == '简体中文'
def t(zh, en):
    return zh if chinese else en

st.title(t('短剧制作台', 'Short drama studio'))
with st.sidebar:
    st.header(t('作品库', 'Library'))
    with st.expander(t('新建剧集', 'New episode')):
        with st.form('new'):
            series = st.text_input(t('剧名', 'Series'))
            number = st.text_input(t('集号', 'Episode'), value='01')
            if st.form_submit_button(t('创建', 'Create')):
                try:
                    st.session_state.episode = create(series.strip(), number.strip())
                    st.rerun()
                except (OSError, ValueError) as e:
                    st.error(str(e))
    folders = episodes()
    if not folders:
        st.info(t('请先新建一集。', 'Create your first episode.'))
        st.stop()
    work = st.selectbox(t('当前剧集', 'Current episode'), folders, key='episode', format_func=lambda f: f.relative_to(ROOT).as_posix())
    api_mode = st.toggle(t('使用网页模型生成分镜', 'Use a web model to plan shots'), value=False)
    if api_mode:
        provider = st.selectbox(t('服务商', 'Provider'), ['Anthropic', 'OpenAI', 'DeepSeek', 'Custom'])
        default = {'Anthropic':os.getenv('DRAMA_TEXT_MODEL','claude-fable-5-2'),'OpenAI':'gpt-4o','DeepSeek':'deepseek-chat','Custom':''}[provider]
        model = st.text_input(t('模型 ID','Model ID'), default, key='model_'+provider)
        base = st.text_input('Base URL', placeholder='http://localhost:11434/v1') if provider == 'Custom' else ''
        token = st.text_input('API Key', type='password', key='token_'+provider+base)
        st.caption(t('只使用可信地址。预设服务可留空密钥以使用环境变量。', 'Use trusted endpoints only. Presets can use environment keys.'))

source, path = work/'script.txt', work/'board.json'
st.caption(f'{work.relative_to(ROOT)}   ·   1280 × 720   ·   25 fps')
script_tab, board_tab, output_tab = st.tabs([t('剧本','Script'),t('分镜与素材','Shots & assets'),t('成片','Export')])
with script_tab:
    text = source.read_text(encoding='utf-8-sig') if source.exists() else ''
    script = st.text_area(t('本集剧本','Episode script'), text, key=f'script:{work}:{hashlib.sha256(text.encode()).hexdigest()}', height=260)
    if st.button(t('保存剧本','Save script')):
        store(source, script)
        st.success(t('剧本已保存。','Script saved.'))
    if not api_mode:
        st.caption(t('默认由当前助手拆镜，不需要文本模型 Key。保存剧本后，把下面这句话发给助手：','No text model key is needed in assistant mode. Save your script and send the following to your assistant:'))
        st.code(f'请按 skills/short-drama-director/SKILL.md 为 productions/{work.relative_to(ROOT).as_posix()} 制作分镜，写入本集 board.json。')
    else:
        approved = not path.exists() or st.checkbox(t('用新分镜替换本集已有分镜','Replace the existing storyboard'))
        if st.button(t('保存剧本并生成分镜（可能计费）','Save script and generate storyboard (provider fees may apply)'), disabled=not (approved and script.strip() and model.strip())):
            candidate = work/f'.candidate-{uuid4().hex}.json'
            try:
                store(source, script)
                before = path.read_bytes() if path.exists() else None
                plan(SimpleNamespace(script=source,out=candidate), provider=provider,model=model,base_url=base,api_key=token)
                if (path.read_bytes() if path.exists() else None) != before:
                    raise ValueError('分镜已变更，请重新读取 / Storyboard changed')
                save_board(path,json.loads(candidate.read_text(encoding='utf-8')))
                st.rerun()
            except Exception as e:
                st.error(str(e).replace(token,'***') if token else str(e))
            finally:
                candidate.unlink(missing_ok=True)

with board_tab:
    st.button(t('重新读取分镜','Reload storyboard'))
    with st.expander(t('导入 / 导出 JSON','Import / export JSON')):
        upload = st.file_uploader(t('导入分镜文件','Import storyboard file'), type='json',key=f'upload:{work}')
        if upload and st.button(t('导入并替换当前分镜','Import and replace storyboard')):
            try:
                save_board(path,json.loads(upload.getvalue().decode('utf-8-sig')))
                st.rerun()
            except (ValueError,OSError) as e:
                st.error(str(e))
        if path.exists():
            st.download_button(t('下载分镜','Download storyboard'),path.read_bytes(),'board.json','application/json')
    board = None
    if path.exists():
        content = path.read_bytes()
        try:
            board = validate(json.loads(content.decode('utf-8-sig')))
        except ValueError as e:
            st.error(str(e))
    if board is None:
        st.info(t('还没有可用分镜。去「剧本」交给助手拆镜，或导入分镜文件。','No valid storyboard. Plan shots from the Script tab or import a board.'))
    else:
        rev = hashlib.sha256(content).hexdigest()
        def commit():
            if path.read_bytes() != content:
                raise ValueError(t('分镜已在别处修改，请重新读取。','Storyboard changed on disk. Reload it first.'))
            save_board(path, board)
            st.rerun()
        st.subheader(board['title'])
        with st.expander(t('本集统一画风与人物设定','Episode style & character continuity')):
            with st.form(f'style:{work}:{rev}'):
                style = st.text_area(t('美术设定','Art direction'), board['style'])
                if st.form_submit_button(t('保存设定','Save style')):
                    if style.strip():
                        board['style'] = style
                        commit()
        st.caption(t('先保存镜头修改，再生成素材。时长为估计值，导出跟随实际配音。','Save edits before generating assets. Duration is an estimate; export follows the actual narration.'))
        for i, shot in enumerate(board['shots']):
            uid = f'{work}:{rev}:{i}'
            with st.expander(f'{i+1:02d} · {shot.get("framing") or t("镜头","Shot")} · {shot["speaker"]} ｜ {shot["line"]}'):
                with st.form('edit:'+uid):
                    visual = st.text_area(t('画面','Visual'), shot['visual'])
                    frame, length = st.columns(2)
                    framing = frame.text_input(t('景别','Framing'),shot.get('framing',''))
                    duration = length.number_input(t('预计秒数','Estimated seconds'),1,60,shot.get('duration',4))
                    speaker, voice_col = st.columns(2)
                    who = speaker.text_input(t('说话人','Speaker'),shot['speaker'])
                    voice = voice_col.text_input(t('配音音色','Voice ID'),shot.get('voice','alloy'))
                    line = st.text_area(t('台词或旁白','Dialogue or narration'),shot['line'])
                    prompt = st.text_area(t('补充画面提示词（可选）','Additional image prompt (optional)'),shot.get('prompt',''))
                    pos = st.number_input(t('镜头顺序','Shot position'),1,len(board['shots']),i+1)
                    left,right = st.columns(2)
                    save = left.form_submit_button(t('保存镜头','Save shot'))
                    split = right.form_submit_button(t('复制为下一镜','Duplicate as next shot'),disabled=len(board['shots'])>=60)
                    if save or split:
                        if not all(x.strip() for x in (visual,who,line)):
                            st.error(t('画面、说话人和台词不能为空。','Visual, speaker and dialogue are required.'))
                        else:
                            shot.update(visual=visual,speaker=who,line=line,voice=voice.strip() or 'alloy',duration=duration,framing=framing,prompt=prompt)
                            shots = board['shots']; shots.insert(pos-1, shots.pop(i))
                            if split:
                                shots.insert(pos,shot.copy())
                            commit()
                cols = st.columns(2)
                for col,kind,label in zip(cols,('image','audio'),(t('画面','Image'),t('配音','Voice'))):
                    asset = asset_info(work,board,shot,kind)[1]
                    with col:
                        if asset.exists():
                            if kind == 'image': st.image(str(asset))
                            else: st.audio(asset.read_bytes(),format='audio/wav')
                        if st.button((t('重做','Regenerate ') if asset.exists() else t('生成','Generate '))+label+t('（付费）',' (paid)'),key=kind+uid):
                            try:
                                generate_asset(work,board,shot,kind,force=True)
                                st.rerun()
                            except Exception as e:
                                st.error(str(e))
with output_tab:
    st.caption(t('合成将复用已有画面、配音；缺少的素材会调用 OpenAI 生成并计费。','Export reuses cached assets. Missing assets are generated with OpenAI and may incur fees.'))
    if st.button(t('合成整集 MP4','Render episode MP4'),disabled=board is None):
        try:
            with st.spinner(t('正在合成…','Rendering…')):
                render(SimpleNamespace(board=path,out=work/f'episode-{uuid4().hex[:12]}.mp4'))
        except Exception as e:
            st.error(str(e))
    videos = sorted(work.glob('episode*.mp4'),key=lambda p:p.stat().st_mtime,reverse=True)
    if videos:
        st.video(str(videos[0]))
        st.download_button(t('下载最近成片','Download latest export'),videos[0].read_bytes(),videos[0].name,'video/mp4')
