@echo off
rem End the simulated cool-down in WSL (writes its report, closes its Phoebus).
wsl.exe --cd "%~dp0." -e bash -lc "./stop.sh %*; echo; read -r -p 'Press Enter to close this window'"
