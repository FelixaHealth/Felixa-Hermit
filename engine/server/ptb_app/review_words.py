"""Word lists for the review masker (review_item.py). Words only: no code, no text of any chat.

The masker turns a capitalised word inside a sentence into [name]. That is right for English and for most languages of the app, where only names are written with a capital letter in the middle of a sentence.
These lists say where it is not:

  COMMON_MORE   everyday words that are never a name and are often written with a capital letter at the start of a message: words for people without a name (Both, Whoever, Each), the words people call each
                other (Dude, Bro, Babe, Guys), sounds and short answers (Yay, Aww, Whoa, Perfect, Done), words that start a sentence and are followed by a comma (Probably, Moreover), the words of a text with numbered
                parts (Section, Article, Room), the words for a street, languages and peoples (Spanish, German, Thai), the same kind of everyday word in the other languages the app reads (Hola, Merci, Danke, Cześć, Привет), and the titles of Spanish, French,
                Italian, German and Polish (Sra, Herr, Pani), which are not names although the name after them is.
  DE_NOUNS      German writes EVERY noun with a capital letter, so a capital letter in the middle of a German sentence says nothing about a name. These are everyday German nouns that are never a first name.
  DE_CUES       German-only words after which a capitalised word is a noun (articles, joined prepositions, possessives, numbers): "am Bahnhof", "zum Termin", "meine Mutter".
  DE_SHARED     words that also mean something in other languages (der, die, das, den, am, im ...): they only count in a text that is German.
  DE_WORDS      everyday German words that are not words of English or of the other languages the app reads: two of them in one text make it German.
  FIRST_NAMES   first names that can stand right after an article in German chat language ("beim Klaus", "die Anna"): never taken for a noun.
  DE_NOUNS_MORE, DE_NOUNS_MORE2   more everyday German nouns (about 1,000 together with DE_NOUNS), kept in a GERMAN text only (wave 4: in any other text a word like Pilz or Nagel is a surname) and, there, also with a plural or
                case ending (Zahlen, Hause, Freunden). No first name is on them, and the nouns that are also known surnames were taken out (DE_SURNAME_NOUNS, at the end of this file). DE_HEADS: the nouns a compound may END in (Handynummer, Geburtstagsgeschenk). DE_WORDS_MORE: more German-only everyday words, to tell that a text is German.
                Wave 3, first look at 79 made-up German lines nobody had tuned on: 7 still had a noun turned into [name] in a German chat (the old lists: 15), 16 as a single line (old: 31); names stayed masked (0 of 24 readable).

A word in COMMON_MORE or DE_NOUNS is left alone wherever it stands. A real name that is also an everyday word (Will, Mark, Rose, Grace ...) is NOT here on purpose: it is still taken for a name.
Spelling: lower case, plain letters, and for German ae oe ue ss instead of ä ö ü ß (review_item._fold turns a word into that spelling before it looks here; words in other alphabets are looked up as written)."""

COMMON_MORE = frozenset("""both whoever whichever whomever whatsoever neither either each several another others none few plenty half all any
dude bro bruh mate babe sweetheart sweetie pal sis fam man girl boy guys gals folks ladies gentlemen kiddo
yay aww aw whoa woah ouch phew yikes damn dang gosh geez jeez heh nah naw duh meh eww yuck boo shh psst aha ahh ohh oooh cool sweet neat awesome super fantastic excellent terrific brilliant wonderful amazing lovely
perfect done received fixed
almost probably possibly totally completely literally technically ideally generally normally typically presumably admittedly fortunately surprisingly interestingly importantly evidently likewise moreover
furthermore nevertheless nonetheless therefore thus hence afterwards later soon eventually initially originally recently currently lately anyhow plus congratulations
section article schedule chapter clause paragraph appendix annex room floor level street avenue road boulevard
spanish polish italian german thai chinese japanese korean indian mexican american british european african asian russian portuguese dutch swedish danish norwegian finnish turkish arabic hebrew greek nordic latin canadian australian
sra srta sres sras senor senora herr frau pani madame monsieur mademoiselle signor signora signore fraulein fraeulein
hola gracias bueno bien pues claro oye venga ojala quizas perdon perdona felicidades buenas buenos adios chao saludos genial perfecto listo tranquilo tranquila disculpa disculpe lamento
bonjour bonsoir salut merci oui non voila alors donc ecoute tiens bref enfin pardon desole parfait
ciao grazie prego allora scusa scusi certo perfetto bene ecco magari boh
obrigado obrigada entao desculpa desculpe valeu beleza
dank bedankt alsjeblieft goed prima nou tja hoor wacht luister kijk
danke bitte tschuss tschuess moin servus ja nein doch also naja genau klar gut stimmt richtig leider naturlich natuerlich ubrigens uebrigens trotzdem jedenfalls eigentlich wirklich
czesc witam dziekuje dzieki prosze przepraszam dobrze dobra okej tak nie wiec sluchaj patrz czekaj poczekaj spokojnie oczywiscie niestety wlasnie szczerze naprawde pewnie moze swietnie jasne dokladnie
привет здравствуйте пожалуйста спасибо ладно хорошо нет конечно извини извините слушай подожди давай кстати наверное""".split())

DE_NOUNS = frozenset("""
montag dienstag mittwoch donnerstag freitag samstag sonnabend sonntag januar februar maerz oktober dezember
morgen vormittag mittag nachmittag abend nacht uhr minute minuten stunde stunden sekunde sekunden tag tage tages woche wochen wochenende monat monate monats jahr jahre jahres zeit moment mal datum termin termine frist
fruehling sommer herbst winter ferien feiertag urlaub feierabend geburtstag hochzeit party feier konzert film serie spiel fussball training sport reise ausflug wetter regen sonne schnee
euro cent prozent grad kilometer meter stueck
mutter vater eltern kind kinder sohn tochter bruder schwester geschwister oma opa grossmutter grossvater onkel tante cousin cousine frau freund freundin partner partnerin ehefrau ehemann chef chefin kollege kollegin
kollegen lehrer lehrerin arzt aerztin zahnarzt tierarzt nachbar nachbarin leute menschen person personen familie verwandte kunde kunden
bahnhof bahnsteig kino buero schule klasse uni universitaet arbeit haus wohnung zimmer kueche balkon dach fenster tuer tisch stuhl bett schrank stadt dorf land strasse platz garten hotel restaurant cafe kneipe bar
supermarkt geschaeft laden markt flughafen krankenhaus station apotheke praxis kantine
zug bus bahn flug flugzeug auto fahrrad taxi fahrkarte verspaetung stau unfall fahrer
kaffee tee wasser bier brot essen fruehstueck mittagessen abendessen kuchen torte pizza suppe salat obst gemuese fleisch kaese milch nudeln reis kartoffeln apfel butter zucker salz mehl joghurt wurst schinken
schokolade eis
handy telefon computer laptop drucker fernseher radio lampe teppich spiegel schirm brille tasche schluessel geld karte ticket paket brief buch papier heizung kuehlschrank
nachricht anruf telefonat mail email post foto fotos bild video datei link nummer adresse passwort wlan internet app
kopf hand bein bauch herz zahn auge augen schmerzen kopfschmerzen fieber husten krankheit medikament tablette impfung gesundheit erkaeltung grippe
hilfe angst hunger durst lust spass glueck ahnung recht problem probleme loesung fehler frage fragen antwort grund idee plan treffen gespraech streit aerger stress sorge sorgen besuch ergebnis entscheidung
bescheid entschuldigung wahrheit luege gefuehl liebe freude chance gelegenheit erfahrung meinung ordnung ruhe thema sache dinge wort worte sinn teil ende anfang vertrauen ehrlichkeit respekt verantwortung geduld
druck konflikt beziehung freundschaft trennung
pruefung examen hausaufgaben unterricht studium bewerbung gehalt lohn miete steuer versicherung vertrag kuendigung besprechung sitzung protokoll projekt angebot rechnung abrechnung mahnung zahlung bank konto kredit
unterlagen termin gruss gruesse gruessen hallo""".split())

DE_CUES = frozenset("""ein eine einen einem einer eines kein keine keinen keinem keiner keines mein meine meinen meinem meiner meines dein deine deinen deinem deiner sein seine seinen seinem seiner
ihre ihren ihrem ihrer unser unsere unseren unserem unserer euer eure euren eurem eurer dieser diese dieses diesen diesem jeder jede jedes jeden jedem allen aller vielen mehrere manche manchen einige einigen
beide beiden solche solchen welche welchen vom zum zur beim ins ans aufs fuers ums uebers unterm hinterm vorm ueberm zwei drei vier fuenf sechs sieben acht neun zehn zwoelf hundert tausend""".split())

DE_SHARED = frozenset("""der die das den dem des am im an in alle viele etwas viel wenig genug mehr ihr""".split())

DE_WORDS = frozenset("""ich nicht und das ist wir mich dich mir dir euch auch aber wenn dann wird habe hast haben kann kannst muss musst soll bist sind waren doch schon noch nur jetzt heute gestern danke bitte nein sehr dass oder
nach ueber fuer zum zur vom beim ins ans aus weil warum vielleicht eigentlich ganz mehr viel wieder immer nie alles nichts etwas naja genau uhr abend nacht treffen kommen gehen machen sagen wollen koennen muessen sollen
duerfen bahnhof montag dienstag mittwoch donnerstag freitag samstag sonntag morgen uns eine einen einem einer keine kein dem mein meine meinen meinem meiner dein deine deinen deinem deiner sein seine seinen seinem
seiner unser unsere unseren unserem unserer hatte hatten wurde wurden auf mit von bei zu vor zwischen gegen ohne wegen sich ihn ihm ihnen wer wo wann ob denn halt eben gerade jemand niemand gleich spaeter frueh oft manchmal
erst sogar fast ziemlich""".split())

FIRST_NAMES = frozenset("""
anna anne annika antje andrea angelika barbara beate bettina birgit brigitte carina carla carolin caroline christa christina christine claudia cornelia daniela diana doris elena elisabeth elke emilia emma erika
eva franziska gabriele gisela hannah hanna heike helga ines ingrid irene isabell jana jasmin jennifer jessica johanna julia juliane karin karolin katharina kathrin katja kerstin kristin laura lea lena lisa lotta louisa
maja manuela marie marina marion marlene martina mia michaela mila monika nadine natalie nicole nina petra renate rita sabine sabrina sandra sarah silke simone sofia sonja sophia sophie stefanie susanne svenja tanja
tina ulrike ursula ute vanessa vera verena waltraud yvonne alexander andreas benjamin bernd bernhard bjoern christian christoph claus daniel david dennis dieter dirk elias emil erik fabian felix finn florian frank
friedrich georg gerhard gerd guenter hans harald heinz helmut henning henri henrik holger horst jan jens joachim jochen johannes jonas joerg josef juergen julian justus karl karsten kevin klaus konrad kurt lars leon
leonard linus lukas luca manfred marc marcel marco marcus mario markus martin matthias max maximilian michael mike moritz nico niklas nils norbert olaf oliver oskar otto patrick paul peter philipp ralf rainer reinhard
rene robert roland rolf ronny rudolf sascha sebastian simon stefan steffen stephan sven thomas thorsten tim tobias tom torsten udo ulrich uwe volker walter werner wilhelm willi wolfgang
agnieszka aleksandra alicja ewa grazyna halina jadwiga joanna justyna kasia basia magda magdalena malgorzata marta natalia olga patrycja renata sylwia urszula wiktoria zofia zuzanna adam andrzej artur bartek bartosz
damian dawid dominik filip grzegorz jacek jakub janusz kamil karol krzysztof lukasz maciej marcin marek mateusz michal mikolaj pawel piotr przemek radek rafal slawek stanislaw tomasz wojciech zbigniew
ahmet mehmet mustafa ali ayse fatma emre murat yusuf omar mohammed muhammad ahmed hassan hussein fatima leila layla nour samira maria jose juan carlos luis miguel pedro pablo javier jorge diego sergio antonio manuel
francisco lucia carmen paula isabel rosa teresa pilar ana giulia francesca chiara marco matteo giuseppe giovanni paolo pierre jean michel jacques louis claire camille john james william richard joseph charles chris
steve george brian edward jason jeff ryan jacob gary eric jonathan stephen larry justin scott samuel gregory jack jerry tyler aaron henry douglas nathan zachary kyle harold carl jeremy keith roger gerald ethan arthur
terry sean lawrence austin joe noah jesse albert bryan billy bruce willie jordan dylan alan ralph gabriel roy wayne eugene logan randy russell vincent philip bobby johnny bradley mary patricia linda susan karen nancy
betty margaret ashley kimberly emily donna michelle dorothy carol amanda melissa deborah rebecca sharon cynthia kathleen amy shirley angela helen brenda pamela samantha katherine debra rachel catherine carolyn janet
ruth heather diane virginia julie joyce victoria olivia kelly lauren joan evelyn judith megan cheryl martha jacqueline frances gloria ann kathryn janice alice madison abigail judy grace denise amber marilyn beverly
danielle theresa brittany isabella charlotte rose alexis kayla
mirjam miriam sina saskia tamara tatjana ramona regina rosemarie sieglinde theresia ulla wiebke yasmin zoe hildegard gertrud hannelore ilse inge irmgard johanne lieselotte margarete marianne mathilde
adrian alfred armin axel balthasar bastian benedikt boris bruno carsten cedric clemens dominic eckhard edgar eduard egon emanuel erich ernst fritz gottfried gregor gunnar gustav hannes hartmut heiko herbert hermann
hubert igor ingo jakob jannik jannis joshua kai kilian kristian lennart lorenz ludwig malte mathias maurice meinhard mirko nick noel pascal pierre quentin raphael reiner remo richard rico rolf rouven samuel
sigmund silvio sönke soenke stephan theo theodor timo tilman ulf valentin viktor vitali waldemar wendelin wilfried winfried xaver yannik yves
ola kaja kinga kamila karolina klaudia lidia lucyna maja malwina milena monika nikola oliwia pola renia roksana sandra weronika wanda zdzislaw boguslaw cezary czeslaw dariusz eryk fryderyk gustaw henryk hubert
ignacy jaroslaw kazimierz leszek lech marian miroslaw norbert olek patryk ryszard sebastian stefan szymon tadeusz waldemar witold wladyslaw zenon
elif zeynep esra merve busra seda sevgi derya gamze ozlem hatice emine ibrahim ismail hakan kemal selim serkan volkan cem can deniz burak baris berk kerem
achim adelheid adolf agnes albrecht alexandra alfons alina almut ansgar anton arne arno august aurelia bernadette bianca britta caecilie carolina christel christiane clara clarissa claudius constanze cora dagmar dana
detlef dietmar dietrich dorothea dorothee edith eike elfriede elina elisa ella ellen elmar elsa emilie enrico ernestine esther eugen fabienne felicitas fiona frederik freya frieda friedel gabi gerda gerlinde gernot gesa
gitta gudrun gunda gunter gunther gustl hanne hanni hannelore harry hedwig heidi heidrun heinrich helena helene helmuth henrike herta hilde hildegard hilmar holle ida imke ina ingeborg ira iris isolde jannika janina jette
jolanda josefine jule jutta karla karlheinz katrin kirsten klara knut kordula lara larissa laurenz lennard leo leopold lilli lilly lina lioba lore lotte luise luisa magnus malin mareike margot marlies mathilda matilda
mechthild meike melanie melina merle mirja mona nele nelly nora norma ortrud ottilie pauline pia rahel raimund ramon regine ricarda rike roswitha rudi sabina salome sandro swen tabea tessa thilo thorben tilo tilda tilman
torben traudl uta vicky viola walburga walther wiebke wiltrud winfried wolf
aneta anita beata bogdan bozena bronislaw dorota eliza elzbieta emilia genowefa gosia helena irena iwona izabela jolanta kornelia krystyna lucjan ludwika marzena mieczyslaw nadia pelagia rozalia teresa tola wieslawa wioletta
zygmunt
abdullah adem aylin burcu cansu dilara ece elvan eren fadime furkan gul gulsen halil hasan huseyin ilker kadir kubra leyla mahmut meryem metin mine musa nazli nihat osman pinar rabia recep selin serap sibel suleyman tuba tugba
umut yasar yasin zehra
aleksandar aleksey alexei anastasia andrei andrey anja boris dimitri dmitri dragan galina igor irina ivan katarina ksenia lyudmila marija mihail mikhail milan miroslav natasha nikita nikolai oleg petar sergei sergey sasha
svetlana tatiana vadim valentina viktor vladimir vlad yuri zoran
alessandro alessia angelo carlo claudio cristina daniele davide emanuele enzo fabio federica federico filippo flavio franco gianni gianluca ilaria lorenzo luigi massimo michele nicola paola patrizia pietro riccardo roberto
salvatore silvia stefano tommaso vittorio
alejandro alicia alvaro andres beatriz blanca cristian dolores eduardo emilio enrique ernesto esteban fernando gonzalo guillermo ignacio jaime jesus joaquin julio leonor lorena lourdes mariano marisol mercedes nuria oscar
rafael raul ricardo rodrigo rosario salvador santiago soledad vicente yolanda
adele alain amelie antoine arnaud audrey benoit bernard celine christophe cecile damien delphine denis didier dominique elodie emmanuel etienne fabrice florence francois frederic gabrielle gerard guillaume hugo isabelle
jerome julien laurent lucie marcel margaux mathieu maxime nathalie nicolas olivier pascal philippe renaud romain sandrine sebastien stephane sylvie thierry valerie virginie xavier yann yvette
charlie alfie freddie archie isla ava ivy ella lily ruby chloe daisy poppy
aiden alex andrew anthony ben caleb cameron cole connor dan darren drew dustin elijah evan gavin hunter ian isaac jared jaxon jay jon josh landon liam luke mason matt miles nate nick owen parker pete phil ray rob ross ruben seth
shane spencer stan steven tanner tony travis trevor trey troy tucker victor wesley zane
abby allison alyssa amelia bailey bella brooke bridget caitlin cara carrie chelsea courtney crystal eileen elaine ellie erin faith felicity gemma gina hailey haley hazel holly jade jamie jane jenna jill jodie kate katie
kayleigh kristen kristina lacey laurie leah leslie lindsey lola lucy lynn mackenzie maddie mandy marissa meghan molly morgan naomi paige paris penny phoebe piper reese riley robin rosie sadie sally sienna skylar stacy summer
sylvia tammy tara tiffany tracy vicki wendy whitney willow zoey
""".split())


# ---- more German, for a text that IS German (review_item._german_noun): a bigger list of everyday nouns, the nouns a compound may END in, and more German-only words to tell that a text is German ---------------------------
# Nothing here is a first name or a common surname (Koch, Bauer, Fischer, Wolf, Stein, Berg, Hahn, Engel, Koenig, Kaiser, Mark are left out on purpose). German nouns come in many forms, so review_item also tries a word
# without its plural or case ending (Zahlen -> Zahl, Hause -> Haus, Freunden -> Freund). This is a list: it is never complete, and a noun that is not on it and has no article, no ending and no list word at its end is
# still masked, so a rare noun may become [name].
DE_NOUNS_MORE = frozenset("""
wohnzimmer schlafzimmer badezimmer bad toilette flur diele dachboden garage treppe aufzug lift tor klingel briefkasten nachbarschaft hausmeister vermieter mieter mietvertrag nebenkosten kaution umzug
moebel sofa couch sessel regal kommode kleiderschrank vorhang gardine kissen decke bettdecke matratze laken handtuch seife shampoo zahnbuerste zahnpasta buerste waschmaschine trockner spuelmaschine kuehlschrank
gefrierschrank herd backofen mikrowelle toaster wasserkocher kaffeemaschine pfanne topf teller tasse glas flasche messer gabel loeffel besteck geschirr tablett schuessel dose tuete beutel eimer besen staubsauger
putzmittel muelleimer tonne sack waesche waescheleine buegeleisen nadel faden schere kleber klebeband schraube nagel zange bohrer leiter werkzeug kabel stecker steckdose lampe batterie akku ladegeraet
strom licht ofen kamin rahmen scheibe rolladen jalousie terrasse rasen blume blumen baeume hecke beet erde gras laub blatt blaetter ast steine sand
sekunde jahrhundert wochentag datum uhrzeit mahlzeit pause mitternacht silvester weihnachten ostern neujahr
brot broetchen semmel kaese salami ei eier sahne quark honig marmelade muesli reis spaghetti kartoffel kartoffeln pommes tomate tomaten tomatensauce gurke zwiebel knoblauch paprika karotte moehre pilz pilze erbsen
bohnen mais banane orange zitrone erdbeere erdbeeren kirsche trauben melone haehnchen huhn rind schwein lachs thunfisch garnelen eintopf braten schnitzel doener sandwich torte keks kekse bonbon sekt schnaps
saft limonade cola espresso zucker pfeffer gewuerz oel essig sosse sauce ketchup senf mehl teig
gesicht lippe zunge hals nacken schulter ellbogen finger daumen brust ruecken magen lunge niere leber haut knochen knie zeh zehen haar haare aerztin notaufnahme klinik medikamente tabletten salbe pflaster
spritze rezept krankschreibung diagnose untersuchung roentgen blut fieber husten schnupfen schmerz schmerzen halsschmerzen bauchschmerzen rueckenschmerzen allergie asthma infektion entzuendung verletzung bruch wunde
narbe operation therapie reha krankenkasse
mama papa baby enkel enkelin tante onkel neffe nichte schwiegermutter schwiegervater bekannte bekannter mitarbeiter mitarbeiterin abteilung vorgesetzter gast gaeste jugendliche erwachsene
job stelle beruf karriere firma unternehmen betrieb arbeitsplatz schreibtisch konferenz meeting praesentation vortrag aufgabe aufgaben auftrag lieferant lieferung gehalt bonus ueberstunden urlaubstage krankmeldung
kuendigung arbeitsvertrag probezeit lebenslauf vorstellungsgespraech zeugnis ausbildung lehre praktikum hochschule vorlesung seminar klausur note noten abschluss diplom stipendium schueler schuelerin hausaufgabe
arbeitsblatt heft stift kuli bleistift radiergummi lineal ranzen rucksack
cent schein muenze kreditkarte bargeld ueberweisung beleg quittung kasse sparkasse einkauf einkaufsliste preis preise rabatt aktion gutschein umtausch rueckgabe garantie versand bestellung packstation brief
briefmarke postkarte
wagen pkw lkw strassenbahn tram ubahn sbahn fahrrad rad motorrad roller fahrzeug fahrt autobahn kreuzung ampel panne werkstatt reifen benzin diesel tankstelle parkplatz parkhaus strafzettel fuehrerschein kennzeichen
gleis fahrplan anschluss umstieg gepaeck koffer ausweis visum unterkunft ferienwohnung campingplatz zelt strand meer see berge wiese fluss insel ausland urlaubsort sehenswuerdigkeit museum wanderung
spaziergang radtour
smartphone rechner tablet bildschirm monitor tastatur maus scanner kamera lautsprecher kopfhoerer ladekabel speicher festplatte stick ordner dokument bild anhang seite website netz verbindung signal empfang
benutzername profil anmeldung update programm software konsole server cloud sicherung absturz router
hobby handball basketball tennis tischtennis schwimmen joggen mannschaft meisterschaft turnier fitnessstudio yoga lied song band festival roman zeitung zeitschrift nachrichten fernsehen podcast theater oper
ausstellung fest uebernachtung grillen blick
ziel ursache folge moeglichkeit risiko gefahr sicherheit vorteil nachteil unterschied meinung ansicht standpunkt eindruck stimmung laune freude spass ruhe furcht wut aussage erklaerung bedeutung zweck wert
geheimnis zukunft vergangenheit gegenwart geschichte erinnerung traum wunsch hoffnung pech zufall schicksal ehe unterstuetzung rat tipp hinweis information auskunft diskussion verhandlung vereinbarung abmachung
versprechen dank lob kritik vorwurf beschwerde erfolg misserfolg vorschlag plaene plan zeitplan laerm krach gestank geruch geraeusch stille dreck schmutz 
politik regierung staat gesetz regel regeln vorschrift verbot erlaubnis genehmigung antrag formular amt behoerde steuer steuern abgabe wahl partei verband gewerkschaft kirche gemeinde polizei feuerwehr
gericht anwalt
sachen ding zeug kram stueck haelfte menge anzahl zahl zahlen ziffer betrag summe mehrheit minderheit beginn mitte ecke ort raum bereich gegend umgebung naehe ferne richtung hintergrund vordergrund
haeuser buecher vaeter muetter brueder toechter soehne gaerten staedte laender aepfel fuesse haende koepfe zaehne naechte woerter stuehle plaetze gaenge daecher baeder kaesten fenster freunde freunden freundinnen
meeting call chat link account download upload hardware feedback deadline office homeoffice shopping business website online newsletter blog follower story selfie look outfit style trend event
kollegen kolleginnen nachbarn nachbarinnen kunden kundinnen eltern geschwister verwandten bekannten
interesse interessen hause haus zuhause erfolg lage situation lust laune stimmung gruss gruesse
""".split())

# Nouns that a compound may END in (Handynummer, Geburtstagsgeschenk, Kaffeemaschine, Hausschluessel): a word that ends in one of these, with at least 3 letters in front of it, is taken for a noun. Names are not on it:
# no mann, berg, bach, stein, feld, hof, wald, burg, dorf, heim, tal, and (wave 5) no stadt, garten, markt, schein, bruch, schuh, wasser, wetter, ofen, meer, strand, wiese: Neustadt, Baumgarten, Sonnenschein are surnames.
DE_HEADS = frozenset("""
nummer geschenk maschine tasche karte zeit platz strasse zimmer schwester bruder tag abend weh schirm stunde schuhe wurst wohnung geschaeft kosten gebuehr rechnung vertrag versicherung unterricht arbeit pause tisch stuhl schrank bett lampe fenster tuer
schluessel kueche auto bahn fahrt reise urlaub ferien kurs test pruefung schule klasse buch heft stift film spiel lied musik sport ball verein feier party essen kuchen suppe salat brot kaffee
saft bier wein geld konto bank post brief paket nachricht anruf mail telefon handy computer programm problem fehler frage antwort idee plan ziel grund ergebnis entscheidung meinung gefuehl stimmung angst
ruhe stress streit hilfe tipp hinweis schmerz schmerzen krankheit medikament tablette praxis termin frist angebot preis rabatt lieferung bestellung sendung steuer miete gehalt lohn schicht dienst firma buero
abteilung projekt aufgabe auftrag bericht protokoll gespraech sitzung treffen sauce soße tennis sonne regen schnee laden weg ampel unfall stau tasse glas
flasche teller messer gabel loeffel topf pfanne herd karton kiste dose tuete beutel sack eimer
""".split())

# German-only everyday words (not words of English, Dutch or the other languages of the app): more of them in a short line make it German.
DE_WORDS_MORE = frozenset("""
sie ihr euch uns habt hab hatte hatten bist seid waere haette wuerde koennte sollte wollte musste durfte konnte kommt komme kommst geht gehe gehst macht mache machst sehen sehe siehst sieht gibt geben nimmt
nehmen bleibt bleibe bleiben fahren fahre faehrt spielt spielen arbeiten arbeite arbeitet wohne wohnt wohnen brauche brauchst braucht schicke schick schreibe schreib sagt frag fragt fragen ruf rufe lass lasst
gern gerne frueher spaeter heute gestern vorgestern uebermorgen oft selten manchmal vielleicht bestimmt sicher wirklich ziemlich besonders leider hoffentlich natuerlich selbstverstaendlich
dein deine deinen deinem deiner ihre ihren ihrem ihrer unser unsere unseren unserem unserer euer eure jeder jede jedes jeden jedem allen aller manche manchen einige einigen mehrere
zum zur vom beim ins ans aufs fuers ums im
haben koennen muessen sollen wollen duerfen moechte moechten
noch nochmal schon schonmal sogar eben doch denn weil obwohl damit sodass waehrend bevor nachdem seit 
gleich genug kaum etwa ungefaehr
sehr wenig wenige viel viele weniger meisten
""".split())

# second pass: more everyday nouns (jobs, food, school, office, nature, feelings, shopping, travel, health), and the diminutives and nominalised forms that are nouns too
DE_NOUNS_MORE2 = frozenset("""
getraenke getraenk snacks snack gulasch bratwurst currywurst pommes frikadelle hackfleisch hack leberkaese sauerkraut knoedel spaetzle brezel broetchen kaesekuchen apfelkuchen eis eiscreme pudding joghurt cornflakes
muesli muesliriegel nuss nuesse mandel mandeln erdnuss erdnuesse rosinen gebaeck croissant toast marmelade aufschnitt aufstrich pesto salsa dressing
baeckerei friseur friseurin kellnerin koechin verkaeufer verkaeuferin kassierer kassiererin fahrer fahrerin pilot pilotin lehrer lehrerin professor professorin erzieher erzieherin
krankenschwester pflegerin arzt aerztin zahnaerztin tierarzt tieraerztin apotheker apothekerin anwalt anwaeltin notar steuerberater polizist polizistin feuerwehrmann soldat soldatin handwerker elektriker klempner
mechaniker ingenieur ingenieurin architekt architektin programmierer entwickler designer designerin berater beraterin manager managerin geschaeftsfuehrer geschaeftsfuehrerin praktikant praktikantin
azubi student studentin doktorand rentner rentnerin
eingang ausgang durchgang notausgang haltestelle bushaltestelle ampel zebrastreifen buergersteig gehweg radweg fahrbahn spur kurve kreisverkehr bruecke tunnel
regenschirm schirm sonnenschirm sonnenbrille muetze muetzen schal handschuhe handschuh jacke mantel pullover pulli hose jeans rock kleid bluse hemd krawatte anzug schuhe stiefel socken strumpf unterwaesche pyjama
gepaeck reisetasche geldboerse portemonnaie brieftasche schluesselbund regenjacke
chaos ordnung unordnung durcheinander stress hektik langeweile heimweh fernweh kopfweh zahnweh bauchweh halsweh
medizin biologie chemie physik mathe mathematik informatik geschichte geographie erdkunde deutsch englisch franzoesisch spanisch religion ethik kunst musik sport turnen sachunterricht latein
junge jungen maedchen kleinkind kleinkinder saeugling teenager jugendlicher
elternabend elternsprechtag klassenfahrt klassenarbeit schulfest sommerfest weihnachtsfeier betriebsfeier abschlussfeier hochzeitsfeier
servietten serviette tischdecke kerze kerzen blumenstrauss vase bild bilder rahmen poster uhr wecker kalender notizbuch notizzettel zettel post-it umschlag
reparatur wartung inspektion rechnung kostenvoranschlag ersatzteil ersatzteile schaden schaeden versicherungsfall unfallbericht
gebuehren gebuehr strafe bussgeld bescheid mahnung frist verzug zinsen kredit darlehen schulden ratenzahlung abbuchung lastschrift dauerauftrag kontoauszug
ruhetag feiertag brueckentag urlaubstag krankheitstag gehaltstag zahltag kindergeld elterngeld wohngeld
muelltag sperrmuell biomuell altpapier altglas pfand pfandflasche
lokal kneipe gaststaette biergarten imbiss kiosk spaeti bar club disco diskothek kino theater museum bibliothek schwimmbad freibad hallenbad sporthalle turnhalle spielplatz zoo tierpark freizeitpark
sitzen stehen liegen laufen essen trinken schlafen arbeiten lernen kochen lesen schreiben warten
fahrkarte monatskarte jahreskarte wochenkarte tageskarte eintritt eintrittskarte eintrittspreis
abschied willkommen begruessung glueckwunsch glueckwuensche beileid mitleid verstaendnis entschuldigung vergebung
weg wege strecke entfernung kilometer meter
""".split())


# ---- nouns that are also surnames ------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# Wave 4. A German noun and a surname can be the same word (Pilz, Licht, Sand, Nagel, Wiese, Pfeffer, Honig ...). Before wave 3 the lists had few of them; the lists above brought many (a first check of 142 such
# words in 5 German and 4 English frames: 18 readable before wave 3, 135 after). These words are taken OUT of DE_NOUNS_MORE and DE_NOUNS_MORE2 (their plural forms stay: Pilze, Eier, Haende). A word of this set counts
# as a noun only right after an article, a joined preposition or a number (review_item._german_noun: "mit dem Pilz", "das Licht", "um 10 Uhr"), never alone ("mit Pilz gesprochen"), never after a title ("Frau Licht")
# and never right after a first name or a name that was already masked ("John Nagel"). The cost: a bare mass noun of this set ("Wir brauchen Licht", "Ich trinke Saft") is masked as [name] again, as it was before wave 3.
# The set is a list of words I know as surnames, so it is never complete: a rare surname that is also a noun and is not here can still stay readable.
DE_SURNAME_NOUNS = frozenset("""
ast berge besen beutel blick blume bohrer bruch bruecke brust dank decke diele dose dreck ecke eimer enkel erde essig faden fahrer fest finger flur fluss gabel gast gefahr glas gras haar hack hals handschuh haut hecke heft herd
honig huhn insel junge kamin kasse kirche kirsche kleber klingel knoblauch koffer krach kunst lachs lage laub leiter licht lippe lob loeffel mais mandel mantel maus meer menge messer mieter mitte muetze nachbar nacken nadel
nagel netz nuss ofen ort pech pfanne pfeffer pilot pilz preis quark rad rahmen raum rat rechner regel reifen rind rock roller roman sack saft sand schaden schal scheibe schein schere schmutz schueler schulter schwein see senf
sessel spur staat stift strand strom strumpf tasse teller tipp tonne topf tor traum verband wagen wahl weg wert wiese wunsch zahl zange zelt zettel zeug ziel zwiebel
wecker stecker maler knoedel steine magen knie daumen
""".split())
DE_NOUNS_MORE = DE_NOUNS_MORE - DE_SURNAME_NOUNS
DE_NOUNS_MORE2 = DE_NOUNS_MORE2 - DE_SURNAME_NOUNS
