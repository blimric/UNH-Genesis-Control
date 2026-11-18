@echo off
rem Stop the Genesis live system in WSL and copy the data (PyNMR is left running).
rem Pass --cryo-readonly-kill if the cryo stop refuses (cold-board output ON).
wsl.exe --cd "%~dp0." -e bash -lc "./stop.sh %*; echo; read -r -p 'Press Enter to close this window'"
