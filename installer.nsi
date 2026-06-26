!include MUI2.nsh

Name "GhostTraxPlayer"
OutFile "GhostTraxPlayer_Setup.exe"
InstallDir "$LOCALAPPDATA\GhostTraxPlayer"
RequestExecutionLevel user

!define MUI_ABORTWARNING
!define MUI_ICON "src\assets\icons\ghosttrax-player.ico"
!define MUI_UNICON "src\assets\icons\ghosttrax-player.ico"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_WELCOME
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "English"

Section "Install"
    SetOutPath "$INSTDIR"
    File /r "dist\GhostTraxPlayer.exe"

    CreateShortcut "$DESKTOP\GhostTraxPlayer.lnk" "$INSTDIR\GhostTraxPlayer.exe" "" "$INSTDIR\GhostTraxPlayer.exe" 0

    WriteUninstaller "$INSTDIR\Uninstall.exe"

    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GhostTraxPlayer" "DisplayName" "GhostTraxPlayer"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GhostTraxPlayer" "UninstallString" "$\"$INSTDIR\Uninstall.exe$\""
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GhostTraxPlayer" "InstallLocation" "$INSTDIR"
SectionEnd

Section "Uninstall"
    Delete "$INSTDIR\GhostTraxPlayer.exe"
    Delete "$INSTDIR\Uninstall.exe"
    Delete "$DESKTOP\GhostTraxPlayer.lnk"
    RMDir "$INSTDIR"

    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GhostTraxPlayer"
SectionEnd
