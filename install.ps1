# SMBF installer for Windows (PowerShell 5.1 or 7). No keys, no admin rights, no network beyond fetching this repository.
#
#   irm https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.ps1 | iex
#   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.ps1))) -Agent claude -Mcp
#   .\install.ps1 [-Agent auto|all|claude|codex|cursor|gemini|copilot|devin] [-Project] [-Mcp] [-Dir DIR] [-Source PATH] [-DryRun]
#
# Same steps and same options as install.sh: the repository goes to %USERPROFILE%\.smbf\app, the skill folder is copied
# to each agent's skills folder, the engine is checked, and with -Mcp a private virtualenv gets the optional MCP SDK and
# the stdio server is registered with the Claude Code and Codex CLIs when they are installed. It never edits an agent's
# config file and never asks for a key.
param(
  [ValidateSet('auto','all','claude','codex','cursor','gemini','copilot','devin')][string]$Agent = 'auto',
  [switch]$Project, [switch]$Mcp, [switch]$DryRun,
  [string]$Dir = '',
  [string]$Source = ''
)
$ErrorActionPreference = 'Stop'
# read live, so a test can point USERPROFILE at a temp folder (the automatic $HOME variable is fixed at startup)
$UserHome = if ($env:USERPROFILE) { $env:USERPROFILE } elseif ($env:HOME) { $env:HOME } else { [Environment]::GetFolderPath('UserProfile') }
$RepoUrl = if ($env:SMBF_REPO_URL) { $env:SMBF_REPO_URL } else { 'https://github.com/GameOwerMedia/social-media-bullshit-firewall' }
$Skill = 'social-media-bullshit-firewall'
if (-not $Dir) { $Dir = if ($env:SMBF_APP) { $env:SMBF_APP } else { Join-Path $UserHome '.smbf\app' } }
function Say($m) { Write-Host $m }
function Die($m) { Write-Error "smbf install: $m"; exit 1 }
function Step([scriptblock]$b, [string]$what) { if ($DryRun) { Say "  would run: $what" } else { & $b } }

# Python 3.11+ (the Windows Store stub is rejected because it does not run)
$Py = $null
foreach ($c in @(@('py','-3'), @('python'), @('python3'))) {
  $exe = Get-Command $c[0] -ErrorAction SilentlyContinue
  if (-not $exe) { continue }
  $extra = @($c | Select-Object -Skip 1)
  try {
    & $exe.Source @extra -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>$null
    if ($LASTEXITCODE -eq 0) { $Py = @($exe.Source) + $extra; break }
  } catch { }
}
if (-not $Py) { Die 'Python 3.11 or newer is required (python --version)' }
function Invoke-Py([string[]]$a) { $e = @($Py | Select-Object -Skip 1); & $Py[0] @e @a }

# 1. the repository
Say "SMBF: repository -> $Dir"
if ($Source) {
  if (-not (Test-Path (Join-Path $Source "skills\$Skill\SKILL.md"))) { Die "-Source is not an SMBF checkout: $Source" }
  Step { if (Test-Path $Dir) { Remove-Item -Recurse -Force $Dir }; New-Item -ItemType Directory -Force $Dir | Out-Null
         Get-ChildItem -Force $Source | Where-Object { $_.Name -notin '.git','__pycache__','.pytest_cache' } | Copy-Item -Recurse -Force -Destination $Dir } "copy $Source to $Dir"
} elseif (Get-Command git -ErrorAction SilentlyContinue) {
  if (Test-Path (Join-Path $Dir '.git')) { Step { git -C $Dir pull --ff-only --quiet } "git -C $Dir pull --ff-only" }
  else { Step { if (Test-Path $Dir) { Remove-Item -Recurse -Force $Dir }; New-Item -ItemType Directory -Force (Split-Path $Dir) | Out-Null; git clone --depth 1 --quiet $RepoUrl $Dir } "git clone --depth 1 $RepoUrl $Dir" }
} else {
  Step { $zip = Join-Path ([IO.Path]::GetTempPath()) 'smbf-main.zip'; $tmp = Join-Path ([IO.Path]::GetTempPath()) ('smbf-' + [guid]::NewGuid())
         Invoke-WebRequest "$RepoUrl/archive/refs/heads/main.zip" -OutFile $zip; Expand-Archive $zip $tmp
         if (Test-Path $Dir) { Remove-Item -Recurse -Force $Dir }; New-Item -ItemType Directory -Force $Dir | Out-Null
         Copy-Item -Recurse -Force (Join-Path (Get-ChildItem $tmp | Select-Object -First 1).FullName '*') $Dir; Remove-Item -Recurse -Force $zip, $tmp } "download $RepoUrl/archive/refs/heads/main.zip"
}
$Src = Join-Path $Dir "skills\$Skill"
if (-not $DryRun -and -not (Test-Path (Join-Path $Src 'SKILL.md'))) { Die "the skill folder is missing in $Dir" }

# 2. the skill folder per agent (user level; with -Project, in the current directory)
$Base = if ($Project) { (Get-Location).Path } else { $UserHome }
function SkillsDir($a) {
  switch ($a) {
    'claude'  { Join-Path $Base '.claude\skills' }
    { $_ -in 'codex','generic' } { Join-Path $Base '.agents\skills' }
    'cursor'  { Join-Path $Base '.cursor\skills' }
    'gemini'  { Join-Path $Base '.gemini\skills' }
    'copilot' { if ($Project) { Join-Path $Base '.github\skills' } else { Join-Path $UserHome '.copilot\skills' } }
    'devin'   { if ($Project) { Join-Path $Base '.devin\skills' } else { Join-Path $UserHome '.config\devin\skills' } }
  }
}
function Present($a) {
  $p = switch ($a) { 'claude' { '.claude' } 'codex' { '.codex' } 'cursor' { '.cursor' } 'gemini' { '.gemini' } 'copilot' { '.copilot' } 'devin' { '.config\devin' } }
  Test-Path (Join-Path $UserHome $p)
}
$all = 'claude','codex','cursor','gemini','copilot','devin'
$targets = switch ($Agent) {
  'all' { $all }
  'auto' { $found = @($all | Where-Object { Present $_ }); if ($found.Count) { $found } else { Say 'SMBF: no agent folder found; using the shared ~\.agents\skills (Codex, Cursor, Gemini CLI and Devin read it)'; @('generic') } }
  default { @($Agent) }
}
$done = @()
foreach ($a in $targets) {
  $d = SkillsDir $a
  if ($done -contains $d) { continue }
  $done += $d
  Say "SMBF: skill ($a) -> $d\$Skill"
  Step { New-Item -ItemType Directory -Force $d | Out-Null; $t = Join-Path $d $Skill; if (Test-Path $t) { Remove-Item -Recurse -Force $t }; Copy-Item -Recurse -Force $Src $t } "copy $Src to $d\$Skill"
}

# 3. check the engine
$Smbf = Join-Path $Src 'scripts\smbf.py'
if (-not $DryRun) {
  $v = Invoke-Py @($Smbf, '--version'); if ($LASTEXITCODE -ne 0) { Die 'the engine did not start' }
  Say "SMBF: engine ok ($v)"
}

# 4. optional MCP server
$Server = @($Py)
if ($Mcp) {
  $Venv = if ($env:SMBF_VENV) { $env:SMBF_VENV } else { Join-Path $UserHome '.smbf\venv' }
  Say "SMBF: MCP SDK in a private virtualenv -> $Venv"
  Step { Invoke-Py @('-m','venv',$Venv); & (Join-Path $Venv 'Scripts\python.exe') -m pip install --quiet 'mcp>=1.2' } "python -m venv $Venv; pip install mcp"
  $Server = @((Join-Path $Venv 'Scripts\python.exe'))
  foreach ($cli in 'claude','codex') {
    if (Get-Command $cli -ErrorAction SilentlyContinue) { Step { & $cli mcp add smbf -- $Server[0] $Smbf mcp } "$cli mcp add smbf -- $($Server[0]) $Smbf mcp" }
  }
  if (-not $DryRun) { & $Server[0] $Smbf mcp --list | Out-Null; if ($LASTEXITCODE -eq 0) { Say 'SMBF: MCP tools ok' } }
}

Say ''
Say "SMBF is installed. Try:  $($Py -join ' ') `"$Smbf`" check --offline --text `"Unemployment rose to 12% in November.`""
Say "MCP server command:     $($Server -join ' ') `"$Smbf`" mcp   (needs the MCP SDK; rerun with -Mcp)"
Say 'Optional second judge:   $env:SMBF_JUDGE_A = "anthropic:<model>"; $env:SMBF_JUDGE_B = "openai:<model>" (keys from your environment only)'
