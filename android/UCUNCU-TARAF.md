# Üçüncü taraf kod

## Open Ultron (Apache License 2.0)
Copyright 2026 Nitish (https://github.com/codeWithNitish01). OpenJarvis (https://github.com/open-jarvis/OpenJarvis) üzerine kurulu.
Lisans: http://www.apache.org/licenses/LICENSE-2.0

Uyarlanan dosyalar (hepsi değiştirildi: Türkçe, beyin PC'de, ek güvenlik kuralları):
- `pilot/PilotKurallari.kt` ← `PilotRules.kt`; talimatı `server/jarvis/modules/telefon.py` içinde
- `pilot/PilotService.kt`, `res/xml/pilot.xml` ← `PilotService.kt`, `pilot.xml`
- `phone/Gemma.kt` ← `BrainPlugin.kt` (yalnız Gemma bölümü); model Google'ın Gemma 4 E2B'si (Apache 2.0), telefona Deniz indirir
- `scripts/ocr.ps1` ← `ocr.ps1`
- `server/jarvis/agent/winio.py` `bring_to_front` ← `desktop_control.py` `focus`
- `phone/Telefon.kt` ← `CommandPlugin.kt` (Vikas Kashyap'ın telefon uygulamasından, https://github.com/vikas-kashyap97)

## OpenPhoneUse (MIT)
Open Ultron'un Pilot'u pencere okuma ve dokunma yedeğini https://github.com/joungminsung/OpenPhoneUse projesinden alıyor.

MIT License. Copyright (c) 2026 joungminsung

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files
(the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge,
publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR
ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH
THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
