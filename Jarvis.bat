@echo off
rem Jarvis HUD penceresini acar (servis arka planda zaten calisiyor; PC acilinca kendiliginden baslar).
rem Masaustune kisayol: bu dosyaya sag tik -> Daha fazla secenek -> Gonder -> Masaustu (kisayol olustur).
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "C:\GitHub\Jarvis\scripts\jarvis-servis.ps1" hud
