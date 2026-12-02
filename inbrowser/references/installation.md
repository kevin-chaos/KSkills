# ��װ�������뷢��

## Agent �� GitHub ��װ

1. Ĭ����ԴΪ `https://github.com/kevin-chaos/KSkills/tree/main/inbrowser`������Ϊ `https://gitee.com/kevinchaos/KSkills/tree/main/inbrowser`����ȡ `inbrowser/SKILL.md` �ͱ��ļ������û�ָ�������ֿ��汾�����û�ָ��Ϊ׼��
2. ȷ�� Python 3.10+ �� Git ���á�Windows ͨ���� `python` �� `py -3`��macOS/Linux ͨ���� `python3`��
3. ȷ�������� Skill Ŀ¼��Codex Ĭ�� `~/.codex/skills`�������� `CODEX_HOME`��ʹ���� `skills` ��Ŀ¼������������ѭ�Լ���Լ����
4. �������ṩ GitHub Skill ��װ����ʹ�òֿ� `kevin-chaos/KSkills` ��·�� `inbrowser` ��װ�����򽫼��ϲֿ��¡�������ݴ�Ŀ¼��`git clone --depth 1 https://github.com/kevin-chaos/KSkills.git <�ݴ�Ŀ¼>/KSkills`���ٽ����������� `inbrowser` ��Ŀ¼���Ƶ� `<skillsĿ¼>/inbrowser`��Gitee �滻Ϊ `https://gitee.com/kevinchaos/KSkills.git`����Ҫֱ�ӿ�¡�������ϲֿ⵽ `<skillsĿ¼>/inbrowser`��������ڻ��Ƕ��һ�㡣·���пո�ʱ��ȷ���á�Ŀ���Ѵ���ʱ�ȼ�飬���������д���� data��
5. �ڰ�װ��� `inbrowser` ��Ŀ¼���� `python scripts/install.py`����Ҫý�������� `--media`����������Ŀ�� `.venv`����װ editable �������� Chromium��
6. ���� `python scripts/browser.py doctor`����� Chromium��ý�������� keyring��doctor ֻ�ǻ�����飬������������ѳɹ�������
7. ���� `open --url https://example.com`��������Ļ����� `--headless`����ȡ session_id��ִ�� snapshot��screenshot��close���������޵�¼ҳ�棬�������û��˺Ż�����ʵƾ�ݡ�
8. ��������ˢ�� Skill ���֣�����ʵ�ʰ�װλ�úͼ������

`inbrowser` ��Ŀ¼�������� Skill����Ҫֻ���� SKILL.md��Դ���롢scripts��references��pyproject.toml ����Ҫ��������װ������ PyPI ����Ϊ inbrowser �İ���Ҳ��������δ֪Զ�� shell �ű���

## ��װѡ��

```text
python scripts/install.py [--media] [--dev] [--skip-browser] [--with-deps]
```

- `--media`����װ yt-dlp��FFmpeg ��ϵͳ���򣬽ű����Զ����ذ�װ����
- `--dev`����װ pytest��ruff��build �ȿ���������
- `--skip-browser`������ Chromium ���أ�֮���� `open --channel chrome` �� `--channel msedge`�������а�װ���� Chromium��
- `--with-deps`���� Playwright ��װ Linux ϵͳ�����������漰����ԱȨ�ޡ�Ĭ�ϲ�ִ�С�

����������ѭ pip/Playwright �ı�׼�����뾵�����á������Ĭ�Ϸ��� Playwright �û������У������� `PLAYWRIGHT_BROWSERS_PATH`����װ�����б��뱣����ֵͬ��

## ���ݺ���Կ

Ĭ�� `<skill>/data`����ͨ�� `INBROWSER_HOME` �� CLI ȫ�ֲ��� `--data-dir` ָ������·����ֱ�Ӱ�װ wheel ��û�� Skill Ŀ¼ʱĬ�� `~/.inbrowser`��

�˺� JSON �� `storage_state_encrypted` �� Fernet �����ַ������ں� Playwright storage_state��Windows/macOS ͨ��ʹ��ϵͳƾ�ݿ⣻Linux ��Ҫ�������ѽ����� keyring/Secret Service��keyring ������Ϊ `inbrowser`����Ŀ����·���Ĺ�ϣ������Կ��

�ܿػ�����ͨ�� `INBROWSER_KEY` ע�� Fernet ��Կ�������������� keyring�������뱣���ȶ�����д��ֿ⡢�����������־������������Զ�������ʱ��Կ�������������������� stop ��������̨���񣬷���ɽ�����ʹ�þɻ�����

����Ŀ¼Ȩ��������ǰ�û��˻���POSIX ���ļ�/Ŀ¼ʹ������Ȩ�ޣ�Windows ʹ���û�Ŀ¼�̳е� ACL����˲�Ҫ���𵽲������û��ɶ�д�Ĺ���Ŀ¼�����ط���ֻ���� 127.0.0.1������˿ں� bearer token���ܾ������ Origin��token �ļ�λ�� data/runtime����Ӧ������

���е�¼̬�ĻỰ������/30������/�����ر��Զ����棻�״ε�¼���뾭 login/resume ȷ�ϡ�����ʱ���Զ�ʶ��վ�����ݣ�`--confirm-account` ������ Agent �����û�ȷ����д��

## ������ж��

����ǰ�������� `stop`�����ʹ���������ϲֿ� checkout�����鱾���޸ĺ���ȡѡ���ķ�֧/�汾������ɰ�װ��������Ŀ¼��װ�������»�ȡָ���汾�� `inbrowser` Դ�룬���ڱ��� data��.venv �ͱ����޸ĵ�ǰ���¸��¡�֮���������а�װ�ű�����Ҫɾ�� data���ƶ�·�������޷��ҵ�ԭ keyring ��Կ�����µ�¼���ɣ���Ҫ�����˺��ļ����Ľ�����ΪǨ���ֶΡ�

ж��ǰ stop�����Ƴ� Skill Ŀ¼���ò���Ҳɾ��Ĭ��λ����Ŀ�ڵ����ϡ���Ҫ�����ĵ����ļ��ȵ������档ϵͳ keyring ��Ŀ�͹��� Playwright ���������Ȼ���ڣ���ͨ��ϵͳƾ�ݹ�����/Playwright ���߰�����������Ӧɾ������Ӧ�õ�ƾ�ݻ��������

## ��֪����

- Python 3.10+ ����������ϵͳһ���� Playwright ֧�֣����� OS/�ܹ�������װ Playwright ��֧���б�Ϊ׼��
- �����������ֻ֧����ͷ�Զ���������δ�ṩԶ�̿��ӻ���¼��Ҫ�����û���¼��ʹ�������ϵ� headed �Ự��
- ��֧�� sessionStorage���־û� profile���������չ���豸����֤�ָ���������վ��Ҫ�������䡣
- ��������ȡ��ǰֻ������ҳ�棬���Զ����� iframe��Ƕ��ʽ����Ӧ����Ҫ�������� frame ������
- �������񡢱�ǩҳ��Ԫ�����ñ����ڽ����ڣ��������޷��ָ������񵼳������ڴ��̣���ǰ���Զ�������������
- ֱ�����ز�ִ��ҳ�� JS������������ Authorization ͷ���� URL ��ȡ cookies ����������ƥ�䣬�������������վ�����ؽӿڡ�
- ý����ȡ��������վ�仯��ʧЧ������Ŀ���⻷���и��� yt-dlp ������֤��û�� DRM ���ܻ�ֱ��¼�ơ�
- �������ť����ʹ�������ԭ�����ػ��ƣ��޷��ڴ��俪ʼǰ��֤��С���ޣ�ֱ����ý�������ṩ��С���ƣ�ý���ڽ��Ȼص����ʱ���ܶ��ݳ�����

## GitHub �������

`KSkills/inbrowser` �ύԴ�롢Skill���ĵ��Ͳ��ԣ�CI ���ڼ��ϲֿ��Ŀ¼�� `.github/workflows/`�����ύ data��.venv��.env��������ݻ���Կ���״� `git add` ǰ��� `git status --ignored`������ǰ�鿴�ݴ��ļ����Ƽ�ͨ�� `python -m build` ��֤ Python ����Skill ��װ������ `inbrowser` ��Ŀ¼Ϊ׼��

��ǰ��δָ����Դ����֤��������ѡ������ LICENSE������ȷ���˵�ʹ�����ٷַ�Ȩ�ޡ�

Playwright �ݹ̶��� 1.61 ϵ���Զ�Ӧ������֤�������Э�顣�����÷�ΧʱӦ������������������ؼ��ɲ��ԡ�
