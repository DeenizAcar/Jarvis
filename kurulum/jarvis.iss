; Jarvis PC kurulumu. Derleme: kurulum\derle.ps1 (Surum ve Kaynak oradan gelir).
; Küçük kurulum dosyası: Jarvis + uv içinde, Python ve paketler kurarken iner (kur.ps1). Paketler açılınca 2,4 GB,
; GitHub'da tek dosya sınırı 2 GB. PyInstaller değil: kod alt süreçleri "python -m jarvis…" diye açıyor.
#ifndef Surum
  #error derle.ps1 ile derle
#endif
#ifndef Masaustu
  #define Masaustu "{autodesktop}"
#endif

[Setup]
AppId={{6C0B7E52-6E0B-4E0E-9C1C-4B7A2F0D9A31}
AppName=Jarvis
AppVersion={#Surum}
AppPublisher=Deniz Acar
DefaultDirName={localappdata}\Programs\Jarvis
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputBaseFilename=Jarvis-Kurulum-{#Surum}
SetupIconFile={#Kaynak}\kurulum\jarvis.ico
UninstallDisplayIcon={app}\kurulum\jarvis.ico
InfoBeforeFile={#Kaynak}\kurulum\once.txt
InfoAfterFile={#Kaynak}\kurulum\sonraki-adimlar.txt
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=no

[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "masaustu"; Description: "Masaüstüne kısayol koy"
Name: "otobaslat"; Description: "Bilgisayar açılınca arka planda başlat (pencere açılmaz, mikrofon dinler)"; Flags: unchecked

[InstallDelete]
; Güncellemede eski sürümden kalan kod karışmasın. Ayar (config.toml) ve hafıza (server\data) burada değil.
Type: filesandordirs; Name: "{app}\server\jarvis"
Type: filesandordirs; Name: "{app}\hud"
Type: filesandordirs; Name: "{app}\scripts"

[Files]
Source: "{#Kaynak}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#Kaynak}\kurulum\durdur.ps1"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\Jarvis\Jarvis"; Filename: "{app}\server\.venv\Scripts\jarvis-service.exe"; Parameters: "--hud"; WorkingDir: "{app}\server"; IconFilename: "{app}\kurulum\jarvis.ico"
Name: "{autoprograms}\Jarvis\Jarvis'i durdur"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{app}\kurulum\durdur.ps1"" -Kok ""{app}"""; IconFilename: "{app}\kurulum\jarvis.ico"
Name: "{autoprograms}\Jarvis\Telefonu eşleştir"; Filename: "{cmd}"; Parameters: "/k "".venv\Scripts\jarvis-pair.exe"""; WorkingDir: "{app}\server"; IconFilename: "{app}\kurulum\jarvis.ico"
Name: "{autoprograms}\Jarvis\Claude anahtarını kaydet"; Filename: "{cmd}"; Parameters: "/k "".venv\Scripts\python.exe"" -m jarvis.setup_credentials claude_oauth_token --pano"; WorkingDir: "{app}\server"; IconFilename: "{app}\kurulum\jarvis.ico"
Name: "{autoprograms}\Jarvis\Jarvis ayarları"; Filename: "{sys}\notepad.exe"; Parameters: """{app}\server\config.toml"""
Name: "{autoprograms}\Jarvis\Sonraki adımlar"; Filename: "{app}\kurulum\sonraki-adimlar.txt"
Name: "{#Masaustu}\Jarvis"; Filename: "{app}\server\.venv\Scripts\jarvis-service.exe"; Parameters: "--hud"; WorkingDir: "{app}\server"; IconFilename: "{app}\kurulum\jarvis.ico"; Tasks: masaustu; Check: MasaustuBos
Name: "{userstartup}\Jarvis"; Filename: "{app}\server\.venv\Scripts\jarvis-service.exe"; Parameters: "--login"; WorkingDir: "{app}\server"; IconFilename: "{app}\kurulum\jarvis.ico"; Tasks: otobaslat

[Run]
Filename: "{app}\server\.venv\Scripts\jarvis-service.exe"; Parameters: "--hud"; WorkingDir: "{app}\server"; Description: "Jarvis'i şimdi aç"; Flags: postinstall nowait skipifsilent; Check: PaketlerTamam

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\kurulum\durdur.ps1"" -Kok ""{app}"""; Flags: runhidden; RunOnceId: "durdur"

[UninstallDelete]
; Kurulumdan sonra oluşanlar. server\data ve config.toml sorulmadan silinmez (aşağıda).
Type: filesandordirs; Name: "{app}\server\.venv"
Type: filesandordirs; Name: "{app}\server\jarvis"
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\.uv-onbellek"

[Code]
var
  Tamam: Boolean;

function PaketlerTamam: Boolean;
begin
  Result := Tamam;
end;

{ Masaüstünde zaten "Jarvis" kısayolu varsa (Jarvis.bat'ınki ya da eski kurulumunki) üstüne yazma: yoksa kaldırırken o da silinir. }
function MasaustuBos: Boolean;
begin
  Result := not FileExists(ExpandConstant('{#Masaustu}\Jarvis.lnk'));
end;

function PowerShell(Betik, Parametre: String; Goster: Integer): Integer;
begin
  if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -ExecutionPolicy Bypass -File "' + Betik + '" ' + Parametre, '', Goster, ewWaitUntilTerminated, Result) then
    Result := -1;
end;

{ Kaynak kod klasörünün (git) üstüne kurulursa [InstallDelete] commit'lenmemiş işi siler: izin verme. }
function KlasorHatasi(Klasor: String): String;
begin
  Result := '';
  if DirExists(AddBackslash(Klasor) + '.git') or FileExists(AddBackslash(Klasor) + '.git') then
    Result := 'Bu klasörde Jarvis''in kaynak kodu var. Kurulum üstüne yazmasın diye başka bir klasör seç.';
end;

function NextButtonClick(Sayfa: Integer): Boolean;
var
  Hata: String;
begin
  Result := True;
  if Sayfa = wpSelectDir then
  begin
    Hata := KlasorHatasi(WizardDirValue);
    if Hata <> '' then
    begin
      SuppressibleMsgBox(Hata, mbError, MB_OK, IDOK);
      Result := False;
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := KlasorHatasi(ExpandConstant('{app}'));
  if (Result = '') and DirExists(ExpandConstant('{app}\server\.venv')) then
  begin
    ExtractTemporaryFile('durdur.ps1');
    if PowerShell(ExpandConstant('{tmp}\durdur.ps1'), '-Kok "' + ExpandConstant('{app}') + '"', SW_HIDE) <> 0 then
      Result := 'Çalışan Jarvis kapatılamadı. Başlat menüsünden "Jarvis''i durdur"u açıp yeniden dene.';
  end;
end;

procedure CurStepChanged(Adim: TSetupStep);
var
  Goster: Integer;
  Parametre: String;
begin
  if Adim <> ssPostInstall then
    exit;
  Goster := SW_SHOWNORMAL;
  if WizardSilent then
    Goster := SW_HIDE;
  Parametre := '-Kok "' + ExpandConstant('{app}') + '"';
  if ExpandConstant('{param:onbellek|}') <> '' then
    Parametre := Parametre + ' -Onbellek "' + ExpandConstant('{param:onbellek|}') + '"';
  repeat
    WizardForm.StatusLabel.Caption := 'Python ve paketler indiriliyor (açılan pencereyi kapatma)…';
    Tamam := PowerShell(ExpandConstant('{app}\kurulum\kur.ps1'), Parametre, Goster) = 0;
    if Tamam then
      exit;
  until SuppressibleMsgBox('Gerekli parçalar indirilemedi. İnternet bağlantını kontrol edip yeniden dene.' + #13#10#13#10 +
    'İptal edersen Jarvis açılmaz; kurulumu sonra yeniden çalıştırman yeter, inenler korunur.', mbError, MB_RETRYCANCEL, IDCANCEL) <> IDRETRY;
end;

{ Sessiz kurulumda da belli olsun: parçalar inmediyse 1. }
function GetCustomSetupExitCode: Integer;
begin
  Result := 0;
  if not Tamam then
    Result := 1;
end;

procedure CurUninstallStepChanged(Adim: TUninstallStep);
var
  Sunucu: String;
begin
  if Adim <> usPostUninstall then
    exit;
  Sunucu := ExpandConstant('{app}\server');
  if DirExists(Sunucu + '\data') or FileExists(Sunucu + '\config.toml') then
    if SuppressibleTaskDialogMsgBox('Hafıza ve ayarlar da silinsin mi?',
        'Silinecekler: sohbet geçmişi, hatırlananlar, hatırlatmalar, ders kayıtları, telefon eşleşmesi ve config.toml.' + #13#10 + Sunucu + #13#10#13#10 +
        'Geri alınamaz. Kalırsa Jarvis''i yeniden kurunca kaldığı yerden devam eder.',
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2, ['Sil', 'Kalsın'], 0, IDNO) = IDYES then
    begin
      DelTree(Sunucu + '\data', True, True, True);
      DeleteFile(Sunucu + '\config.toml');
      RemoveDir(Sunucu);
      RemoveDir(ExpandConstant('{app}'));
    end;
end;
