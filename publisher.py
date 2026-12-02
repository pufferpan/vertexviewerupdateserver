"""Offline publisher for VertexViewer's signed public build manifest."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import time

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT/'policy'/'manifest.json'


def key_path():
    return Path(os.environ['LOCALAPPDATA'])/'VertexViewerPublisher'/'manifest-signing-key.dpapi'


def load_key():
    import win32crypt
    raw = win32crypt.CryptUnprotectData(key_path().read_bytes(), None, None, None, 1)[1]
    return Ed25519PrivateKey.from_private_bytes(raw)


def public_key(key):
    return base64.b64encode(key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()


def read_policy(key):
    if not MANIFEST.exists():
        return dict(format=1, project='VertexViewer', serial=0, builds={})
    envelope = json.loads(MANIFEST.read_bytes())
    payload = base64.b64decode(envelope['payload'], validate=True)
    key.public_key().verify(base64.b64decode(envelope['signature'], validate=True), payload)
    return json.loads(payload)


def save_policy(key, policy, now):
    policy.update(serial=policy['serial']+1, issued_at=now, valid_until=now+90*86400)
    payload = json.dumps(policy, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    envelope = dict(payload=base64.b64encode(payload).decode(),
                    signature=base64.b64encode(key.sign(payload)).decode())
    MANIFEST.parent.mkdir(exist_ok=True)
    temporary = MANIFEST.with_suffix('.tmp')
    temporary.write_text(json.dumps(envelope, indent=2)+'\n', encoding='utf8')
    os.replace(temporary, MANIFEST)
    # This is for human review; clients trust ONLY the signed envelope.
    (MANIFEST.parent/'manifest-readable.json').write_text(
        json.dumps(policy, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('init-key')
    sub.add_parser('show')
    sub.add_parser('refresh')
    release = sub.add_parser('release')
    release.add_argument('--build', required=True)
    release.add_argument('--exe', type=Path, required=True)
    release.add_argument('--days', type=int, default=30)
    release.add_argument('--retire-others', action='store_true',
                         help='Compatibility flag; every release now revokes other builds automatically.')
    revoke = sub.add_parser('revoke')
    revoke.add_argument('--build', required=True)
    args = parser.parse_args(argv)
    if args.command == 'init-key':
        path = key_path()
        if path.exists():
            raise SystemExit('Key already exists. Preserve the original key; do not rotate it accidentally.')
        import win32crypt
        key = Ed25519PrivateKey.generate()
        raw = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(win32crypt.CryptProtectData(raw, 'VertexViewer update signing key', None, None, None, 1))
        print('Public key:', public_key(key))
        return
    key = load_key()
    policy = read_policy(key)
    if args.command == 'show':
        print(json.dumps(policy, ensure_ascii=False, indent=2))
        return
    now = int(time.time())
    if args.command == 'release':
        if not 1 <= args.days <= 365 or not args.exe.is_file() or args.exe.suffix.casefold() != '.exe':
            raise SystemExit('Use a real EXE and a validity of 1–365 days.')
        with args.exe.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        previous = policy['builds'].get(args.build)
        if previous and (previous.get('state') in ('revoked','expired') or previous.get('sha256') != digest):
            raise SystemExit('Build IDs are immutable. Use a new build ID for changed or revoked executables.')
        # A published test release replaces all older builds. This must not
        # depend on remembering an optional CLI flag during each release.
        for build, entry in policy['builds'].items():
            if build != args.build:
                entry['state'] = 'revoked'
        policy['builds'][args.build] = dict(state='active', sha256=digest,
            size=args.exe.stat().st_size, not_after=now+args.days*86400)
    elif args.command == 'revoke':
        if args.build not in policy['builds']:
            raise SystemExit('Unknown build; refusing to add a typo as a revocation.')
        policy['builds'][args.build]['state'] = 'revoked'
    save_policy(key, policy, now)
    print('Signed policy serial', policy['serial'])
    print('Review policy/manifest-readable.json, then commit and push both manifest files.')


if __name__ == '__main__':
    main()
