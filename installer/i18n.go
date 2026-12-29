package main

// language index: 0 en, 1 pl, 2 de, 3 ru, 4 et
var langNames = [5]string{"English", "Polski", "Deutsch", "Русский", "Eesti"}
var lang = 0

type S [5]string

func (s S) t() string {
	if s[lang] != "" {
		return s[lang]
	}
	return s[0]
}

var ui = map[string]S{
	"folder":     {"World of Tanks game folder", "Folder gry World of Tanks", "World of Tanks-Spielordner", "Папка игры World of Tanks", "World of Tanksi mängukaust"},
	"browse":     {"Browse...", "Przeglądaj...", "Durchsuchen...", "Обзор...", "Sirvi..."},
	"reticle":    {"Reticle", "Celownik", "Zielkreis", "Прицел", "Sihik"},
	"retStd":     {"Standard Game Reticle", "Standardowy celownik gry", "Standardzielkreis des Spiels", "Стандартный прицел игры", "Mängu standardsihik"},
	"retBrs":     {"BRS (Better Reticle Size)", "BRS (rozmiar celownika)", "BRS (Zielkreisgröße)", "BRS (размер прицела)", "BRS (sihiku suurus)"},
	"retNote":    {"BRS only changes the displayed reticle size. The game still controls aiming, gun dispersion, and shot outcomes.", "BRS zmienia tylko wyświetlany rozmiar celownika. Gra nadal kontroluje celowanie, rozrzut i wyniki strzałów.", "BRS ändert nur die angezeigte Zielkreisgröße. Zielen, Streuung und Schussergebnisse steuert weiterhin das Spiel.", "BRS меняет только отображаемый размер прицела. Прицеливание, разброс и результат выстрела по-прежнему определяет игра.", "BRS muudab ainult kuvatava sihiku suurust. Sihtimist, hajuvust ja laskude tulemusi juhib endiselt mäng."},
	"mods":       {"Select mods", "Wybierz mody", "Mods auswählen", "Выберите моды", "Vali moodulid"},
	"details":    {"Module details", "Informacje o module", "Moduldetails", "Описание модуля", "Mooduli kirjeldus"},
	"pickMod":    {"Select a mod to see what it does.", "Wybierz mod, aby przeczytać opis.", "Wähle einen Mod, um seine Beschreibung zu sehen.", "Выберите мод, чтобы прочитать описание.", "Kirjelduse lugemiseks vali moodul."},
	"preview":    {"View preview", "Podgląd", "Vorschau", "Предпросмотр", "Eelvaade"},
	"sizeCol":    {"Size and color", "Rozmiar i kolor", "Größe und Farbe", "Размер и цвет", "Suurus ja värv"},
	"whatsNew":   {"What's new", "Co nowego", "Was ist neu?", "Что нового", "Mis on uut?"},
	"licHead":    {"Personal use license", "Licencja do użytku osobistego", "Lizenz zur persönlichen Nutzung", "Лицензия для личного использования", "Isikliku kasutuse litsents"},
	"lic1":       {"Personal, non-commercial gameplay only.", "Tylko do osobistej gry w celach niekomercyjnych.", "Nur für persönliches, nicht kommerzielles Spielen.", "Только для личного некоммерческого использования.", "Ainult isiklikuks, mitteäriliseks mängimiseks."},
	"lic2":       {"Sharing, uploading or selling the pack, or reusing original L4mp content in another modpack, requires prior written permission.", "Udostępnianie, publikowanie lub sprzedaż pakietu oraz ponowne użycie oryginalnych treści L4mp w innym modpacku wymagają uprzedniej pisemnej zgody.", "Weitergabe, Upload oder Verkauf des Pakets sowie die Wiederverwendung eigener L4mp-Inhalte in einem anderen Modpack erfordern eine vorherige schriftliche Genehmigung.", "Распространение, публикация и продажа пакета, а также использование материалов L4mp в другом модпаке требуют предварительного письменного разрешения.", "Paki jagamiseks, üleslaadimiseks või müümiseks ning L4mp originaalsisu kasutamiseks teises modpackis on vaja eelnevat kirjalikku luba."},
	"lic3":       {"Third-party components follow their own licenses.", "Elementy innych autorów podlegają własnym licencjom.", "Für Komponenten Dritter gelten deren eigene Lizenzen.", "Компоненты сторонних авторов распространяются по собственным лицензиям.", "Kolmandate osapoolte moodulitele kehtivad nende endi litsentsid."},
	"readLic":    {"Read full license", "Przeczytaj licencję", "Lizenz lesen", "Читать лицензию", "Loe täislitsentsi"},
	"hpColors":   {"HP bar colors", "Kolory pasków PW", "Farben der SP-Leisten", "Цвета полос прочности", "HP-ribade värvid"},
	"hpStd":      {"Standard (muted green / red)", "Standard (stonowana zieleń / czerwień)", "Standard (gedecktes Grün / Rot)", "Стандарт (приглушённый зелёный / красный)", "Tavaline (mahe roheline / punane)"},
	"hpCb":       {"Colorblind (blue / orange)", "Dla daltonistów (niebieski / pomarańczowy)", "Farbenblind (Blau / Orange)", "Для дальтоников (синий / оранжевый)", "Värvipimedatele (sinine / oranž)"},
	"zoomMax":    {"Zoom Out maximum distance", "Maksymalna odległość kamery", "Maximale Kameraentfernung", "Максимальное расстояние камеры", "Kaamera maksimaalne kaugus"},
	"closeWot":   {"Close World of Tanks before installing. The installer moves conflicting files to L4mp-varukoopiad and keeps existing L4mp settings.", "Zamknij World of Tanks przed instalacją. Instalator przenosi pliki powodujące konflikty do L4mp-varukoopiad i zachowuje istniejące ustawienia L4mp.", "Schließe World of Tanks vor der Installation. Das Installationsprogramm verschiebt Dateien, die Konflikte verursachen, nach L4mp-varukoopiad und behält vorhandene L4mp-Einstellungen bei.", "Закройте World of Tanks перед установкой. Установщик перемещает конфликтующие файлы в L4mp-varukoopiad и сохраняет существующие настройки L4mp.", "Sule World of Tanks enne paigaldamist. Paigaldaja tõstab konfliktsed failid kausta L4mp-varukoopiad ja säilitab olemasolevad L4mp seaded."},
	"support":    {"Support L4mp", "Wesprzyj L4mp", "L4mp fördern", "Поддержать L4mp", "Toeta L4mp-d"},
	"supNote":    {"The modpack is free. Help cover development and maintenance with an amount you choose on PayPal.", "Modpack jest darmowy. Wesprzyj rozwój i utrzymanie dowolną kwotą przez PayPal.", "Das Modpack ist kostenlos. Unterstütze Entwicklung und Wartung mit einem frei gewählten Betrag über PayPal.", "Модпак бесплатный. Поддержите разработку и обслуживание любой суммой через PayPal.", "Modpack on tasuta. Arendust ja hooldust saad PayPali kaudu toetada enda valitud summaga."},
	"before":     {"Before installing", "Przed instalacją", "Vor der Installation", "Перед установкой", "Enne paigaldamist"},
	"install":    {"Install", "Zainstaluj", "Installieren", "Установить", "Paigalda"},
	"close":      {"Close", "Zamknij", "Schließen", "Закрыть", "Sulge"},
	"apply":      {"Apply", "Zastosuj", "Anwenden", "Применить", "Rakenda"},
	"textSize":   {"Text size", "Rozmiar tekstu", "Textgröße", "Размер текста", "Teksti suurus"},
	"textCol":    {"Text color", "Kolor tekstu", "Textfarbe", "Цвет текста", "Teksti värv"},
	"l4mpMod":    {"L4mp module", "Moduł L4mp", "L4mp-Modul", "Модуль L4mp", "L4mp moodul"},
	"infoTip":    {"What does this module do?", "Co robi ten moduł?", "Was macht dieses Modul?", "Что делает этот модуль?", "Mida see moodul teeb?"},
	"unavail":    {"Unavailable", "Niedostępne", "Nicht verfügbar", "Недоступно", "Pole saadaval"},
	"chooseLang": {"L4mp | Language / Keel / Język / Sprache / Язык", "", "", "", ""},
	"colTitle":   {"Text color", "Kolor tekstu", "Textfarbe", "Цвет текста", "Teksti värv"},
	"red":        {"Red", "Czerwony", "Rot", "Красный", "Punane"},
	"green":      {"Green", "Zielony", "Grün", "Зелёный", "Roheline"},
	"blue":       {"Blue", "Niebieski", "Blau", "Синий", "Sinine"},
	"ok":         {"OK", "OK", "OK", "OK", "OK"},
	"cancel":     {"Cancel", "Anuluj", "Abbrechen", "Отмена", "Loobu"},
	"selFolder":  {"Select the World of Tanks folder that contains WorldOfTanks.exe.", "Wybierz folder World of Tanks z plikiem WorldOfTanks.exe.", "Wähle den World of Tanks-Ordner mit WorldOfTanks.exe.", "Выберите папку World of Tanks с файлом WorldOfTanks.exe.", "Vali World of Tanksi kaust, milles asub WorldOfTanks.exe."},
	"needVer":    {"This pack requires WoT EU version", "Ten pakiet wymaga wersji WoT EU", "Dieses Paket erfordert WoT EU Version", "Для этого пакета нужна версия WoT EU", "See pakk vajab WoT EU versiooni"},
	"closeGame":  {"Close the game before installing.", "Zamknij grę przed instalacją.", "Schließe das Spiel vor der Installation.", "Закройте игру перед установкой.", "Sulge mäng enne paigaldamist."},
	"moved":      {"Moved to backup", "Przeniesiono do kopii zapasowej", "In Sicherung verschoben", "Перемещено в резервную копию", "Tõstetud varukoopiasse"},
	"fogBuild":   {"Building atmospheric fog from your game files...", "Tworzenie mgły z plików gry...", "Atmosphärischer Nebel wird aus deinen Spieldateien erzeugt...", "Создание тумана из файлов игры...", "Atmosfääriudu koostamine mängufailidest..."},
	"fogDone":    {"Fog map files written", "Zapisane pliki map mgły", "Nebel-Kartendateien geschrieben", "Записано файлов карт тумана", "Udu kaardifaile kirjutatud"},
	"themeSkip":  {"Battle Results Theme skipped", "Pominięto motyw wyników bitwy", "Gefechtsergebnis-Design übersprungen", "Тема результатов боя пропущена", "Lahingutulemuste kujundus jäeti vahele"},
	"themeOk":    {"Battle Results Theme installed", "Zainstalowano motyw wyników bitwy", "Gefechtsergebnis-Design installiert", "Тема результатов боя установлена", "Lahingutulemuste kujundus paigaldatud"},
	"installing": {"Installing...", "Instalowanie...", "Installation läuft...", "Установка...", "Paigaldan..."},
	"doneTitle":  {"Installation complete", "Instalacja zakończona", "Installation abgeschlossen", "Установка завершена", "Paigaldus on valmis"},
	"doneText":   {"The selected mods are installed. You can now launch the game.", "Wybrane mody są zainstalowane. Możesz uruchomić grę.", "Die ausgewählten Mods sind installiert. Du kannst das Spiel starten.", "Выбранные моды установлены. Можно запускать игру.", "Valitud moodulid on paigaldatud. Võid mängu käivitada."},
	"failTitle":  {"Installation could not finish", "Nie udało się ukończyć instalacji", "Installation fehlgeschlagen", "Не удалось завершить установку", "Paigaldamist ei õnnestunud lõpetada"},
	"backupDir":  {"Backup folder", "Folder kopii zapasowej", "Sicherungsordner", "Папка резервной копии", "Varukoopia kaust"},
	"finish":     {"Finish", "Zakończ", "Fertig", "Готово", "Lõpeta"},
	"cont":       {"Continue", "Dalej", "Weiter", "Продолжить", "Jätka"},
	"fogNote":    {"Atmospheric Fog is built from your own game files during installation.", "Mgła atmosferyczna jest tworzona z twoich plików gry podczas instalacji.", "Der atmosphärische Nebel wird bei der Installation aus deinen eigenen Spieldateien erzeugt.", "Атмосферный туман создаётся при установке из ваших собственных файлов игры.", "Atmosfääriudu koostatakse paigalduse ajal sinu enda mängufailidest."},
}

func T(k string) string { return ui[k].t() }
