# Relay

A local service manager for Linux and Windows. Search by service name or
description (display name on Windows), filter by state, inspect startup
settings and confirm start, stop or restart operations. Refresh to see
changes made elsewhere.

## Linux · Python and Qt

Use Python 3.10–3.13 on a graphical Linux desktop with a modern systemd
that supports JSON output for list-unit-files and list-units.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python services.py
```

Relay uses the system service manager and your current permissions.
Authorization prompts require a desktop polkit agent. If the system bus
is unavailable, installed unit files remain visible in read-only mode.
Unloaded means systemd did not list the unit in its loaded inventory.
Running and Failed count the corresponding systemd substates.

Run the tests without changing real services.

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest -v
```

## Windows · C# and WinUI 3

On x64 Windows 10 (1809 or later) or Windows 11, install Visual Studio
2022 with WinUI application development, .NET 8 SDK and Windows SDK
10.0.19041 or newer. From the repository root in Developer PowerShell for Visual Studio 2022 run

```powershell
msbuild windows/Relay.csproj -restore -t:Publish -p:Configuration=Release -p:Platform=x64 -p:PublishDir="$PWD/publish/"
.\publish\Relay.exe
```

Keep the entire publish folder together. The Windows desktop workflow
also produces a self-contained ZIP artifact on GitHub Actions. The app
uses Windows Service Control Manager. Some operations require administrator
rights. Stop requests do not automatically stop dependent services.

For a smoke test, compare a known service with services.msc, search for
its display name, filter by state and cancel a change. Only test actual
changes on a disposable service. A restart can leave a service stopped
if startup fails. Refresh after errors to check the latest state.

Licensed under the GNU GPL. See LICENSE.
