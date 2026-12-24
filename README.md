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

## Play together

Everyone needs the same version.

1. One player chooses **Play together**, then **Open a lobby**. The lobby shows the address to share.
2. The others choose **Play together** and join: in the same network the lobby appears by itself, otherwise they type in the address.
3. The host chooses the round and presses **Start**. Everybody lands in the city at the same moment, and after the round you meet in the lobby again.

Over the internet, the easiest way is [Tailscale](https://tailscale.com) on all computers: use the host's Tailscale address, it begins with 100. Without it, the host has to forward UDP port 7777 in the router.

**Friends:** under **Play together**, **Add a friend**, copy your code, send it to your friend and paste theirs. After that you see when they are in the game, and join or invite them with one press. There is no account and no server: your computers ask each other directly (UDP port 7790). The code holds your name and the addresses of your computer, so give it only to people you know.

Credits and licences lie in the game folder under `Credits` and `NOTICES.txt`.
