#!/usr/bin/env python3
"""ASHLINE launcher for Linux: installs the game, fetches only the changed parts of an update, then starts it.
  python3 ashline.py            update if there is something new, then play
  python3 ashline.py --update   only update        --repair  check every file and fetch what is damaged
  python3 ashline.py --play     start without looking for updates
Needs nothing but Python 3. The game lies in ~/Games/ASHLINE (or $ASHLINE_DIR)."""
import hashlib, json, lzma, os, queue, shutil, subprocess, sys, threading, time, urllib.error, urllib.request

REPO = 'betterplayer1234f-boop/ashline'
HOME = os.path.abspath(os.path.expanduser(os.environ.get('ASHLINE_DIR', '~/Games/ASHLINE')))
GAME, STATE = HOME + '/game', HOME + '/installed.json'
AGENT = {'User-Agent': 'ashline-launcher'}


class Stop(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Source:
    """Where the parts come from. A private page needs the sign-in of the GitHub program (gh), a public one needs nothing."""
    def __init__(self):
        self.token, self.assets, self.links, self.lock = None, {}, {}, threading.Lock()

    def sign_in(self):
        t = os.environ.get('GH_TOKEN') or ''
        if not t and shutil.which('gh'):
            t = subprocess.run(['gh', 'auth', 'token'], capture_output=True, text=True).stdout.strip()
        if not t:
            raise Stop('The game page is private. Install the program "gh", run "gh auth login" once and accept the invitation to %s.' % REPO)
        self.token = t

    def api(self, path):
        r = urllib.request.Request('https://api.github.com/repos/%s/%s' % (REPO, path), headers={**AGENT, 'Authorization': 'Bearer ' + self.token, 'Accept': 'application/vnd.github+json'})
        return json.load(urllib.request.urlopen(r, timeout=30))

    def manifest(self):
        try:
            r = urllib.request.Request('https://github.com/%s/releases/latest/download/manifest.json' % REPO, headers=AGENT)
            return json.load(urllib.request.urlopen(r, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        self.sign_in()
        try:
            newest = self.api('releases/latest')
        except urllib.error.HTTPError as e:
            raise Stop('No access to %s, or nothing has been published yet (%d).' % (REPO, e.code))
        return json.load(self.open(newest['tag_name'], 'manifest.json'))

    def link(self, tag, name, fresh=False):
        """The address a part really lies at. GitHub hands out one that is good for a few minutes."""
        with self.lock:
            hit = self.links.get((tag, name))
            if hit and not fresh and time.time() - hit[1] < 200:
                return hit[0]
            if not self.token:
                url, head = 'https://github.com/%s/releases/download/%s/%s' % (REPO, tag, name), AGENT
            else:
                if tag not in self.assets:
                    self.assets[tag] = {a['name']: a['url'] for a in self.api('releases/tags/' + tag)['assets']}
                url, head = self.assets[tag][name], {**AGENT, 'Authorization': 'Bearer ' + self.token, 'Accept': 'application/octet-stream'}
            try:
                urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url, headers=head), timeout=30)
                raise Stop('GitHub gave no address for ' + name)
            except urllib.error.HTTPError as e:
                if e.code not in (301, 302, 303, 307, 308):
                    raise
                self.links[(tag, name)] = (e.headers['Location'], time.time())
                return e.headers['Location']

    def open(self, tag, name, first=None, last=None, fresh=False):
        head = dict(AGENT)
        if first is not None:
            head['Range'] = 'bytes=%d-%d' % (first, last)
        return urllib.request.urlopen(urllib.request.Request(self.link(tag, name, fresh), headers=head), timeout=60)   # the sign-in is never sent along here


class Window:
    """A small progress window (zenity or kdialog), else a line in the terminal."""
    def __init__(self):
        self.p, self.last, self.bus = None, 0, None
        if os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'):
            if shutil.which('zenity'):
                self.p = subprocess.Popen(['zenity', '--progress', '--title=ASHLINE', '--width=460', '--text=Looking for updates', '--percentage=0', '--auto-close'], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    def say(self, part, text, now=False):
        if not now and time.time() - self.last < 0.2:
            return
        self.last = time.time()
        if self.p:
            if self.p.poll() is not None:
                raise Stop('')            # closed by the player: what is loaded stays, the next start goes on from there
            try:
                self.p.stdin.write('%d\n# %s\n' % (min(99, int(part * 100)), text)); self.p.stdin.flush()
            except OSError:
                raise Stop('')
        sys.stdout.write('\r\033[K%3d %%  %s' % (part * 100, text)); sys.stdout.flush()

    def close(self):
        print()
        if self.p and self.p.poll() is None:
            self.p.terminate()


def tell(text):
    print(text)
    if (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')) and shutil.which('zenity'):
        subprocess.run(['zenity', '--error', '--title=ASHLINE', '--width=420', '--no-markup', '--text=' + text], stderr=subprocess.DEVNULL)


def inside(rel):
    full = os.path.normpath(os.path.join(GAME, rel))
    if not full.startswith(GAME + '/'):
        raise Stop('The file list is damaged: ' + rel)
    return full


def good(data, h):
    return hashlib.sha256(data).hexdigest()[:40] == h


def update(src, win, repair=False):
    new = src.manifest()
    have = json.load(open(STATE)) if os.path.exists(STATE) else {'version': '', 'files': []}
    if have['version'] == new['version'] and not repair:
        return new['version']
    was = {f['path']: f for f in have['files']}
    # Blocks that lie on this computer already, wherever they are now
    here = {}
    for f in have['files']:
        at, path = 0, inside(f['path'])
        if f.get('link') is None and os.path.isfile(path):
            for h, n, *_ in f['blocks']:
                here.setdefault(h, (path, at, n)); at += n
    todo = [f for f in new['files'] if f.get('link') is None and (repair or [b[0] for b in was.get(f['path'], {'blocks': [[0]]})['blocks']] != [b[0] for b in f['blocks']] or not os.path.isfile(inside(f['path'])))]
    big = sum(f['size'] for f in todo)
    os.makedirs(GAME, exist_ok=True)
    if shutil.disk_usage(HOME).free < big + (200 << 20):
        raise Stop('Not enough space in %s: %.1f GB are needed for the moment.' % (HOME, big / 1e9 + .2))

    jobs, lock, count, load, fault = queue.Queue(), threading.Lock(), {'have': 0, 'net': 0}, [0], []
    started = time.time()
    for f in todo:
        path = inside(f['path']); part = path + '.part'
        os.makedirs(os.path.dirname(path), exist_ok=True)
        resume = os.path.exists(part) and os.path.getsize(part) == f['size']
        out = os.open(part, os.O_RDWR | os.O_CREAT, 0o644); os.ftruncate(out, f['size'])
        f['_out'], at, need = out, 0, []
        for h, n, p, o, *z in f['blocks']:           # z: length in the pack when it is compressed there
            done = False
            if resume:                                  # a download that was broken off
                done = good(os.pread(out, n, at), h)
            if not done and h in here:
                with open(here[h][0], 'rb') as old:
                    old.seek(here[h][1]); data = old.read(n)
                if good(data, h):
                    os.pwrite(out, data, at); done = True
            if done:
                count['have'] += n
            else:
                need.append((p, o, z[0] if z else n, h, at, bool(z))); load[0] += need[-1][2]
            at += n
            win.say(count['have'] / max(1, big), 'Checking what is already here')
        # neighbours in one request, at most 8 MB each
        need.sort(); run = []
        for b in need:
            if run and (run[-1][0] != b[0] or run[-1][1] + run[-1][2] != b[1] or b[1] + b[2] - run[0][1] > (8 << 20)):
                jobs.put((out, run)); run = []
            run.append(b)
        if run:
            jobs.put((out, run))

    def fetch():
        while not fault:
            try:
                out, run = jobs.get_nowait()
            except queue.Empty:
                return
            tag, name = new['packs'][run[0][0]]
            for attempt in range(8):
                got = 0
                try:
                    with src.open(tag, name, run[0][1], run[-1][1] + run[-1][2] - 1, fresh=attempt > 0) as r:
                        if r.status != 206:
                            raise OSError('no partial download')
                        for _, _, n, h, at, packed in run:
                            data = b''
                            while len(data) < n:
                                piece = r.read(min(262144, n - len(data)))
                                if not piece:
                                    raise OSError('connection ended early')
                                data += piece; got += len(piece)
                                with lock:
                                    count['net'] += len(piece)
                            if packed:
                                data = lzma.decompress(data)
                            if not good(data, h):
                                raise OSError('a part arrived damaged')
                            os.pwrite(out, data, at)
                    break
                except Exception as e:
                    with lock:
                        count['net'] -= got
                    if attempt == 7:
                        fault.append('The download broke off: %s. Start again, it goes on where it stopped.' % e)
                        return
                    time.sleep(min(20, 1.5 ** attempt))

    crew = [threading.Thread(target=fetch, daemon=True) for _ in range(6)]
    begin = time.time()
    for t in crew:
        t.start()
    while any(t.is_alive() for t in crew):
        net = count['net']; pace = net / max(1, time.time() - begin); left = (load[0] - net) / max(1, pace)
        win.say(net / max(1, load[0]), '%s %s:  %.0f of %.0f MB,  %.1f MB/s,  %s left' % ('Updating to' if have['version'] else 'Installing', new.get('name', new['version']), net / 1e6, load[0] / 1e6, pace / 1e6, 'some time' if pace < 1000 else '%d min' % (left // 60 + 1) if left > 60 else '%d s' % left))
        time.sleep(0.2)
    if fault:
        raise Stop(fault[0])

    # Everything is here and checked: swap it in
    for f in todo:
        os.fsync(f['_out']); os.close(f.pop('_out')); path = inside(f['path'])
        os.chmod(path + '.part', f['mode'] or 0o644); os.replace(path + '.part', path)
    for f in new['files']:
        if f.get('link') is not None:
            path = inside(f['path']); inside(os.path.join(os.path.dirname(f['path']), f['link']))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if os.path.lexists(path):
                os.remove(path)
            os.symlink(f['link'], path)
    kept = {f['path'] for f in new['files']}
    for f in have['files']:
        if f['path'] not in kept and os.path.lexists(inside(f['path'])):
            os.remove(inside(f['path']))
    with open(STATE + '.new', 'w') as s:
        json.dump(new, s)
    os.replace(STATE + '.new', STATE)
    print('\nVersion %s is ready. Downloaded %.1f MB, %.1f MB were already here, %d s.' % (new.get('name', new['version']), load[0] / 1e6, count['have'] / 1e6, time.time() - started))
    return new['version']


def menu_entry():
    """ASHLINE in the program menu, and a copy of the launcher next to the game, so the download may be deleted."""
    me = HOME + '/ashline.py'
    if os.path.abspath(__file__) != me:
        shutil.copyfile(os.path.abspath(__file__), me)
    d = os.path.expanduser('~/.local/share/applications')
    os.makedirs(d, exist_ok=True)
    with open(d + '/ashline.desktop', 'w') as f:
        f.write('[Desktop Entry]\nType=Application\nName=ASHLINE\nComment=Update and play\nExec=python3 "%s"\nTerminal=false\nCategories=Game;\n' % me)


def play():
    start = GAME + '/Ashline.sh'
    if not os.path.exists(start):
        raise Stop('The game is not installed yet.')
    os.chdir(GAME)
    os.execv('/bin/sh', ['/bin/sh', start])


def main():
    a = sys.argv[1:]
    if '-h' in a or '--help' in a:
        print(__doc__); return
    try:
        if '--play' not in a:
            os.makedirs(HOME, exist_ok=True)
            win = Window()
            try:
                update(Source(), win, '--repair' in a)
                if '--no-entry' not in a:
                    menu_entry()
            except (urllib.error.URLError, TimeoutError) as e:
                if not os.path.exists(STATE):
                    raise Stop('No connection to GitHub: %s' % e)
                print('\nNo connection to GitHub, starting the version that is here.')
            finally:
                win.close()
        if '--update' not in a and '--repair' not in a:
            play()
    except Stop as e:
        if str(e):
            tell(str(e))
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(1)


main()
