"""Generate local-only settings without printing secrets or replacing existing files."""
from pathlib import Path
from secrets import token_hex
root=Path(__file__).resolve().parent
password=token_hex(24)
targets=[root/'.env',root/'backend/.env',root/'frontend/.env.local']
if any(p.exists() for p in targets):
    raise SystemExit('An environment file already exists. Follow the manual instructions instead.')
for target,body in zip(targets,[
    'POSTGRES_PASSWORD='+password+'\n',
    (root/'backend/.env.example').read_text().replace('replace-me',password).replace('JWT_SECRET=','JWT_SECRET='+token_hex(48)),
    (root/'frontend/.env.example').read_text()
]):
    target.touch(mode=0o600,exist_ok=False)
    target.write_text(body)
print('Local configuration created. Run docker compose up -d --build')
