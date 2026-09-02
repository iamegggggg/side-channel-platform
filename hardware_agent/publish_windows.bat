@echo off
REM 只有「你」需要跑這個一次，用來把 HardwareAgent 打包成一支不需要
REM 安裝 .NET SDK 就能執行的 .exe。之後把 publish\HardwareAgent.exe
REM 傳給組員，他們直接雙擊就能跑，不用裝任何東西（除了系統管理員權限）。

echo 正在打包 HardwareAgent 成單一 .exe（第一次需要下載相依套件，請耐心等待）...
dotnet publish -c Release -r win-x64 --self-contained true ^
    -p:PublishSingleFile=true ^
    -p:IncludeNativeLibrariesForSelfExtract=true ^
    -o publish

echo ============================================
echo   完成！exe 在 hardware_agent\publish\HardwareAgent.exe
echo   把這個檔案傳給組員就好，他們不用裝 .NET SDK。
echo   （雙擊執行時一樣要「以系統管理員身分執行」）
echo ============================================
pause
