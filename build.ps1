# Builds fang.exe on Windows from the C seed, then has it rebuild itself. Needs zig in PATH: winget install zig.zig
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$flags = "-x c -O1 -std=gnu11 -w -fwrapv -fno-math-errno -fno-stack-protector -fno-strict-aliasing -fno-sanitize=undefined -DFANG_STRICT -ffp-contract=off".Split(" ")
$libs = "-lws2_32 -ladvapi32 -lshell32 -Wl,--stack,16777216".Split(" ")
Write-Output "1/3 seed"
zig cc @flags bootstrap/fang.c -o seed.exe @libs
if ($LASTEXITCODE) { exit 1 }
Write-Output "2/3 the seed compiles the current source"
./seed.exe build --release src/main.fang -o fang.exe
if ($LASTEXITCODE) { exit 1 }
Write-Output "3/3 checking the fixed point"
cmd /c "seed.exe emit-c src/main.fang > a.c && fang.exe emit-c src/main.fang > b.c && fc /b a.c b.c > nul"
if ($LASTEXITCODE) { Write-Output "the two compilers differ"; exit 1 }
Remove-Item seed.exe, seed.pdb, a.c, b.c -ErrorAction SilentlyContinue
Write-Output "ok: fang.exe"
