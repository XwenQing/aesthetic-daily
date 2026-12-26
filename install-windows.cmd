@echo off
setlocal EnableExtensions DisableDelayedExpansion
if not defined USERPROFILE goto failure
set "SRC=%~dp0skills\aesthetic-daily"
set "DST=%USERPROFILE%\.agents\skills\aesthetic-daily"
set "FILES=SKILL.md agents\openai.yaml references\artists.md references\eagle.md references\scoring.md references\search.md references\workflow.md scripts\check.py scripts\weekly.py scripts\weekly_view.py references\weekly-review.md references\weekly-view.html"
if exist "%DST%" goto exists
if exist "%USERPROFILE%\.codex\skills\aesthetic-daily" goto exists
for %%F in (%FILES%) do if not exist "%SRC%\%%F" goto failure
mkdir "%DST%" || goto failure
for %%D in (agents references scripts) do mkdir "%DST%\%%D" || goto failure
for %%F in (%FILES%) do (
    copy /b "%SRC%\%%F" "%DST%\%%F" >nul || goto failure
)
echo Installed aesthetic-daily. Try $aesthetic-daily in Codex.
if not defined CI pause
exit /b 0

:exists
echo A skill with the same name exists. No files were overwritten. See README.md.
if not defined CI pause
exit /b 2

:failure
echo Could not finish installation. Extract the complete ZIP and check user-folder access.
if not defined CI pause
exit /b 1
