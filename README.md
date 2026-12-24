# ASHLINE

A co-op war shooter for Linux, for 1 to 4 players. This page holds the launcher and the game files.

## Play

You need 64-bit Linux, Python 3, a Vulkan graphics card with a current driver, and about 8 GB of free space while installing.

```bash
curl -LO https://github.com/betterplayer1234f-boop/ashline/raw/main/ashline.py
python3 ashline.py
```

The launcher installs the game to `~/Games/ASHLINE`, adds ASHLINE to your program menu and starts it. After that, start it from the menu: it looks for an update first and fetches only the parts that changed. A download that breaks off goes on where it stopped.

| Command | What it does |
|---|---|
| `python3 ashline.py` | update, then play |
| `python3 ashline.py --update` | only update |
| `python3 ashline.py --play` | play without looking for updates |
| `python3 ashline.py --repair` | check every file and fetch damaged ones again |

`ASHLINE_DIR=/other/folder python3 ashline.py` installs somewhere else.

**While this page is private:** accept the invitation, install the GitHub program `gh` and run `gh auth login` once. Then fetch the launcher with

```bash
gh api repos/betterplayer1234f-boop/ashline/contents/ashline.py -H "Accept: application/vnd.github.raw" > ashline.py
```

## Play together

Everyone needs the same version. One player opens a game and sees the address on the Deploy page; the others choose Join and type it in. In the same network, games appear by themselves. Over the internet, the easiest way is [Tailscale](https://tailscale.com) on both computers: use the host's Tailscale address. Without it, the host has to forward UDP port 7777 in the router.

Credits and licences lie in the game folder under `Credits` and `NOTICES.txt`.
