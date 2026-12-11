# SMBF installer for Windows (PowerShell 5.1 or 7). No keys, no admin rights.
#
#   irm https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.ps1 | iex
#   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.ps1))) -Agent claude -Mcp
#   .\install.ps1 [-Agent auto|all|claude|codex|cursor|gemini|copilot|devin] [-Project] [-Mcp] [-Dir DIR] [-Source PATH]
#                 [-Ref TAG_OR_BRANCH] [-Force] [-DryRun]
#
# Same steps and same options as install.sh: the repository goes to %USERPROFILE%\.smbf\app, the skill folder is copied
# to each agent's skills folder, the engine is checked, and with -Mcp a private virtualenv gets the optional MCP SDK from
# PyPI (pip, the one network step besides fetching this repository) and the Claude Code and Codex CLIs' own "mcp add"
# command is run when they are installed; that command writes the agent's MCP setting, this script never edits an agent's
# config file itself. It never asks for a key. -Ref pins what is fetched (a release tag instead of the moving main branch).
# -Dir is checked before anything is removed: not empty, not your home folder, inside your home folder (-Force allows
# another place), not a parent of -Source, and either new, empty, or an existing SMBF install.
param(
  [ValidateSet('auto','all','claude','codex','cursor','gemini','copilot','devin')][string]$Agent = 'auto',
  [switch]$Project, [switch]$Mcp, [switch]$DryRun, [switch]$Force,
  [string]$Dir = '',
  [string]$Source = '',
  [string]$Ref = 'main'
)
$ErrorActionPreference = 'Stop'
# read live, so a test can point USERPROFILE at a temp folder (the automatic $HOME variable is fixed at startup)
$UserHome = if ($env:USERPROFILE) { $env:USERPROFILE } elseif ($env:HOME) { $env:HOME } else { [Environment]::GetFolderPath('UserProfile') }
$RepoUrl = if ($env:SMBF_REPO_URL) { $env:SMBF_REPO_URL } else { 'https://github.com/GameOwerMedia/social-media-bullshit-firewall' }
$Skill = 'social-media-bullshit-firewall'
$DirGiven = $PSBoundParameters.ContainsKey('Dir')
if (-not $Dir -and -not $DirGiven) { $Dir = if ($env:SMBF_APP) { $env:SMBF_APP } else { Join-Path $UserHome '.smbf\app' } }
function Say($m) { Write-Host $m }
function Die($m) { Write-Error "smbf install: $m"; exit 1 }
function Step([scriptblock]$b, [string]$what) { if ($DryRun) { Say "  would run: $what" } else { & $b } }
if ($Ref -notmatch '^[A-Za-z0-9._/-]+$' -or $Ref.StartsWith('-')) { Die '-Ref must be a tag or branch name (letters, digits, . _ - /)' }

# -Dir is validated before anything is removed or written (the folder is replaced on every install)
function Test-Inside([string]$Child, [string]$Parent) { $c = $Child.TrimEnd('\','/') + '\'; $p = $Parent.TrimEnd('\','/') + '\'; $c.StartsWith($p, [StringComparison]::OrdinalIgnoreCase) }
function Get-FileId([string]$Path) {
  if (-not ('SmbfFs' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
public static class SmbfFs {
  [StructLayout(LayoutKind.Sequential)]
  struct INFO { public uint a, b, c, d, e, f, g, Vol, h, i, j, IdHi, IdLo; }
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
  static extern SafeFileHandle CreateFileW(string p, uint acc, uint share, IntPtr sa, uint disp, uint flags, IntPtr tmpl);
  [DllImport("kernel32.dll", SetLastError = true)]
  static extern bool GetFileInformationByHandle(SafeFileHandle h, out INFO info);
  public static string FileId(string p) {
    if (string.IsNullOrEmpty(p)) return null;
    if (p.Length == 2 && p[1] == ':') p += "\\";
    using (var h = CreateFileW(p, 0, 7, IntPtr.Zero, 3, 0x02000000, IntPtr.Zero)) {
      INFO info;
      if (h.IsInvalid || !GetFileInformationByHandle(h, out info)) return null;
      return string.Format("{0:X8}:{1:X8}:{2:X8}", info.Vol, info.IdHi, info.IdLo);
    }
  }
}
'@
  }
  return [SmbfFs]::FileId($Path)
}
function Assert-NoLinks([string]$Target, [string]$Label) {
  $r = [IO.Path]::GetPathRoot($Target).TrimEnd('\','/')
  $cur = $Target
  while ($cur -and $cur -ine $r) {
    try {
      $attr = [IO.File]::GetAttributes($cur)
      if ($attr -band [IO.FileAttributes]::ReparsePoint) {
        if ($cur -ieq $Target) { Die "$Label ($Target) is a link: refusing" }
        Die "$Label ($Target) passes through a link ($cur): refusing"
      }
    } catch [IO.FileNotFoundException], [IO.DirectoryNotFoundException] { }
    $parent = [IO.Path]::GetDirectoryName($cur)
    if (-not $parent) { break }
    $cur = $parent.TrimEnd('\','/')
  }
}
function Copy-Tree([string]$From, [string]$To, [string[]]$Skip = @()) {
  [IO.Directory]::CreateDirectory($To) | Out-Null
  foreach ($f in [IO.Directory]::GetFiles($From)) {
    $n = [IO.Path]::GetFileName($f)
    if ($Skip -contains $n) { continue }
    [IO.File]::Copy($f, [IO.Path]::Combine($To, $n), $true)
  }
  foreach ($d in [IO.Directory]::GetDirectories($From)) {
    $n = [IO.Path]::GetFileName($d)
    if ($Skip -contains $n) { continue }
    Copy-Tree $d ([IO.Path]::Combine($To, $n)) $Skip
  }
}
function Assert-AppDir([string]$Path, [string]$SourcePath) {
  if ([string]::IsNullOrWhiteSpace($Path)) { Die '-Dir (or SMBF_APP) is empty: refusing' }
  if ($Path -match '(^|[\\/])\.\.?([\\/]|$)') { Die "-Dir must not contain . or .. parts: $Path" }
  if ([IO.Path]::DirectorySeparatorChar -ne '\') { Die 'install.ps1 is the Windows installer: on macOS and Linux use install.sh' }
  if ($Path -notmatch '^[A-Za-z]:[\\/]') { Die "-Dir must be a full path with a drive letter, got: $Path" }
  $full = [IO.Path]::GetFullPath($Path).TrimEnd('\','/')
  $root = [IO.Path]::GetPathRoot($full).TrimEnd('\','/')
  if (-not $full -or $full -ieq $root) { Die '-Dir is the root of a drive: refusing' }
  Assert-NoLinks $full '-Dir'
  $home1 = [IO.Path]::GetFullPath($UserHome).TrimEnd('\','/')
  if ($full -ieq $home1) { Die "-Dir is your home folder: refusing (it would be replaced). Choose a new folder, for example $home1\.smbf\app" }
  if (Test-Inside $home1 $full) { Die "-Dir ($full) contains your home folder: refusing" }
  if (-not $Force -and -not (Test-Inside $full $home1)) { Die "-Dir ($full) is outside your home folder; add -Force if you really mean it" }
  if (Test-Path -LiteralPath $full) {
    $item = Get-Item -LiteralPath $full -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { Die "-Dir ($full) is a link: refusing" }
    if (-not $item.PSIsContainer) { Die "-Dir ($full) exists and is not a folder" }
    $any = Get-ChildItem -LiteralPath $full -Force | Select-Object -First 1
    if ($any -and -not (Test-Path -LiteralPath (Join-Path $full "skills\$Skill\SKILL.md"))) { Die "-Dir ($full) is not empty and is not an SMBF install: refusing to replace it. Choose a new or empty folder" }
  }
  if ($SourcePath -and (Test-Path -LiteralPath $SourcePath)) {
    $sp = [IO.Path]::GetFullPath($SourcePath).TrimEnd('\','/')
    if (Test-Inside $sp $full) { Die "-Source ($sp) is inside -Dir ($full): the source would be deleted first" }
    if (Test-Inside $full $sp) { Die "-Dir ($full) is inside -Source ($sp): refusing" }
    $dirId = if (Test-Path -LiteralPath $full) { Get-FileId $full } else { $null }
    if ($dirId) {
      $cur = $sp
      while ($cur) {
        $cid = Get-FileId $cur
        if ($cid -and $cid -eq $dirId) { Die "-Source ($sp) is inside -Dir ($full): the source would be deleted first" }
        $parent = [IO.Path]::GetDirectoryName($cur)
        if (-not $parent -or $parent.TrimEnd('\','/') -ieq $cur) { break }
        $cur = $parent.TrimEnd('\','/')
      }
    }
    $srcId = Get-FileId $sp
    if ($srcId) {
      $cur = $full
      while ($cur) {
        $cid = Get-FileId $cur
        if ($cid -and $cid -eq $srcId) { Die "-Dir ($full) is inside -Source ($sp): refusing" }
        $parent = [IO.Path]::GetDirectoryName($cur)
        if (-not $parent -or $parent.TrimEnd('\','/') -ieq $cur) { break }
        $cur = $parent.TrimEnd('\','/')
      }
    }
    Assert-NoLinks $sp '-Source'
  }
  return $full
}
$Dir = Assert-AppDir $Dir $Source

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
  if (-not (Test-Path -LiteralPath (Join-Path $Source "skills\$Skill\SKILL.md"))) { Die "-Source is not an SMBF checkout: $Source" }
  Step { if (Test-Path -LiteralPath $Dir) { Remove-Item -LiteralPath $Dir -Recurse -Force }; Copy-Tree (Get-Item -LiteralPath $Source -Force).FullName $Dir @('.git','__pycache__','.pytest_cache') } "copy $Source to $Dir"
} elseif (Get-Command git -ErrorAction SilentlyContinue) {
  if (Test-Path -LiteralPath (Join-Path $Dir '.git')) {
    if ($Ref -eq 'main') { Step { git -C $Dir pull --ff-only --quiet } "git -C $Dir pull --ff-only" }
    else { Step { git -C $Dir fetch --depth 1 --quiet origin $Ref; git -C $Dir checkout --quiet FETCH_HEAD } "git -C $Dir fetch --depth 1 origin $Ref, then check it out" }
  }
  else { Step { if (Test-Path -LiteralPath $Dir) { Remove-Item -LiteralPath $Dir -Recurse -Force }; [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Dir)) | Out-Null; git clone --depth 1 --quiet --branch $Ref $RepoUrl $Dir } "git clone --depth 1 --branch $Ref $RepoUrl $Dir" }
} else {
  Step { $zip = Join-Path ([IO.Path]::GetTempPath()) 'smbf-main.zip'; $tmp = Join-Path ([IO.Path]::GetTempPath()) ('smbf-' + [guid]::NewGuid())
         Invoke-WebRequest "$RepoUrl/archive/$Ref.zip" -OutFile $zip; Expand-Archive $zip $tmp
         if (Test-Path -LiteralPath $Dir) { Remove-Item -LiteralPath $Dir -Recurse -Force }
         Copy-Tree (Get-ChildItem -LiteralPath $tmp | Select-Object -First 1).FullName $Dir; Remove-Item -LiteralPath $zip, $tmp -Recurse -Force } "download $RepoUrl/archive/$Ref.zip"
}
$Src = Join-Path $Dir "skills\$Skill"
if (-not $DryRun -and -not (Test-Path -LiteralPath (Join-Path $Src 'SKILL.md'))) { Die "the skill folder is missing in $Dir" }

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
  Step { [IO.Directory]::CreateDirectory($d) | Out-Null; $t = Join-Path $d $Skill; if (Test-Path -LiteralPath $t) { Remove-Item -LiteralPath $t -Recurse -Force }; Copy-Tree $Src $t } "copy $Src to $d\$Skill"
}

# 3. check the engine
$Smbf = Join-Path $Src 'scripts\smbf.py'
if (-not $DryRun) {
  $v = Invoke-Py @($Smbf, '--version'); if ($LASTEXITCODE -ne 0) { Die 'the engine did not start' }
  Say "SMBF: engine ok ($v)"
  # the module rule packs (scripts\rules\*.json) travel with the scripts: check they arrived, and that the modules start
  foreach ($a in $targets) {
    $dd = SkillsDir $a
    if (-not (Test-Path -LiteralPath (Join-Path $dd "$Skill\scripts\rules\money-claims.json"))) { Die "the rule packs did not arrive in $dd\$Skill\scripts\rules" }
  }
  $null = Invoke-Py @($Smbf, 'modules', '--json'); if ($LASTEXITCODE -ne 0) { Die 'the modules did not start' }
  Say 'SMBF: modules ok (rule packs installed)'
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
