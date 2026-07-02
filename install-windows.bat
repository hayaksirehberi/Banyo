@echo off
rem ============================================================
rem  Banyo — Windows installer
rem  Copies Banyo.dctl into DaVinci Resolve's LUT directory.
rem ============================================================
setlocal

set "TARGET=%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT"

if not exist "%TARGET%" (
    echo [!] Resolve LUT klasoru bulunamadi:
    echo     %TARGET%
    echo     DaVinci Resolve kurulu mu?
    pause
    exit /b 1
)

copy /Y "%~dp0Banyo.dctl" "%TARGET%\Banyo.dctl" >nul
if errorlevel 1 (
    echo [!] Kopyalama basarisiz. Yonetici olarak calistirmayi deneyin.
    pause
    exit /b 1
)

echo [OK] Banyo.dctl yuklendi:
echo      %TARGET%\Banyo.dctl
echo.
echo Resolve acizsa: Color sayfasi ^> node'a sag tik ^> LUTs ^> Refresh
pause
