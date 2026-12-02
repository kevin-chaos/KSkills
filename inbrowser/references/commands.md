# ����ο�

����ʾ��ǰ׺Ϊ `python scripts/browser.py`��ȫ�� `--data-dir PATH` �����������ǰ��
�ɹ���`{"ok":true,"result":...}`��ʧ�ܣ�`{"ok":false,"error":{"code":"...","message":"..."}}`��ʧ���˳��� 1��
�������������� argparse ����� stderr���˳��� 2�������ط��� job�������� CLI��
�������ɹ�����¼̬д��ʧ�ܣ�result.warning ���� AUTH_SAVE_FAILED �� operation_succeeded=true����Ҫ�ظ��ѳɹ��Ĳ������ȴ����洢���⡣status.persistence_error Ҳ�ᱨ���̨����ʧ�ܡ�

## �������˺š��Ự

```text
doctor
start
stop
accounts
account-add --account ID --label LABEL --url URL [--alias ALIAS ...]
open [--account ID] [--url URL] [--task TASK_ID] [--headless] [--channel chrome|msedge]
sessions
status --session SID
close --session SID
login --session SID [--url LOGIN_URL]
resume --session SID --confirm-account ACCOUNT_ID
```

`open` ��ѡ�˺���Ϊ������ѡ�˺ŵ����� URL ��򿪸��˺� entry_url����ͨ�����Զ�������̨����Ĭ�� headed Chromium���޽��� CI �� headless�����޷��û��ӹܡ�
`accounts` ֻ����Ԫ��Ϣ���Ƿ񱣴����¼̬��`has_login_state` ��������¼����Ч��û���Զ��˺��Ƽ���
`login` ���� LOGIN_REQUIRED ����ͣ������`resume` ���˺�ȷ���ǵ�����������������վ���ݼ�⡣

## ҳ�����

```text
snapshot --session SID
navigate --session SID --url URL
click --session SID --ref REF
fill --session SID --ref REF --text TEXT
press --session SID --ref REF --key Enter
select --session SID --ref REF --value VALUE
scroll --session SID [--x 0] [--y 700]
wait --session SID [--milliseconds 500]
tab-new --session SID [--url URL]
tab-select --session SID --tab TAB_ID
tab-close --session SID
```

snapshot ���ر��⡢URL����� 30000 �ַ��Ŀɼ��ı������ǰ 500 ����ѡԪ���еĿɼ�Ԫ�ء�ÿ��Ԫ���� ref/tag/name/type/href������ȡ����� value��
ref �󶨵��ο����е�ʵ��Ԫ�أ�ҳ��䶯����ʹ��ʧЧ��STALE_REF ʱ���� snapshot�����²����á�
`wait` ���� 10000ms��`status` ���� tabs �͵�ǰҳ��ʶ�����һҳ���� close �رջỰ��

## ��ȡ���ͼ

```text
extract --session SID [--kind text|links|tables] [--selector CSS] [--format json|md] [--filename NAME]
screenshot --session SID [--full-page | --ref REF | --clip X Y WIDTH HEIGHT] [--filename NAME.png]
```

extract Ĭ�Ϸ��� body �ɼ��ı����ϳ�����Զ����� JSON ������·����ض�Ԥ����ָ�� format ��ʼ�յ�����
selector ѡ����ȡ��Ԫ�أ�links/tables ���������ڵ㡣Markdown Ϊ�����ı�����Դ������֤��ԭԭ��ҳ�Ű档
��ͼ����ʹ�� CSS ���ء���ҳ��ͼ�����ǵ�ǰ�Ѽ������ݡ����ؾ��� path��width��height��url��

�ļ�ͳһ���� `data/tasks/TASK_ID/{pages,screenshots,downloads}`��filename ֻ�����ļ�����������·��������ͬ���ļ���ʧ�ܣ������ǡ�

## ����

```text
download --session SID (--url URL | --ref REF) [--filename NAME] [--max-bytes 1073741824]
media-list --session SID
media-download --session SID (--url URL | --media MEDIA_ID) [--audio-only] [--format FORMAT] [--max-bytes 1073741824] [--timeout 1800]
download-status --job JOB_ID
download-cancel --job JOB_ID
```

- download URL��HTTP(S) ��ʽ���أ�ʹ����������Ŀ�� URL ƥ��� cookies���ض���ʱ����ƥ�䡣Ĭ���ļ���չ�� .bin����֪��ʽʱ����ָ�� filename����ִ�� JS��
- download REF����������е����ذ�ť��������������ء�Ĭ��ʹ����վ�������ƣ��Ƿ��ļ���ʱ��ָ�� filename��max-bytes �������������ԭ�����ء�
- media-list������ DOM ý��Ԫ�غʹ����Ự��۲쵽��ý����Ӧ������ media_id/url/type/source������Ƶ��ƬҲ�����Ǻ�ѡ������֤��ѡ��������ý�塣��ֱ�Ӹ� media-download ��ҳ�� URL �� yt-dlp ��ȡ��
- media-download�������������� yt-dlp��cookies ͨ�� stdin �����ڴ棬���� cookies ��ʱ�ļ���audio-only ѡȡ��Ƶ��ʽ������ŵת��Ϊ mp3����ʽ������ѭ yt-dlp �� format selector�����ܴ����������в������ϲ��ֹ���Ҫϵͳ FFmpeg��
- job ״̬��QUEUED / RUNNING / COMPLETED / FAILED / CANCELLED������ bytes������ý����� total_bytes��ý�����Ի�ֹ�ʱ bytes �ǵ�ǰ�������Ľ��ȣ����������ܴ�С��
- ��ɺ� result �ṩ path �� files ���顣ʧ����Ϣ���������� URL ���ƻ� cookies �����ڴ�����־�С�ȡ������ֹý����̼��ӽ��̲������������δ���ý���ļ���
- ͬһ�Ự������ʱ�������� close �� login���Ȳ�ѯ��ȡ����stop ��ȡ��ȫ�����ز��ر��������

## ��������

| code | ���� |
| --- | --- |
| NOT_INSTALLED / MEDIA_DEPENDENCY_MISSING | ���а�װ�ű���� --media |
| KEYRING_UNAVAILABLE / AUTH_DECRYPT_FAILED | ���ϵͳ keyring���û���·���򻷾���Կ�������ƾ�� |
| ACCOUNT_BUSY | ʹ�����лỰ�����ԭ�Ự |
| USER_CONTROL | �ȴ��û�ȷ�Ϻ� resume |
| ACCOUNT_MISMATCH | ȷ��ʵ���˺ţ���Ҫ���Ǵ����˺ŵĵ�¼̬ |
| STALE_REF | ���� snapshot |
| BROWSER_ERROR / BROWSER_TIMEOUT | doctor��status�����¹۲�ҳ�棻��äĿ�ظ��ύ |
| CLIENT_TIMEOUT | �����������ִ�У��Ȳ�ѯ״̬ |
| DOWNLOAD_BUSY | �ȴ���ȡ������ |
| SIZE_LIMIT | ȷ����Դ��С��������� |
| MEDIA_DOWNLOAD_FAILED | �����վ֧�֡�Ȩ�ޡ�FFmpeg �� yt-dlp �汾 |
