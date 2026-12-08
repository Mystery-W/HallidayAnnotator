@echo off
setlocal
cd /d "%~dp0"
if defined CONDA_PREFIX if exist "%CONDA_PREFIX%\python.exe" if /I "%CONDA_DEFAULT_ENV%"=="NLP" (
  "%CONDA_PREFIX%\python.exe" -B -X utf8 webapp.py --open
  goto :done
)
if defined CONDA_EXE if exist "%CONDA_EXE%" (
  "%CONDA_EXE%" run --no-capture-output -n NLP python -B -X utf8 webapp.py --open
  goto :done
)
where conda >nul 2>nul
if not errorlevel 1 (
  call conda run --no-capture-output -n NLP python -B -X utf8 webapp.py --open
  goto :done
)
for %%D in ("%USERPROFILE%\anaconda3" "%USERPROFILE%\miniconda3" "%LOCALAPPDATA%\anaconda3" "%ProgramData%\anaconda3" "D:\Anaconda3") do (
  if exist "%%~D\envs\NLP\python.exe" (
    "%%~D\envs\NLP\python.exe" -B -X utf8 webapp.py --open
    goto :done
  )
)
python -B -X utf8 webapp.py --open
:done
if errorlevel 1 (
  echo Use an Anaconda Prompt with the project's NLP environment, then run python webapp.py --open.
  pause
)

