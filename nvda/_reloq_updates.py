"""Published package updates, independent of speech and dictionary workers."""
from dataclasses import dataclass, field, replace
import hashlib
import json
from pathlib import Path
import re
import sys
import threading
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

RELEASES = "https://api.github.com/repos/hozosch/Reloq-C/releases?per_page=30"
LIMIT = 128 * 1024 * 1024


def package_pattern(platform):
    """Release asset names for one package platform: x64 (Windows), linux-x64 or linux-arm64 (Linda)."""
    if platform not in ("x64", "linux-x64", "linux-arm64"):
        raise ValueError("unknown package platform")
    return re.compile(rf"reloq-c-synth-{platform}-(\d+\.\d+\.\d+)\.nvda-addon\Z")


def installed_platform():
    """The Linux package is the one that carries libreloq_eci.so beside this module.

    Its ELF machine field names the architecture, so an update never replaces
    the library with one built for another processor."""
    library = Path(__file__).with_name("libreloq_eci.so")
    if not (sys.platform.startswith("linux") and library.is_file()):
        return "x64"
    try:
        with library.open("rb") as stream:
            header = stream.read(20)
    except OSError:
        header = b""
    # e_machine 183 is AArch64; anything else keeps the original x64 package.
    return "linux-arm64" if header[:4] == b"\x7fELF" and header[18:20] == b"\xb7\x00" else "linux-x64"


PACKAGE = package_pattern(installed_platform())
BUILD_MARKER = re.compile(r"(?m)^<!-- ReLoq-C build:([1-9]\d{0,11}) -->$")
MAX_BUILD_EPOCH = 253402300799


@dataclass(frozen=True)
class Update:
    version: str
    name: str
    url: str
    size: int
    sha256: str
    build_epoch: int = 0
    # Display text does not affect the verified package identity.
    release_notes: str = field(default='', compare=False)

    @property
    def identity(self):
        return f"{self.version}@{self.build_epoch}" if self.build_epoch else self.version


def build_epoch(body):
    """Read the release's build timestamp, never its later upload time."""
    matches = BUILD_MARKER.findall(body.replace('\r\n', '\n')) if isinstance(body, str) else []
    if len(matches) != 1:
        return 0
    value = int(matches[0])
    return value if value <= MAX_BUILD_EPOCH else 0


def installed_build_epoch():
    try:
        metadata = json.loads((Path(__file__).resolve().parents[2] / 'doc/source.json').read_text(encoding='utf8'))
        value = metadata.get('build_epoch')
        return value if type(value) is int and 0 < value <= MAX_BUILD_EPOCH else 0
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


def version(value):
    if not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise ValueError("Invalid package version")
    return tuple(map(int, value.split('.')))


def release_notes(body):
    """Present release text without GitHub's invisible build metadata."""
    if not isinstance(body, str):
        return ''
    body = body.replace('\r\n', '\n').replace('\r', '\n')
    body = re.sub(r'<!--.*?-->', '', body, flags=re.DOTALL)
    body = re.sub(r'(?m)^[ \t]{0,3}#{1,6}[ \t]+', '', body)
    body = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', body)
    return body.strip()


def select(releases, installed, installed_revision=0):
    development = re.fullmatch(r"(\d+\.\d+\.\d+)-(?:dev|rc)\d+", installed)
    current = version(development[1] if development else installed)
    if not isinstance(releases, list):
        raise ValueError("Invalid release list")
    available = []
    for release in releases:
        if not isinstance(release, dict) or release.get('draft') or release.get('prerelease'):
            continue
        revision = build_epoch(release.get('body'))
        for asset in release.get('assets', []):
            if not isinstance(asset, dict):
                continue
            name = asset.get('name', '')
            match = PACKAGE.fullmatch(name) if isinstance(name, str) else None
            if not match:
                continue
            candidate = version(match[1])
            if candidate < current or (candidate == current and not development and
                    not (installed_revision > 0 and revision > installed_revision)):
                continue
            url, size, digest = (asset.get(k) for k in ('browser_download_url', 'size', 'digest'))
            if not isinstance(url, str) or not isinstance(digest, str):
                raise ValueError("Update metadata is missing its download or SHA-256 checksum")
            parts = urlsplit(url)
            if (parts.scheme != 'https' or parts.netloc != 'github.com' or parts.query or parts.fragment
                    or not parts.path.startswith('/hozosch/Reloq-C/releases/download/')
                    or unquote(parts.path.rsplit('/', 1)[-1]) != name):
                raise ValueError("Invalid package download URL")
            if type(size) is not int or not 0 < size <= LIMIT:
                raise ValueError("Invalid package size")
            if not re.fullmatch(r'sha256:[0-9a-fA-F]{64}', digest):
                raise ValueError("Invalid package SHA-256 checksum")
            available.append(Update(match[1], name, url, size, digest[7:].lower(), revision,
                                    release_notes(release.get('body'))))
    if not available:
        return None
    ordered = sorted(available, key=lambda update: (version(update.version), update.build_epoch), reverse=True)
    # Include the intervening versions when an installation skips releases.
    # For rebuilt releases, keep only the latest notes for each version.
    seen, notes = set(), []
    for update in ordered:
        if update.version not in seen:
            seen.add(update.version)
            if update.release_notes:
                notes.append((update.version, update.release_notes))
    if len(notes) == 1 and notes[0][0] == ordered[0].version:
        summary = notes[0][1]
    else:
        summary = '\n\n'.join(f'{number}\n{text}' for number, text in notes)
    return replace(ordered[0], release_notes=summary)


def _request(url):
    return Request(url, headers={'User-Agent': 'ReLoq-C-updater', 'Accept': 'application/vnd.github+json'})


def check(installed, *, fetch=urlopen, installed_revision=None):
    with fetch(_request(RELEASES), timeout=20) as response:
        data = response.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        raise ValueError("Release list is too large")
    revision = installed_build_epoch() if installed_revision is None else installed_revision
    return select(json.loads(data), installed, revision)


def download(update, directory, *, fetch=urlopen):
    # A candidate can also be supplied by a caller; validate it before I/O.
    body = f'<!-- ReLoq-C build:{update.build_epoch} -->' if update.build_epoch else ''
    validated = select([{'body': body, 'assets': [dict(name=update.name, browser_download_url=update.url,
        size=update.size, digest='sha256:' + update.sha256)]}], '0.0.0')
    if validated != update:
        raise ValueError("Invalid update candidate")
    target = Path(directory) / update.name
    partial = target.with_suffix(target.suffix + '.part')
    digest, size = hashlib.sha256(), 0
    try:
        with fetch(_request(update.url), timeout=20) as response, partial.open('wb') as output:
            while block := response.read(65536):
                size += len(block)
                if size > update.size:
                    raise ValueError("Downloaded package exceeds its published size")
                digest.update(block)
                output.write(block)
        if size != update.size or digest.hexdigest() != update.sha256:
            raise ValueError("Downloaded package does not match its published size or SHA-256 checksum")
        partial.replace(target)
        return target
    finally:
        partial.unlink(missing_ok=True)


class AutomaticUpdates:
    """Check outside NVDA's UI and speech threads, stopping promptly on exit."""
    def __init__(self, installed, enabled, notify, *, fetch=check, interval=86400,
                 startup_delay=15):
        self.installed, self.enabled, self.notify = installed, enabled, notify
        self.fetch, self.interval, self.startup_delay = fetch, interval, startup_delay
        self.stopped = threading.Event()
        self.thread = None

    def start(self):
        if self.thread is not None:
            return
        self.thread = threading.Thread(target=self._run, name='ReLoq automatic updates', daemon=True)
        self.thread.start()

    def _run(self):
        if self.stopped.wait(self.startup_delay):
            return
        while not self.stopped.is_set():
            try:
                if self.enabled():
                    update = self.fetch(self.installed)
                    if update is not None and not self.stopped.is_set():
                        self.notify(update)
            except Exception:
                # A failed background check must never interrupt speech.
                pass
            if self.stopped.wait(self.interval):
                return

    def stop(self):
        self.stopped.set()
