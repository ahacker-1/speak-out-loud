@echo off
setlocal

for /f "usebackq delims=" %%K in (`powershell -NoProfile -Command "$s = Read-Host 'Paste OpenAI API key' -AsSecureString; $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s); try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }"`) do set "OPENAI_KEY=%%K"

if "%OPENAI_KEY%"=="" (
  echo No key entered.
  exit /b 1
)

setx OPENAI_API_KEY "%OPENAI_KEY%" >nul
echo OpenAI API key saved to your Windows user environment.
echo Close and reopen any existing terminal before running run.cmd.
