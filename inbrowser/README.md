# inbrowser

�� Agent ������������������˺ŵ�¼̬���á���ҳ������������ȡ����ͼ���ļ�������Ƶ���ء�

**Agent ���жϣ�Python ִ�в�����** ����Ҫ API Key���������ģ�ͣ���ʹ�����ݿ⡣�˺�Ԫ��Ϣ����ܵ�¼̬������ͬһ�� JSON �ļ��С�

## ͨ�� GitHub ��ַ��װ

����Ŀλ�� `KSkills/inbrowser`��`inbrowser/` �ǰ��� `SKILL.md` �� Skill ��Ŀ¼����߱���������ִ�������� Agent ���ͣ�

> ��� https://github.com/kevin-chaos/KSkills/tree/main/inbrowser ��װ inbrowser Skill�����Ķ�����Ŀ¼�е� SKILL.md �� references/installation.md���������� inbrowser ��Ŀ¼��װ����� skills Ŀ¼�����а�װ�ű��� doctor�������޵�¼��ҳ��֤�ܴ򿪡���ͼ�͹رա�����Ҫ���ô�ģ�� API��Ҳ�밲װ����Ƶ����������

Ҳ�ɴ� [Gitee ����](https://gitee.com/kevinchaos/KSkills/tree/main/inbrowser) ��װ��Agent Ӧ��ȡ������ `inbrowser` ��Ŀ¼���ŵ��������� Skill ��Ŀ¼������ Codex �� `$CODEX_HOME/skills/inbrowser`��δ����ʱΪ `~/.codex/skills/inbrowser`����Ȼ���ڰ�װ��� Skill ��Ŀ¼ִ�У�

```sh
python scripts/install.py --media
python scripts/browser.py doctor
```

macOS/Linux ��ʹ�� `python3`������������ Chromium ��Ҫ���������� Linux ���а���Ҫ `--with-deps` ��װϵͳ����FFmpeg ������װ��������Ƶ�ϲ�/ת���Ȳ�����Ҫ����װ�ű����޸�ȫ�� Python��

��װĿ¼�в�Ҫ��Ƕ��һ�� `inbrowser`��������δ���������� Skill��ˢ�� Skill �б����������������� Agent �ķ���Ŀ¼���ܲ�ͬ��Ӧ��ѭ��Ӧ�����İ�װ���ơ�

## ��Сʹ��ʾ��

```sh
python scripts/browser.py account-add --account work --label "�����˺�" --url https://example.com
python scripts/browser.py open --account work
```

�ӷ��� JSON ȡ�ûỰ ID������ `SESSION_ID` ��Ҫ�滻����ʵֵ��

```sh
python scripts/browser.py snapshot --session SESSION_ID
python scripts/browser.py login --session SESSION_ID
# �û��ڶ���������ɵ�¼��ȷ���˺����ݺ�
python scripts/browser.py resume --session SESSION_ID --confirm-account work
python scripts/browser.py screenshot --session SESSION_ID --full-page
python scripts/browser.py extract --session SESSION_ID --format md
python scripts/browser.py close --session SESSION_ID
```

`example.com` ��������ʾ��ַ��ʽ���뻻��ʵ����վ���޵�¼�����ֱ�� `open --url URL`��

## ������߽�

| ���� | ֧�ַ�Χ |
| --- | --- |
| ����� | Chromium����ѡϵͳ Chrome / Edge��Ĭ�϶����ɼ����� |
| ��¼̬ | cookies��localStorage��IndexedDB�����˺ż��ܣ����ָ� sessionStorage |
| ���� | ���ǩҳ����������������롢������ѡ�񡢹��� |
| ���� | �ɼ��ı������ӡ�����Markdown / JSON ���� |
| ��ͼ | �ӿڡ���ҳ��Ԫ�ء���������PNG |
| ���� | ��������ء����Ự cookies �� HTTP(S) ֱ����yt-dlp ֧�ֵ�ý�� |
| ���ع��� | ���Ȳ�ѯ��ȡ����Ĭ��ֱ��/ý������ 1 GiB���ɵ��� |
| �ӹ� | �û���¼ʱ��ͣ�Զ�����ȷ�����ݺ󱣴沢�ָ� |

������ localStorage �� bearer token ��ֱ���ӿڣ������Զ���� Authorization ͷ���ɳ�����վ�Լ������ذ�ť�����ܱ�֤������վ�ɷ��ʡ�����ý������أ����ƹ� DRM��ֱ��¼�Ʋ��ڱ��淶Χ�ڡ�

��������Ĭ������Ŀ `data/`���� `.gitignore` �ų���ϵͳ keyring ������ʱ����֤�������ȷʧ�ܣ����˻����ġ��ƶ�Ŀ¼��������Կ�����Ҫ���µ�¼���������������ļ����������ܣ��밴��Ҫ������

## ��������֤

```sh
python scripts/install.py --media --dev
# Windows:
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
# macOS/Linux:
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
```

����ʹ�ñ���ģ����վ����ʱ������Կ������Ҫ��ʵ�˺š���ƽ̨ CI ���ü����ϲֿ��Ŀ¼�� [inbrowser-tests.yml](../.github/workflows/inbrowser-tests.yml)��

�������ݣ�[��װ�뷢��](references/installation.md) �� [����ο�](references/commands.md)��

������ `python scripts/package.py` ���� `dist/inbrowser-skill.zip`������ֻ����Դ�롢Skill���ĵ��Ͳ��ԣ��������������ݻ����⻷������ѹ��� `inbrowser` �ļ��п��Զ�����װ��Ҳ������Ϊ���ϲֿ��е���Ŀ¼��
