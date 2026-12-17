"""Create protected local bootstrap credentials; never print their values."""
import json, os, pathlib, secrets

root = pathlib.Path(__file__).resolve().parents[2]
directory = root / '.local/ai-gateway'
directory.mkdir(mode=0o700, parents=True, exist_ok=True)
path = directory / 'credentials.json'
if not path.exists():
    values = {name: secrets.token_hex(32) for name in (
        'postgres_password', 'salt_key', 'webui_secret_key',
        'chat_password', 'litellm_ui_password')}
    values['master_key'] = 'sk-' + secrets.token_hex(32)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(values, stream, indent=2)
os.chmod(path, 0o600)
print('Protected bootstrap credentials ready.')
