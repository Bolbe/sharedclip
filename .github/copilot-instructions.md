# SharedClip

Single-file, stdlib-only Python 3 tool (`sharedclip.py`) that shares clipboard contents between two Linux machines over TCP. There is no build, lint, or test setup.

## Run

- `python3 sharedclip.py daemon` runs the in-memory server. It listens on `listen_host:port` (default `0.0.0.0:5599`).
- `python3 sharedclip.py push` copies the system clipboard into the **local** daemon (127.0.0.1).
- `python3 sharedclip.py pull` fetches from the **remote** daemon (`remote_host`) into the system clipboard.
- `SHAREDCLIP_CONFIG=/path/to/file.ini` overrides the default `sharedclip.ini` next to the script.
- To smoke-test on one machine, set `remote_host = 127.0.0.1`, start the daemon, then run `push` and `pull`.
- The daemon runs as a systemd user service (see README.md).

## Architecture

- Each machine runs one daemon. The daemon holds a single clipboard blob in memory, guarded by a lock.
- `push` and `pull` are short-lived CLI invocations, bound to desktop keyboard shortcuts (F5/F6).
- Wire protocol: one JSON header line (`cmd` is `set` or `get`, plus `token` and `size`), then `size` raw payload bytes. `send_msg` and `recv_msg` implement both directions. Replies carry `ok` or `error`.
- Auth is a shared `token` compared with the header's token. Traffic is unencrypted and intended for a trusted LAN.
- `MAX_SIZE` (50 MB) and `TIMEOUT` (5 s) bound requests.
- Clipboard backends are chosen at call time: Wayland (`wl-paste`/`wl-copy`) if `WAYLAND_DISPLAY` or `XDG_SESSION_TYPE=wayland` is set. Otherwise `xclip`, falling back to `xsel`.
- Notifications use `notify-send`, if installed.

## Conventions

- Keep it stdlib-only and in a single file.
- Clipboard data is raw `bytes` end to end. Don't decode it to text.
- `clipboard_set` deliberately uses `Popen` without waiting on the process, because `wl-copy` and `xclip` stay alive to serve the selection. Don't switch it to `subprocess.run` with captured output.
- Config keys live in the `[sharedclip]` section of `sharedclip.ini`. When you add one, give it a default in `load_config`.
- `token` must match on both machines. `remote_host` is the *other* machine's address.
- Keep the README setup steps in sync when changing behavior or config.
