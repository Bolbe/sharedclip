# SharedClipboard

Setup on both computers:

1. `sudo apt install wl-clipboard xclip libnotify-bin` (wl-clipboard for Wayland, xclip for X11).
2. Edit `sharedclip.ini`: set `remote_host` to the *other* computer's IP and the same `token` on both. Open TCP port 5599 if a firewall is active.
3. Start the daemon at login (GNOME Tweaks > Startup Applications, or `~/.config/autostart`):
   `python3 /path/to/sharedclip.py daemon`
4. Settings > Keyboard > Custom Shortcuts:
   - F5: `python3 /path/to/sharedclip.py push`
   - F6: `python3 /path/to/sharedclip.py pull`

Usage: Ctrl+C and F5 on computer1, then F6 and Ctrl+V on computer2.
(Both computers can use both shortcuts; F6 always fetches from `remote_host`.)

Text is sent unencrypted; use on a trusted LAN only.
