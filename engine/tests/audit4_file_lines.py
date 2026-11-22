"""Made-up lines for the fourth wave of fixes in the file reader (tests/test_audit4_files.py). Nothing here is a real chat or a real person.

Part 1: sentences per language and the symbols a real Western chat has next to letters, for the choice of the code page (a file saved by Notepad "ANSI" or by Excel "CSV" is Windows-1252, 1250, 1251 ...)."""
import random

WEST = {
 "fr": ["Salut, ça va ? Je suis déjà à la maison, il est très tard.", "Où es-tu ? Chez Élodie, près de la fête, là où il y a du monde.", "Voilà, c'est génial ! Noël approche et les cadeaux sont prêts.", "Hélène a dit que Zoé revient à l'école très tôt demain matin.", "Ça m'est égal, mais où veux-tu manger ce soir ? À côté, peut-être.", "Elle est déjà arrivée, après le déjeuner, là-bas près de la rivière."],
 "it": ["Ciao, come stai? Sono già a casa, è tardi.", "Perché non vieni domani? Il caffè è pronto e c'è anche la città da vedere.", "Sì, può darsi. Però non è sicuro, dipende dalla qualità del lavoro.", "Nicolò dice che l'università è chiusa lunedì, così andiamo là.", "Che cosa mangiamo stasera? Pasta, perché è facile e più veloce.", "Andrè è già arrivato, ma Lucía è ancora a Torino."],
 "es": ["Hola, ¿qué tal? Estoy en casa, es muy tarde ya.", "¿Cuándo puedes venir? Mañana por la tarde, después de las cinco.", "¡Qué ganas de verte! Señor García dijo que sí, está en España.", "Además, también tiene un año más de garantía. Está muy bien situado.", "Raúl está en Alcalá hasta el jueves, así que nos vemos allí, ¿vale?", "Peña nos espera en el café, cerca de la estación, ¿puedes llamar?"],
 "pt": ["Olá, tudo bem? Estou em casa, já é tarde e não consigo dormir.", "Você vai à reunião amanhã? Não sei, tenho que ver com a Inês.", "Coração, ação, informação, atenção: palavras com ã e ç. Até já!", "O João disse que a situação está melhor, mas não é seguro ainda.", "Pão e café na padaria às sete da manhã, está combinado? Ótimo.", "Vinícius também vai, e a avó vem depois do almoço, às três horas."],
 "ca": ["Bon dia! Com estàs? Avui fa un dia molt bonic a Barcelona.", "Anem al col·legi a les vuit, i després passem pel mercat.", "L'Aïna diu que l'intel·ligència artificial és molt útil.", "Què fem aquest cap de setmana? Podem anar a la platja o a la muntanya.", "He parlat amb en Pau i diu que ve més tard, després de dinar.", "Això no és així: la teva germana ja ho sap, i més que ningú."],
 "de": ["Hallo, wie geht's? Ich bin schon zu Hause, es ist ziemlich spät.", "Können wir uns morgen um zwölf treffen? Ich bringe etwas zum Essen mit.", "Jürgen sagt, dass die Übung ausfällt, weil der Lehrer krank ist.", "Das ist schön, aber ich muss noch Wäsche waschen und für die Prüfung lernen.", "Grüße an die Familie, und viele Grüße von Brigitte, wir sehen uns bald.", "Wo ist denn mein Schlüssel? Ich glaube, er liegt noch im Büro."],
 "sv": ["Hej, hur mår du? Jag är redan hemma, det är ganska sent.", "Ska vi ses i morgon klockan tolv? Jag tar med något att äta.", "Åsa säger att övningen ställs in eftersom läraren är sjuk.", "Det låter bra, men jag måste tvätta och plugga till provet.", "Hälsningar till familjen, och många hälsningar från Östen, vi ses snart.", "Var är min nyckel? Jag tror att den ligger kvar på kontoret."],
 "da": ["Hej, hvordan går det? Jeg er allerede hjemme, det er ret sent.", "Skal vi mødes i morgen klokken tolv? Jeg tager noget at spise med.", "Søren siger, at øvelsen aflyses, fordi læreren er syg.", "Det lyder godt, men jeg skal vaske tøj og læse til eksamen.", "Hilsen til familien, og mange hilsner fra Åse, vi ses snart.", "Hvor er min nøgle? Jeg tror, den ligger på kontoret."],
 "nl": ["Hoi, hoe gaat het? Ik ben al thuis, het is nogal laat.", "Zullen we morgen om twaalf uur afspreken? Ik neem iets te eten mee.", "Zoë zegt dat de les uitvalt omdat de leraar ziek is.", "Dat klinkt goed, maar ik moet nog wassen en leren voor het examen.", "Groeten aan de familie, en de groeten van Renée, tot snel.", "Waar is mijn sleutel? Ik denk dat hij nog op kantoor ligt, naïef als ik ben."],
 "fi": ["Moi, mitä kuuluu? Olen jo kotona, on aika myöhä.", "Tavataanko huomenna kello kaksitoista? Otan mukaan jotain syötävää.", "Päivi sanoo, että harjoitus peruttiin, koska opettaja on sairas.", "Se kuulostaa hyvältä, mutta minun täytyy vielä pestä pyykkiä ja lukea kokeeseen.", "Terveisiä perheelle, ja paljon terveisiä Ärniltä, nähdään pian."],
 "is": ["Halló, hvað segirðu? Ég er þegar kominn heim, það er frekar seint.", "Eigum við að hittast á morgun klukkan tólf? Ég kem með eitthvað að borða.", "Þórður segir að æfingin falli niður því kennarinn er veikur.", "Það hljómar vel, en ég þarf að þvo þvott og læra fyrir prófið."],
 "en": ["Hey, how's it going? I'm already home, it's pretty late — typical!", "Let's meet tomorrow at noon… I'll bring something to eat.", "Zoë said the class is “cancelled” because the teacher's ill.", "That sounds great, but I still have to do laundry and study for the exam.", "Say hi to the family, and café on Friday? Naïve of me to ask, I know."],
}
CE = {   # Windows-1250 / ISO 8859-2
 "pl": ["Cześć, jak się masz? Jestem już w domu, jest dość późno.", "Spotkajmy się jutro w południe, przyniosę coś do jedzenia.", "Łukasz mówi, że ćwiczenia odwołano, bo nauczyciel jest chory.", "Brzmi świetnie, ale muszę jeszcze zrobić pranie i uczyć się do egzaminu.", "Pozdrowienia dla rodziny, a Małgorzata przesyła buziaki, do zobaczenia wkrótce.", "Gdzie są moje klucze? Chyba zostały w biurze, na ścianie nad biurkiem."],
 "cs": ["Ahoj, jak se máš? Už jsem doma, je docela pozdě.", "Sejdeme se zítra v poledne? Přinesu něco k jídlu.", "Řehoř říká, že cvičení se ruší, protože učitel je nemocný.", "To zní skvěle, ale ještě musím vyprat prádlo a učit se na zkoušku.", "Pozdravuj rodinu, a Božena posílá pozdravy, brzy se uvidíme.", "Kde jsou moje klíče? Myslím, že zůstaly v kanceláři, vedle židle."],
 "sk": ["Ahoj, ako sa máš? Už som doma, je dosť neskoro.", "Stretneme sa zajtra na obed? Prinesiem niečo na jedenie.", "Ľubomír hovorí, že cvičenie sa ruší, lebo učiteľ je chorý.", "To znie skvele, ale ešte musím oprať bielizeň a učiť sa na skúšku.", "Pozdravuj rodinu, a Žofia posiela pozdravy, čoskoro sa uvidíme."],
 "hu": ["Szia, hogy vagy? Már otthon vagyok, elég késő van.", "Találkozzunk holnap délben? Hozok valami ennivalót.", "Főzni fogok, mert a tanár beteg, és a gyakorlatot lemondták.", "Ez jól hangzik, de még ki kell mosnom a ruhát és tanulnom kell a vizsgára.", "Üdvözlöm a családot, és Ágnes is üdvözöl mindenkit, hamarosan találkozunk."],
 "hr": ["Bok, kako si? Već sam kod kuće, prilično je kasno.", "Hoćemo li se naći sutra u podne? Donijet ću nešto za jelo.", "Đuro kaže da su vježbe otkazane jer je učitelj bolestan.", "To zvuči sjajno, ali moram još oprati rublje i učiti za ispit.", "Pozdravi obitelj, a Željka šalje pozdrave, uskoro se vidimo."],
 "ro": ["Salut, ce mai faci? Sunt deja acasă, este destul de târziu.", "Ne vedem mâine la prânz? Aduc ceva de mâncare.", "Ștefan spune că exercițiul a fost anulat pentru că profesorul este bolnav.", "Sună grozav, dar mai trebuie să spăl rufe și să învăț pentru examen.", "Salutări familiei, și Ioana trimite salutări, ne vedem în curând."],
}
OTHER = {
 "tr": ("cp1254", ["Merhaba, nasılsın? Ben zaten evdeyim, hava oldukça geç oldu.", "Yarın öğlen buluşalım mı? Yiyecek bir şeyler getiririm.", "Ayşe öğretmen hasta olduğu için dersin iptal edildiğini söylüyor.", "Kulağa harika geliyor ama daha çamaşır yıkamam ve sınava çalışmam gerekiyor.", "Aileye selam söyle, Işıl da herkese selam gönderiyor, yakında görüşürüz."]),
 "lv": ("cp1257", ["Sveiki, kā klājas? Esmu jau mājās, ir diezgan vēls.", "Satiksimies rīt pusdienlaikā? Atnesīšu kaut ko ēdamu.", "Ģirts saka, ka nodarbība ir atcelta, jo skolotājs ir slims.", "Tas izklausās lieliski, bet man vēl jāizmazgā veļa un jāmācās eksāmenam.", "Sveicieni ģimenei, un Žanna arī sūta sveicienus, drīz tiksimies."]),
 "lt": ("cp1257", ["Sveiki, kaip sekasi? Aš jau namie, jau gana vėlu.", "Susitikime rytoj per pietus? Atnešiu ko nors pavalgyti.", "Žygimantas sako, kad pamoka atšaukta, nes mokytojas serga.", "Skamba puikiai, bet dar turiu išskalbti skalbinius ir pasiruošti egzaminui.", "Sveikinimai šeimai, ir Ąžuolas taip pat siunčia linkėjimus, greitai pasimatysim."]),
 "el": ("cp1253", ["Γεια σου, τι κάνεις; Είμαι ήδη σπίτι, είναι αρκετά αργά.", "Να βρεθούμε αύριο το μεσημέρι; Θα φέρω κάτι για φαγητό.", "Ο Γιώργος λέει ότι το μάθημα ακυρώθηκε γιατί ο δάσκαλος είναι άρρωστος.", "Ακούγεται υπέροχο, αλλά πρέπει ακόμα να πλύνω ρούχα και να διαβάσω για τις εξετάσεις.", "Χαιρετίσματα στην οικογένεια, και η Μαρία στέλνει χαιρετίσματα, τα λέμε σύντομα."]),
 "he": ("cp1255", ["שלום, מה שלומך? אני כבר בבית, די מאוחר.", "נפגש מחר בצהריים? אביא משהו לאכול.", "דני אומר שהשיעור בוטל כי המורה חולה.", "נשמע נהדר, אבל אני עוד צריך לכבס ולהתכונן לבחינה.", "דרישת שלום למשפחה, ורות שולחת ד״ש, נתראה בקרוב."]),
 "ar": ("cp1256", ["مرحبا، كيف حالك؟ أنا في البيت بالفعل، الوقت متأخر.", "هل نلتقي غدا عند الظهر؟ سأحضر شيئا للأكل.", "يقول أحمد إن الدرس ألغي لأن المعلم مريض.", "يبدو رائعا، لكن ما زال علي غسل الملابس والمذاكرة للامتحان.", "تحياتي للعائلة، وفاطمة ترسل تحياتها، نراكم قريبا."]),
}
CYR = {
 "ru": ["Привет, как дела? Я уже дома, уже довольно поздно.", "Давай встретимся завтра в полдень? Я принесу что-нибудь поесть.", "Олег говорит, что занятие отменили, потому что учитель болеет.", "Звучит отлично, но мне ещё нужно постирать и подготовиться к экзамену.", "Передавай привет семье, а Ирина тоже всем кланяется, скоро увидимся.", "Где мои ключи? Кажется, они остались в офисе, возле окна."],
 "uk": ["Привіт, як справи? Я вже вдома, вже досить пізно.", "Зустрінемось завтра опівдні? Я принесу щось поїсти.", "Олена каже, що заняття скасували, бо вчитель хворіє.", "Звучить чудово, але мені ще треба попрати і підготуватися до іспиту.", "Передавай привіт родині, а Богдан теж вітає всіх, скоро побачимось."],
 "bg": ["Здравей, как си? Вече съм си у дома, доста е късно.", "Да се срещнем ли утре по обяд? Ще донеса нещо за ядене.", "Борис казва, че занятието е отменено, защото учителят е болен.", "Звучи чудесно, но още трябва да изпера и да се подготвя за изпита.", "Поздрави на семейството, а Мария също поздравява всички, скоро ще се видим."],
 "sr": ["Здраво, како си? Већ сам код куће, прилично је касно.", "Хоћемо ли се наћи сутра у подне? Донећу нешто за јело.", "Ђорђе каже да су вежбе отказане јер је учитељ болестан.", "То звучи сјајно, али морам још да оперем веш и учим за испит."],
}
CHATNAMES = {"fr": ["Hélène", "Zoé"], "it": ["Nicolò", "Perché"], "es": ["José", "Begoña"], "pt": ["João", "Conceição"], "ca": ["Núria", "Aïna"], "de": ["Jürgen", "Brigitte"], "sv": ["Åsa", "Östen"], "da": ["Søren", "Åse"], "nl": ["Zoë", "Renée"], "fi": ["Päivi", "Ärni"], "is": ["Þórður", "Guðrún"], "en": ["Zoë", "Chloe"],
             "pl": ["Łukasz", "Małgorzata"], "cs": ["Řehoř", "Božena"], "sk": ["Ľubomír", "Žofia"], "hu": ["Ágnes", "Győző"], "hr": ["Đuro", "Željka"], "ro": ["Ștefan", "Ioana"],
             "tr": ["Ayşe", "Işıl"], "lv": ["Ģirts", "Žanna"], "lt": ["Žygimantas", "Ąžuolas"], "el": ["Γιώργος", "Μαρία"], "he": ["דני", "רות"], "ar": ["أحمد", "فاطمة"],
             "ru": ["Олег", "Ирина"], "uk": ["Олена", "Богдан"], "bg": ["Борис", "Мария"], "sr": ["Ђорђе", "Мирјана"]}
# symbols that real Western chats have next to letters, in several languages (each is a line a person could write)
EXTRAS = {
 "none": [],
 "deg2": ["Hoy hace 4°C y mañana 7°C.", "Il fait 4°C ce matin et 7°C à Lyon"],
 "m2": ["El piso tiene 85m² y el garaje 30m²", "85m² et 30m² de terrasse"],
 "ord": ["Vivo en el 3º piso, puerta 2ª", "Nº 12, 2ª feira, 3º andar"],
 "acute": ["ça n´est pas ça, c´est ça", "d´accord, geht´s"],
 "mdot": ["Anem al col·legi, és intel·ligent", "il·lusió i col·lecció"],
 "mix": ["Fa 4°C, són 85m², 3º piso i ½ kg de pa", "© 2024 Hélène, 5 × 3 = 15, ±2, £5, ¥100, 10µg, §4"],
 "cube": ["El depósito tiene 10m³ y 5m³", "2 m³ de agua"],
}


# Part 2: phone numbers as WhatsApp shows an unsaved contact (made-up numbers; many countries and ways of writing: spaces, hyphens, dots, brackets)
PHONES = [
 "+7 916 123-45-67", "+7 (916) 123-45-67", "8-916-123-45-67", "+7 916 123 45 67", "+7 701 123 4567", "+375 29 123-45-67", "+375 (29) 123-45-67", "+380 50 123-45-67", "+380 50 123 45 67", "+380 (50) 123-45-67",
 "+48 600-12-34-56", "+48 600 123 456", "+48 22 123-45-67", "+420 777 123 456", "+421 905 123 456", "+36 20 123-4567", "+40 721 234 567", "+359 88 123 4567", "+381 60 1234567", "+385 91 234 5678",
 "070-123-45-67", "+46 70-123 45 67", "020-123-45-67", "+31 6-12345678", "+31 20-123 45 67", "+34 91 123 45 67", "91-123-45-67", "+34 612 34 56 78", "+33 6 12 34 56 78", "06.12.34.56.78", "+33 6.12.34.56.78", "01.23.45.67.89",
 "+39 333 123 4567", "+39 06 1234 5678", "+351 912 345 678", "+55 11 91234-5678", "+54 9 11 1234-5678", "+52 55 1234 5678", "+1 415-555-2671", "+1 (415) 555-2671", "+1 202 555 0143", "+44 7911 123456", "+44 20 7946 0958",
 "+49 1512 3456789", "+49 30 123456", "+43 664 1234567", "+41 79 123 45 67", "+45 12 34 56 78", "+47 912 34 567", "+358 40 1234567", "+354 612 3456", "+353 85 123 4567", "+30 691 234 5678", "+90 532 123 45 67",
 "+972 50-123-4567", "+971 50 123 4567", "+966 50 123 4567", "+20 100 123 4567", "+91 98765 43210", "+92 300 1234567", "+880 1712-345678", "+81 90-1234-5678", "+82 10-1234-5678", "+86 138 0013 8000", "+84 90 123 45 67", "+66 81 234 5678",
 "+62 812-3456-7890", "+60 12-345 6789", "+61 412 345 678", "+64 21 123 4567", "+27 82 123 4567",
 "~+7 916 123-45-67", "12-34-56", "20-12-34", "555-12-34", "+1 555-010-4321",
]
MESSAGES = ["ok", "see you later", "can you send me the file?", "thanks, got it", "I will call you tomorrow", "yes", "no problem", "where are you?", "on my way", "see you at five"]
WA_STYLES = {          # how a phone writes a line: Android day first with dots and with slashes, iPhone in brackets, US with 12 hours, ISO with the year first
    "android": "{d}.03.2024, {h}:{mi} - {n}: {x}", "android_slash": "{d}/03/2024, {h}:{mi} - {n}: {x}", "ios": "[{d}/03/2024, {h}:{mi}:07] {n}: {x}",
    "us12": "3/{d}/24, {h12}:{mi} PM - {n}: {x}", "iso": "2024-03-{d} {h}:{mi} - {n}: {x}",
}


def wa_lines(style: str, n_from: str, n_to: str, count: int = 24) -> str:
    """`count` lines of a style, `n_from` and `n_to` taking turns (a made-up chat)."""
    out = []
    for i in range(count):
        out.append(WA_STYLES[style].format(d="%02d" % (1 + i // 6), h="%02d" % (13 + i % 6), h12=1 + i % 6, mi="%02d" % ((i * 11) % 60), n=n_from if i % 2 == 0 else n_to, x=MESSAGES[i % len(MESSAGES)]))
    return "\n".join(out) + "\n"


# Part 3: lists that ONE person posts (an invite, a plan) followed by people who answer, and chats of people who are called by their role ("Driver", "Nurse", "Host")
LIST_THEMES = [
 ("garage sale", [("Items", "sofa, bikes, books"), ("Price", "make an offer"), ("Pickup", "Saturday 9 to 1")]),
 ("carpool", [("Driver", "Mina"), ("Seats", "3"), ("Leaves", "07:40"), ("Returns", "18:10")]),
 ("hike", [("Trailhead", "Pine Gate"), ("Distance", "14 km"), ("Elevation", "620 m"), ("Difficulty", "medium")]),
 ("wifi", [("Network", "Hall-Guest"), ("Password", "blue42sky")]),
 ("potluck", [("Main", "lasagne"), ("Side", "green salad"), ("Dessert", "apple tart")]),
 ("viewing", [("Rent", "950 a month"), ("Deposit", "one month"), ("Bedrooms", "2"), ("Available", "1 May")]),
 ("job", [("Role", "barista"), ("Salary", "12 an hour"), ("Location", "Harbour Street"), ("Remote", "no")]),
 ("concert", [("Band", "The Longshots"), ("Doors", "19:00"), ("Support", "Lena Frey"), ("Tickets", "18 each")]),
 ("recipe share", [("Serves", "4"), ("Time", "40 minutes"), ("Oven", "200 degrees")]),
 ("movie night", [("Film", "Arrival"), ("Runtime", "116 minutes"), ("Snacks", "popcorn")]),
 ("pet sitting", [("Dog", "Biscuit"), ("Food", "twice a day"), ("Walks", "three a day"), ("Vet", "Dr Lund")]),
 ("moving day", [("Truck", "booked for 8:00"), ("Boxes", "40 so far"), ("Helpers", "five"), ("Address", "9 Elm Court")]),
 ("travel", [("Flight", "KL 1022"), ("Hotel", "Casa Sol"), ("Checkin", "after 3"), ("Budget", "600")]),
 ("study", [("Exam", "Monday"), ("Topics", "chapters 3 to 6"), ("Room", "B12"), ("Start", "09:00")]),
 ("fundraiser", [("Goal", "2,000"), ("Raised", "1,340"), ("Deadline", "30 April"), ("Link", "example.com/fund")]),
 ("lost item", [("Lost", "grey scarf"), ("Where", "tram 7"), ("Reward", "a coffee"), ("Contact", "message me")]),
 ("bike ride", [("Route", "canal loop"), ("Pace", "relaxed"), ("Start", "10:00 at the bridge"), ("Water", "bring two bottles")]),
 ("wedding", [("Venue", "Mill House"), ("Dress code", "smart casual"), ("RSVP", "by 1 June"), ("Gifts", "no gifts please")]),
 ("workshop", [("Topic", "pottery"), ("Level", "beginner"), ("Cost", "30"), ("Spots", "eight left")]),
 ("rent split", [("Rent", "1200"), ("Bills", "180"), ("Internet", "30"), ("Each", "470")]),
 ("match", [("Opponent", "Rovers"), ("Pitch", "number 3"), ("Kickoff", "15:00"), ("Kit", "blue")]),
 ("market stall", [("Stall", "B7"), ("Opens", "07:00"), ("Stock", "cheese and honey"), ("Float", "100 in coins")]),
 ("class trip", [("Where", "science museum"), ("Cost", "8"), ("Bus", "leaves 8:30"), ("Packed lunch", "yes")]),
 ("book club", [("Book", "Station Eleven"), ("Pages", "330"), ("Meeting", "Thursday 8pm"), ("Host", "Rhea")]),
 ("yard work", [("Tools", "rakes and gloves"), ("Bags", "provided"), ("Start", "9 sharp"), ("Lunch", "pizza at one")]),
]
LIST_INTRO = ["Details for the {t}", "Here is the plan for the {t}", "The {t} is set", "Posting the {t} info"]
# people who answer a list: once each (the first shape) or twice each
REPLIES_ONCE = ["Ben: I am in", "Ann: Count me in too", "Cleo: Great, see you there", "Dave: Same here"]
REPLIES_ONCE_SHORT = ["Ben: In", "Cleo: Noted", "Ann: Maybe", "Cleo: Fine"]
REPLIES_TWICE = ["Ben: I am in", "Ann: Count me in too", "Ben: Bringing snacks", "Ann: Same here", "Cleo: Great"]


def list_chat(i: int, shape: str) -> tuple[str, list]:
    title, items = LIST_THEMES[i]
    lines = [f"Cleo: {LIST_INTRO[i % 4].format(t=title)}"] + [f"{k}: {v}" for k, v in items]
    if shape == "once": return "\n".join(lines + REPLIES_ONCE) + "\n", ["Ben", "Ann", "Cleo", "Dave"]
    if shape == "once_short": return "\n".join(lines + REPLIES_ONCE_SHORT) + "\n", ["Ben", "Ann", "Cleo"]
    return "\n".join(lines + REPLIES_TWICE) + "\n", ["Ben", "Ann", "Cleo"]


ROLE_SCENES = {          # chats of people who are called by their role; some of the words are also the words of lists and documents
    "dispatch": (["Dispatcher", "Driver", "Security", "Supervisor", "Nurse", "Medic"], ["Unit 4 respond to Elm Street", "Fire reported on the second floor", "En route", "Gate closed", "Hold position", "Patient stable", "Unit 7 standby", "Road closed at Main", "Two casualties", "Ambulance on scene", "Power cut to block B", "Crew at the north entrance"]),
    "kitchen": (["Chef", "Cook", "Waiter", "Host", "Owner", "Cashier"], ["Table 4 ordered two steaks", "Steaks on the grill", "Soup is ready", "Table 9 waiting", "Dessert for table 2", "Fish is off the menu", "Card machine is down", "Bar needs ice", "Walk-in fridge at 3 degrees", "Order 31 is up", "Allergy on table 6", "Closing at eleven"]),
    "school": (["Teacher", "Student", "Parent", "Guest", "Principal", "Nurse"], ["Class starts at nine", "Page 40", "Pickup at three", "Visitor badge issued", "Assembly in the hall", "Homework on the board", "Fire drill at ten", "Lunch is pasta", "Trip forms due Friday", "Library closed today", "Bus 12 is late", "Sports day moved to May"]),
    "landlord": (["Landlord", "Tenant", "Owner", "Plumber", "Neighbour"], ["Rent is due on the first", "Paid on Monday", "Receipt attached", "Heating is broken", "Repair booked for Friday", "Ceiling leak in the bathroom", "Plumber confirmed", "Key is with the neighbour", "Deposit returned", "Meter read 4411"]),
    "support": (["Agent", "Customer", "Supervisor", "System", "Bot"], ["Case 8841 opened", "Order has not arrived", "Escalated to level two", "Refund approved", "Label printed", "Tracking number sent", "Call back requested", "Ticket closed", "Voucher issued", "Address updated"]),
    "pitwall": (["Driver", "Engineer", "Strategist", "Mechanic", "Team"], ["Box this lap", "Tyres are gone at the rear", "Gap to car ahead 1.2", "Pit lane open", "Fuel saving mode", "Wing adjusted", "Soft tyres ready", "Rain in four minutes", "Safety car out", "Lap time 1:31.4"]),
    "hospital": (["Doctor", "Nurse", "Patient", "Porter", "Pharmacist"], ["Blood pressure 120 over 80", "Bed 6 is ready", "Needs a wheelchair", "Dose given at 14:00", "Scan booked for noon", "Discharge letter signed", "Visitors at four", "Pain level three", "Temperature 37.2", "Ward 3 is full"]),
    "tower": (["Tower", "Pilot", "Ground", "Approach", "Operations"], ["Runway 27 in use", "Wind 270 at 10", "Cleared to land", "Taxi to gate 4", "Holding short", "Traffic at 3 miles", "Contact approach", "Gate 4 is free", "Fuel truck on its way", "Pushback approved"]),
    "scrum": (["Owner", "Dev", "Tester", "Lead", "Host"], ["Sprint goal agreed", "Login story done", "Payment story blocked", "Bug 112 fixed", "Demo on Thursday", "Retro on Friday", "Build is green", "Review notes shared", "Backlog trimmed", "Deploy is tonight"]),
    "event": (["Host", "Guest", "Staff", "Security", "Team"], ["Doors open at six", "Tickets scanned 212", "Bar restocked", "Stage is set", "Sound check done", "Parking full", "First aid at gate 2", "Lights on", "Cash float counted", "Merch table open"]),
}


def role_chats() -> list[tuple[str, str, list]]:
    """40 made-up chats (10 scenes x 4 orders): the first role talks most, the others once or twice. (id, text, the people in the order they first write)."""
    out = []
    for si, (scene, (roles, lines)) in enumerate(ROLE_SCENES.items()):
        for v in range(4):
            r = random.Random(si * 100 + v)
            k = r.randint(4, len(roles)) if len(roles) > 4 else len(roles)
            rs = r.sample(roles, k); ls = lines[:]; r.shuffle(ls)
            seq = [(rs[i], ls[i]) for i in range(k)]
            for j in range(r.choice([1, 2, 3, 4])): seq.append((rs[0] if r.random() < .7 else rs[r.randrange(k)], ls[k + j]))
            r.shuffle(seq[1:]) if v % 2 else None
            seq = [seq[0]] + sorted(seq[1:], key=lambda x: r.random()) if v % 2 == 0 else seq
            people = []
            for w, _ in seq:
                if w not in people: people.append(w)
            out.append((f"{scene}_{v}", "\n".join(f"{w}: {t}" for w, t in seq) + "\n", people))
    return out


# Part 4: contacts saved with something in front of the name or after it ("ACME - Ann", "Анна - Бухгалтер"): sets of three or four senders each
CONTACT_SETS = {
    "company": ["ACME - Ann", "ACME - Ben", "ACME - Cleo"], "company and me": ["ACME - Ann", "ACME - Ben", "Me", "ACME - Cleo"], "sites": ["NYC - Ann", "LON - Ben", "BER - Cleo", "TYO - Dan"],
    "digits": ["T1 - Ann", "T2 - Ben", "T3 - Cleo"], "lower case": ["dev - ann", "ops - ben", "dev - cleo"], "russian company": ["ООО - Анна", "ООО - Борис", "ООО - Вера"], "russian department": ["Отдел - Анна", "Отдел - Борис", "Склад - Вера"],
    "two capitals": ["FC - Ann", "FC - Ben", "FC - Cleo", "FC - Dan"], "departments": ["HR - Anna", "IT - Ben", "QA - Carla", "PM - Dan"], "titles": ["Sales - Anna", "Ops - Ben", "Legal - Carla", "Finance - Dan"],
    "flats": ["Apt 4B - Lee", "Apt 5C - Kim", "Apt 6A - Joe"], "doctors": ["Dr. Lee - Dentist", "Dr. Kim - Doctor", "Dr. Joe - Vet"], "teams": ["Team A - Ann", "Team A - Ben", "Team B - Cleo"], "years": ["2019 - Ann", "2019 - Ben", "2019 - Cleo"],
    "chinese company": ["公司 - 小明", "公司 - 小红", "公司 - 小刚"], "family": ["Mum - Home", "Dad - Home", "Sis - Uni"],
    "latin name role": ["Anna - Accountant", "Boris - Plumber", "Vera - Electrician"], "cyrillic name role": ["Анна - Бухгалтер", "Борис - Сантехник", "Вера - Электрик"], "cyrillic name place": ["Анна - Москва", "Борис - Киев", "Вера - Минск"],
    "greek name role": ["Μαρία - Λογίστρια", "Νίκος - Υδραυλικός", "Ελένη - Ηλεκτρολόγος"], "arabic name role": ["أحمد - سباك", "ليلى - محاسبة", "خالد - كهربائي"], "hebrew name role": ["דני - שרברב", "מיכל - חשבת", "יוסי - חשמלאי"],
    "chinese name role": ["小明 - 水管工", "小红 - 会计", "小刚 - 电工"], "lower case name role": ["anna - work", "boris - home", "vera - gym"], "two words": ["Anna Kowalska - Work", "Boris Nowak - Home", "Vera Lis - Gym"], "accented": ["Åsa - Jobb", "Zoë - Thuis", "Émile - Travail"],
}
CONTACT_STYLES = {
    "android": "{d}/03/2024, {h}:{mi} - {n}: {x}", "android dots": "{d}.03.2024, {h}:{mi} - {n}: {x}", "ios": "[{d}/03/2024, {h}:{mi}:07] {n}: {x}", "us12": "3/{d}/24, {h12}:{mi} PM - {n}: {x}", "iso": "2024-03-{d} {h}:{mi} - {n}: {x}",
}


def contact_lines(style: str, names: list, count: int = 36) -> str:
    out = []
    for i in range(count):
        out.append(CONTACT_STYLES[style].format(d="%02d" % (1 + i // 8), h="%02d" % (13 + i % 8), h12=1 + i % 8, mi="%02d" % ((i * 7) % 60), n=names[i % len(names)], x=MESSAGES[i % len(MESSAGES)]))
    return "\n".join(out) + "\n"


# Part 5: phones that write the date with spaces after the dots (Czech, Slovak, Slovenian, Croatian, Serbian), with a dot at the end (Latvian, Croatian), with a Bulgarian "г.", and the French-Canadian "08 h 20"
DOTTED_STYLES = {
    "cs-CZ": "{d}. {m}. {y} {h}:{mi} - {n}: {x}", "cs-CZ comma": "{d}. {m}. {y}, {h:02d}:{mi} - {n}: {x}", "cs-CZ iOS": "[{d}. {m}. {y} {h:02d}:{mi}:07] {n}: {x}", "sk-SK": "{d}. {m}. {y} {h}:{mi} - {n}: {x}", "sl-SI": "{d}. {m:02d}. {y}, {h:02d}:{mi} - {n}: {x}",
    "hr-HR": "{d}. {m:02d}. {y}. {h:02d}:{mi} - {n}: {x}", "sr-RS": "{d}. {m}. {y}. {h:02d}:{mi} - {n}: {x}", "lv-LV": "{d:02d}.{m:02d}.{y}. {h:02d}:{mi} - {n}: {x}", "bg-BG": "{d:02d}.{m:02d}.{y} г., {h:02d}:{mi} - {n}: {x}",
    "bg-BG no comma": "{d:02d}.{m:02d}.{y} г. {h:02d}:{mi} - {n}: {x}", "fr-CA": "{y}-{m:02d}-{d:02d} {h:02d} h {mi} - {n} : {x}", "fr-CA short": "{y}-{m:02d}-{d:02d} {h} h {mi} - {n} : {x}",
}
