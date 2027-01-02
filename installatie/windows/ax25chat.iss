; =============================================================================
;  AX25Chat - Windows-installer (Inno Setup 6)
;
;  Wordt gebouwd door GitHub Actions (.github/workflows/windows.yml), na PyInstaller.
;  Met de hand:  iscc /DVersie=0.1 installatie\windows\ax25chat.iss   (vanuit de hoofdmap van de repo)
;
;  Installeert per gebruiker (geen beheerdersrechten nodig) in %LOCALAPPDATA%\Programs\AX25Chat:
;    AX25Chat.exe + _internal\   het programma (Python, pywebview, de AX25Chat-code)
;    direwolf\                   Direwolf (modem, GPLv2) - github.com/wb2osz/direwolf
;    hamlib\                     rigctl/rigctld (CAT, LGPL) - github.com/Hamlib/Hamlib
;  Instellingen staan apart in %APPDATA%\AX25Chat en blijven bij bijwerken en verwijderen bewaard.
; =============================================================================

#ifndef Versie
  #define Versie "0.0-test"
#endif

[Setup]
AppId={{6E0B5D2A-7C1F-4B7E-9C2D-5A2C4A7B0001}
AppName=AX25Chat
AppVersion={#Versie}
AppVerName=AX25Chat {#Versie}
AppPublisher=PD3PAM
AppPublisherURL=https://github.com/ieddev/AX25Chat
AppSupportURL=https://github.com/ieddev/AX25Chat/blob/main/docs/PROCEDURE.md
DefaultDirName={autopf}\AX25Chat
DefaultGroupName=AX25Chat
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\uitvoer
OutputBaseFilename=AX25Chat-setup-{#Versie}
SetupIconFile=ax25chat.ico
UninstallDisplayIcon={app}\AX25Chat.exe
LicenseFile=..\..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
; De taal van Windows (net als AX25Chat zelf). Alleen als dat geen Nederlands, Duits of Engels is, vraagt de installer het.
; Bijwerken vanuit AX25Chat geeft de gekozen taal mee met /LANG=.
ShowLanguageDialog=auto

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[CustomMessages]
nl.Bureaublad=Pictogram op het bureaublad
en.Bureaublad=Icon on the desktop
de.Bureaublad=Symbol auf dem Desktop
nl.Extra=Extra:
en.Extra=Extra:
de.Extra=Extra:
nl.InBrowser=AX25Chat (in de browser)
en.InBrowser=AX25Chat (in the browser)
de.InBrowser=AX25Chat (im Browser)
nl.Verwijderen=AX25Chat verwijderen
en.Verwijderen=Uninstall AX25Chat
de.Verwijderen=AX25Chat deinstallieren
nl.NuStarten=AX25Chat nu starten
en.NuStarten=Start AX25Chat now
de.NuStarten=AX25Chat jetzt starten

[InstallDelete]
; Snelkoppelingen in een andere taal van een vorige installatie
Type: files; Name: "{group}\AX25Chat (in de browser).lnk"
Type: files; Name: "{group}\AX25Chat (in the browser).lnk"
Type: files; Name: "{group}\AX25Chat (im Browser).lnk"
Type: files; Name: "{group}\AX25Chat verwijderen.lnk"
Type: files; Name: "{group}\Uninstall AX25Chat.lnk"
Type: files; Name: "{group}\AX25Chat deinstallieren.lnk"

[Tasks]
Name: "bureaublad"; Description: "{cm:Bureaublad}"; GroupDescription: "{cm:Extra}"

[Files]
Source: "..\..\dist\AX25Chat\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\AX25Chat"; Filename: "{app}\AX25Chat.exe"
Name: "{group}\{cm:InBrowser}"; Filename: "{app}\AX25Chat.exe"; Parameters: "--browser"
Name: "{group}\{cm:Verwijderen}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\AX25Chat"; Filename: "{app}\AX25Chat.exe"; Tasks: bureaublad

[Run]
Filename: "{app}\AX25Chat.exe"; Description: "{cm:NuStarten}"; Flags: nowait postinstall skipifsilent
