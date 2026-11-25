"""Audit wave 2, area "masking": the second look at mask.py (items S-10, S-11, S-12 and D7 of the second audit).

Made-up text only. No real chat is used. Contact details here are invented (555 numbers, example names, public sample addresses).

WHAT WAS WRONG, AND WHAT THE TABLES BELOW HOLD
  S-10  street addresses typed in lower case (any language) were not masked: "i live at 42 maple street", "vivo en calle mayor 5", "ul. dluga 5/12", "ulicy Dlugiej 5". Now a street word AND a house number, in any
        case, are masked (street word first: calle, via, rue, ul., plac, aleja ...; number first: 42 oak lane, 12 rue de la paix; name, street word, number: main street 42, berliner straße 7). Words that are no part of
        a street name end it ("5 minutes down the street", "via email 3 times", "calle mayor 5 veces", "a 3 lane road" are left alone).
  S-11  a number before "ul." ate "ul." and left the street name; Polish account numbers (26 digits, with or without PL); IBAN in lower case or with a space after the country; IPv6; host:port; .onion; u/name;
        "discord: name#1234"; "skype: live:name"; "Snapchat - name"; a US zip after the state; a Spanish postcode after an address; zero-width characters inside numbers; "carrer" and other lower-case street words.
  D7    the same list seen from the contact-forms side (74 forms: 19 readable before, 3 after; the 3 are a lone zip + city, a date of birth and a plate, which are not contact details).
  S-12  harmless numbers were masked as [phone]: prices written with spaces ("1 000 000 zlotych"), versions ("Windows 10.0.19045"), decimals ("3.14159265"), set scores ("21-19 18-21"), round numbers, order numbers.
        Chosen for order numbers: a number of 7 to 15 digits stays when its word stands right before it (order, ticket, invoice, tracking, reference, booking, parcel, case, ISBN, timestamp ...; not an IMEI since wave 3: it names a person's phone); any other
        long number is still masked, because a phone number written without spaces ("5551234567", "600100200") looks exactly the same.
  Also found on the way and fixed: the old compound-street rule took 5 seconds for 20,000 characters of "a-a-a-..." (it read the whole run again from every dash); the pattern for spaces and a comma between a street and its number took 7 seconds
  for "Calle Mayor 5" followed by 20,000 spaces; a 5-digit number before a two-letter word ("I paid 12345 to Bob", "the code is 90210 ok") was masked as an address because the state in the zip rule was matched in any case.

TRADE-OFFS (they are written next to the rules in mask.py; the tables show each one)
  * Masking leans toward masking. Street words that are also English words (via, plaza, place, square, drive, court, close, way) need more: a cue before the number ("come to 5 elm close") or a postcode after the street.
  * A number of three groups of three digits ("600 100 200") is a phone number unless a currency or a count word stands next to it. One or two digits and then two groups of three ("1 000 000") is an amount.
  * NOT masked (limits): a lone zip + city ("10115 Berlin"), a street without a house number, a handle after "is" that is a plain word, dates of birth, plates, VINs, MAC addresses, addresses in non-Latin scripts.
"""
import asyncio, json, random, re, time

import httpx
import pytest

from ptb_app import callers, config, mask, pipeline, review_item as RI, secrets_mem

# (text, the pieces that must be gone). A placeholder must be there too.
MUST_MASK = [
    # ---- D7 ID numbers
    ("my passport number is 123456789", ["123456789"]),
    ("ID card: ABC123456", ["ABC123456"]),
    # ---- D7 emails with (at), [at], dot words
    ("anna.kowalska(at)gmail.com", ["kowalska"]),
    ("anna.kowalska [at] gmail [dot] com", ["kowalska"]),
    ("anna.kowalska@gmail", ["kowalska"]),
    ("john at example dot com", ["john at"]),
    ("anna.kowalska\u200b@gmail.com", ["kowalska"]),
    ("reach me at john dot smith at gmail dot com", ["smith", "john dot"]),
    ("mail: sarah(at)work(dot)co(dot)uk", ["sarah"]),
    ("write to maria at gmail.com", ["maria"]),
    ("mail me: marek.kowalski at wp dot pl", ["marek.kowalski"]),
    ("write to john.smith [at] work [dot] com", ["john.smith"]),
    # ---- D7 handles
    ("I'm u/throwaway_ann on there", ["throwaway_ann"]),
    ("find me on reddit u/some_user77", ["some_user77"]),
    ("discord: ann#4401", ["4401"]),
    ("my discord is ann.k#1234", ["1234"]),
    ("discord is annak#4401", ["4401"]),
    ("skype: live:ann.k99", ["ann.k99"]),
    ("Snapchat \u002d annk", ["annk"]),
    ("snap \u002d ann_k", ["ann_k"]),
    ("tiktok \u002d annk99", ["annk99"]),
    ("line id: annk_88", ["annk_88"]),
    ("kik: annk", ["annk"]),
    ("signal: ann.77", ["ann.77"]),
    ("ig anna_k", ["anna_k"]),
    ("user: annak_78", ["annak_78"]),
    ("Instagram \u2192 anna_k", ["anna_k"]),
    ("u/some_guy_92 posted it", ["some_guy_92"]),
    ("check out u/CoolPerson on reddit", ["CoolPerson"]),
    ("my discord: ann_k#0420", ["ann_k", "0420"]),
    ("add me on discord \u002d ann_k_99", ["ann_k_99"]),
    ("skype \u002d live:ann.k.99", ["ann.k.99"]),
    ("Snap \u002d ann_k", ["ann_k"]),
    ("snapchat: ann.k", ["ann.k"]),
    ("Insta \u2192 ann.k", ["ann.k"]),
    ("tg \u002d @ann_k", ["ann_k"]),
    ("kik ann_k_77", ["ann_k_77"]),
    ("twitter \u002d annk", ["annk"]),
    ("Steam id: ann_k_77", ["ann_k_77"]),
    ("Telegram \u002d @annak", ["annak"]),
    ("instagram: annak.official", ["annak.official"]),
    ("add me on kik: annak_88", ["annak_88"]),
    ("my reddit is u/annak_88", ["annak_88"]),
    # ---- D7 what3words and coordinates
    ("///filled.count.soap", ["filled.count.soap"]),
    ("what3words: filled.count.soap", ["filled.count.soap"]),
    ("my coordinates are 52.2297, 21.0122", ["52.2297"]),
    ("///table.lamp.chair", ["table.lamp.chair"]),
    ("my location 51.5074, \u002d0.1278 pinned", ["51.5074"]),
    ("coordinates: 40.7128, \u002d74.0060", ["40.7128"]),
    ("meet at ///index.home.raft", ["index.home.raft"]),
    ("52°13'46\"N 21°00'44\"E", ["52°13"]),
    ("52° 13' N, 21° 0' E", ["52°"]),
    # ---- S-10 English
    ("i live at 42 oak lane", ["oak lane"]),
    ("we are at 17 harbour road tonight", ["harbour road"]),
    ("send it to 9 elm avenue springfield", ["elm avenue"]),
    ("my place is 305 w 42nd st apt 3b", ["42nd st"]),
    ("its 12 church street, come over", ["church street"]),
    ("i stay at 221b baker street london", ["baker street"]),
    ("meet me at 55 high st", ["high st"]),
    ("10\u002d12 high street", ["high street"]),
    ("123 n main st", ["main st"]),
    ("350 5th avenue", ["5th avenue"]),
    ("Flat 4, 22 Elm Road, Leeds LS1 4AP", ["Elm Road", "LS1 4AP"]),
    ("flat 4, 22 elm road, leeds ls1 4ap", ["elm road", "ls1 4ap"]),
    ("the address is 7 kings road chelsea sw3 4pn", ["kings road", "sw3 4pn"]),
    ("main street 42", ["main street"]),
    ("oxford street 12b", ["oxford street"]),
    ("I LIVE AT 42 MAPLE STREET", ["MAPLE STREET"]),
    ("Lives at 9 Lavender Close, Bristol", ["Lavender Close"]),
    ("come to 31 mill lane, 2nd floor", ["mill lane"]),
    ("ship to 14 rosewood drive please", ["rosewood drive"]),
    ("ok im at 14 willow court now", ["willow court"]),
    ("it's 8 cedar grove, just ring the bell", ["cedar grove"]),
    ("my new flat is 27 station road, leeds", ["station road"]),
    ("deliver to 3 church lane please", ["church lane"]),
    ("pick me up from 66 queens drive", ["queens drive"]),
    ("meet at 5 brook street, 7pm", ["brook street"]),
    ("i grew up on 31 hillside avenue", ["hillside avenue"]),
    ("she lives at 90 north road", ["north road"]),
    ("i live at 1428 elm st.", ["elm st"]),
    ("send the parcel to 55 kings avenue, london w1 2ab", ["kings avenue", "w1 2ab"]),
    ("his office: 200 park lane suite 4", ["park lane"]),
    ("my address is 77 green road apt 2b, brooklyn ny 11201", ["green road", "11201"]),
    ("meet me by 1 market square", ["market square"]),
    ("i'm at 123 main st, springfield, il 62704", ["main st", "62704"]),
    ("her address is 2000 Elm Ave, Dallas, TX 75201\u002d1234", ["Elm Ave", "75201"]),
    ("you can find me at 12b rosemary gardens", ["rosemary gardens"]),
    ("we're on 9 high street, bristol bs1 4dj", ["high street", "bs1 4dj"]),
    ("my address: 15 queen's park road, brighton", ["queen's park road"]),
    ("we're at 3a westbourne grove", ["westbourne grove"]),
    ("outside 18 abbey road at 6", ["abbey road"]),
    ("i'm on 123 w. main st.", ["main st"]),
    ("unit 5, 22 industrial estate road", ["industrial estate road"]),
    ("2/14 smith st, fitzroy vic 3065", ["smith st", "3065"]),
    ("55 dundas st w, toronto, on m5g 1z4", ["dundas", "m5g 1z4"]),
    # ---- S-10 French
    ("j'habite 14 rue victor hugo à lyon", ["victor hugo"]),
    ("rendez\u002dvous au 3 boulevard saint\u002dmichel", ["saint\u002dmichel"]),
    ("j'habite rue de la paix 12", ["paix"]),
    ("12 rue de la paix, 75002 paris", ["paix", "75002"]),
    ("5 avenue montaigne", ["montaigne"]),
    ("j'habite 8 rue des lilas à toulouse", ["rue des lilas"]),
    ("rdv au 22 avenue victor hugo", ["victor hugo"]),
    ("c'est au 5 bd voltaire", ["voltaire"]),
    ("chemin des vignes 7, 1004 lausanne", ["vignes 7", "1004"]),
    ("adresse: 15 impasse des roses", ["impasse des roses"]),
    ("193 rue saint\u002dhonoré 75001 paris", ["saint\u002dhonoré", "75001"]),
    ("5 avenue de l'opéra", ["l'opéra"]),
    ("chemin de la gare 12, 1003 lausanne", ["gare 12", "1003"]),
    ("Boîte postale 123, 75001 Paris", ["123", "75001"]),
    # ---- S-10 German and Dutch
    ("ich wohne in der berliner straße 7", ["berliner straße"]),
    ("wohne in der lindenstr 4, 80331 münchen", ["lindenstr", "80331"]),
    ("ik woon op de prinsengracht 263", ["prinsengracht"]),
    ("hauptstrasse 12a", ["hauptstrasse"]),
    ("friedrichstr. 100, 10117 berlin", ["friedrichstr", "10117"]),
    ("Goethestraße 12", ["Goethestraße"]),
    ("breite strasse 5", ["breite strasse"]),
    ("ich wohne in der schillerstraße 17", ["schillerstraße"]),
    ("treffen wir uns an der goethestr. 5", ["goethestr"]),
    ("mijn adres: dorpsstraat 15, utrecht", ["dorpsstraat"]),
    ("wohnung 5, lange str. 23", ["lange str"]),
    ("ik woon op de hoofdstraat 5 in rotterdam", ["hoofdstraat"]),
    ("Postfach 1234, 10115 Berlin", ["1234", "10115"]),
    # ---- S-10 Italian
    ("abito in via garibaldi 22, milano", ["garibaldi 22"]),
    ("ci vediamo in piazza duomo 1", ["duomo 1"]),
    ("viale dei mille 5 roma", ["mille 5"]),
    ("corso vittorio emanuele 10", ["vittorio"]),
    ("sono in via dante 12, firenze", ["dante 12"]),
    ("casa mia: via roma 33 int. 4", ["roma 33"]),
    ("piazza garibaldi 2, napoli", ["garibaldi 2"]),
    ("viale monza 150, 20125 milano", ["monza 150", "20125"]),
    ("vicolo corto 2", ["corto 2"]),
    ("via dei fori imperiali 1", ["fori imperiali"]),
    ("corso italia 33, 20122 milano", ["italia 33", "20122"]),
    # ---- S-10 Polish
    ("mieszkam na ul. słonecznej 15/3", ["słonecznej"]),
    ("adres: ul. polna 7 m. 12, 00\u002d950 warszawa", ["polna", "00\u002d950"]),
    ("mieszkam przy ulicy lipowej 9", ["lipowej"]),
    ("spotkajmy się na placu zbawiciela 3", ["zbawiciela"]),
    ("aleja solidarności 100", ["solidarności"]),
    ("osiedle słoneczne 5/12", ["słoneczne"]),
    ("ul dluga 5", ["dluga"]),
    ("pl. zbawiciela 3", ["zbawiciela"]),
    ("al. jerozolimskie 54", ["jerozolimskie"]),
    ("wyślij na ulicę kwiatową 7 m. 3", ["kwiatow"]),
    ("ul. 3 maja 5", ["3 maja"]),
    ("rondo daszyńskiego 1", ["daszyńskiego"]),
    ("Plac Zbawiciela 3, 00\u002d001 Warszawa", ["Zbawiciela", "00\u002d001"]),
    ("ulica Długa 5/12", ["Długa"]),
    ("ul.Marszałkowska 10/12", ["Marszałkowska"]),
    ("mieszkam na ul. kościuszki 15 m. 4", ["kościuszki"]),
    ("przyjedź na ulicę mickiewicza 8", ["mickiewicza"]),
    ("na osiedlu słonecznym 12", ["słonecznym"]),
    ("al. niepodległości 100/2", ["niepodległości"]),
    ("plac wolności 5, 61\u002d739 poznań", ["wolności", "61\u002d739"]),
    ("ul. 11 listopada 10", ["11 listopada"]),
    ("jestem pod adresem ul. leśna 2a", ["leśna"]),
    ("adres do wysyłki: ulica kwiatowa 9/3, 30\u002d001 kraków", ["kwiatowa", "30\u002d001"]),
    ("ulicy długiej 7", ["długiej"]),
    ("mieszkam przy alei róż 3", ["róż 3"]),
    ("mieszkam na ul. krakowskie przedmieście 5", ["krakowskie przedmieście"]),
    ("adres: osiedle jagiellońskie 12/34, 31\u002d000 kraków", ["jagiellońskie", "31\u002d000"]),
    ("wyślij na al. 3 maja 12", ["3 maja"]),
    ("mieszkam w bloku na ulicy staszica 23 m 12", ["staszica"]),
    ("Skrytka pocztowa 123", ["123"]),
    # ---- S-10 Portuguese
    ("moro na rua das flores 25, porto", ["flores 25"]),
    ("moro na avenida paulista 1578", ["paulista 1578"]),
    ("r. augusta 100, 01304\u002d001 são paulo", ["augusta", "01304\u002d001"]),
    ("moro na rua direita 45, lisboa", ["direita 45"]),
    ("estou na avenida da liberdade 110", ["liberdade 110"]),
    ("travessa do carmo 5, 3º esq", ["carmo 5"]),
    ("rua augusta, 100, são paulo", ["augusta"]),
    ("estou na rua 7 de setembro 150", ["7 de setembro"]),
    # ---- S-10 Spanish
    ("vivo en calle alcalá 123, madrid", ["alcalá 123"]),
    ("mi casa es avenida de america 45", ["america 45"]),
    ("estoy en c/ serrano 12 3º izq", ["serrano"]),
    ("queda en paseo de la castellana 100, 28046 madrid", ["castellana", "28046"]),
    ("vivo en la calle sol 7 piso 3", ["sol 7"]),
    ("av. de la constitución 12", ["constitución"]),
    ("carrer de balmes 20, 08007 barcelona", ["balmes", "08007"]),
    ("plaza mayor 1", ["mayor 1"]),
    ("calle mayor, nº 5", ["mayor"]),
    ("Paseo de Gracia 43 2º 1ª, 08007 Barcelona", ["Gracia", "08007"]),
    ("mi dirección: calle del pez 8 bajo b", ["pez 8"]),
    ("estoy en calle toledo 55, 3º b", ["toledo 55"]),
    ("mi dirección es av. de mayo 1370", ["mayo 1370"]),
    ("paso por tu casa en c/ goya 22", ["goya 22"]),
    ("vivo en la calle 25 de mayo 123", ["25 de mayo"]),
    ("nos vemos en paseo del prado 8, madrid", ["prado 8"]),
    ("mandalo a calle larga 14 bajo, 46001 valencia", ["larga 14", "46001"]),
    ("la dirección es camino real 7", ["real 7"]),
    ("calle de alcalá, 100, 28009 madrid", ["alcalá", "28009"]),
    ("vivo en av. de américa 3 bis", ["américa 3"]),
    ("la dirección es calle de la princesa 55, 3° a", ["princesa 55"]),
    ("avenida 9 de julio 1000", ["9 de julio"]),
    ("Apartado de correos 123, 28001 Madrid", ["123", "28001"]),
    # ---- S-11 IPv6, host:port, .onion, IPs
    ("ipv6 2001:db8:85a3::8a2e:370:7334 is the box", ["8a2e:370:7334"]),
    ("fe80::1ff:fe23:4567:890a", ["1ff:fe23"]),
    ("my ipv6 is 2001:0db8:0000:0000:0000:ff00:0042:8329", ["ff00:0042"]),
    ("connect to localhost:8080", ["8080"]),
    ("ssh me at 10.0.0.5:22", ["10.0.0.5"]),
    ("see 10.0.0.36/status", ["10.0.0.36"]),
    ("server is 192.168.0.12:8080/admin", ["192.168"]),
    ("dns is 8.8.8.8", ["8.8.8.8"]),
    ("visit abcdefghij234567.onion", ["abcdefghij234567"]),
    ("the site is 2gzyxa5ihm7nsggfxnu52rck2vv4rvmdlkiu3zzui5du4xyclen53wid.onion", ["2gzyxa5ihm7nsggfxnu52rck2vv4rvmdlkiu3zzui5du4xyclen53wid"]),
    ("ip 203.0.113.45", ["203.0.113.45"]),
    ("my ip is 2001:db8:abcd:12::1", ["abcd:12"]),
    ("the node runs on 127.0.0.1:5000", ["127.0.0.1"]),
    ("hidden service: duskgytldkxiuqc6.onion", ["duskgytldkxiuqc6"]),
    ("fd00::1234:5678 is the gateway", ["1234:5678"]),
    ("ping 172.16.0.4", ["172.16.0.4"]),
    ("dns 1.1.1.1", ["1.1.1.1"]),
    ("try http://localhost:3000/login", ["localhost"]),
    ("ssh admin@192.168.1.10", ["192.168"]),
    ("2001:db8:0:0:0:ff00:42:8329 is mine", ["ff00:42"]),
    ("my box: 192.168.1.15:3389", ["192.168.1.15"]),
    ("tor: expyuzz4wqqyqhjn.onion", ["expyuzz4wqqyqhjn"]),
    # ---- S-11 account numbers and IBAN
    ("pl61 1090 1014 0000 0712 1981 2874", ["1090 1014", "2874"]),
    ("PL 61 1090 1014 0000 0712 1981 2874", ["1090 1014", "2874"]),
    ("konto 61 1090 1014 0000 0712 1981 2874", ["1090 1014", "2874"]),
    ("numer konta: 61109010140000071219812874", ["1090"]),
    ("de89 3704 0044 0532 0130 00", ["3704", "0130"]),
    ("gb29 nwbk 6016 1331 9268 19", ["nwbk", "9268"]),
    ("iban: es91 2100 0418 4502 0005 1332", ["2100", "1332"]),
    ("fr14 2004 1010 0505 0001 3m02 606", ["2004", "0505"]),
    ("nl91 abna 0417 1643 00", ["abna", "1643"]),
    ("przelej na 61 1090 1014 0000 0712 1981 2874", ["1090 1014", "2874"]),
    ("konto: PL61109010140000071219812874", ["1090", "1981"]),
    ("pl 61 1090 1014 0000 0712 1981 2874", ["1090 1014", "2874"]),
    ("iban es91 2100 0418 4502 0005 1332", ["2100 0418", "1332"]),
    ("my iban is gb82 west 1234 5698 7654 32", ["west 1234", "7654"]),
    ("nr konta 12 3456 7890 1234 5678 9012 3456", ["3456 7890", "9012 3456"]),
    ("IBAN: DE89 3704 0044 0532 0130 00", ["3704", "0130"]),
    ("BE68 5390 0754 7034", ["5390 0754"]),
    ("NO93 8601 1117 947", ["8601 1117"]),
    ("iban cy17 0020 0128 0000 0012 0052 7600", ["0020 0128"]),
    ("routing 021000021 acct 123456789012", ["021000021", "123456789012"]),
    # ---- S-11 phone numbers (ul., zero-width, plus, dots, digit words)
    ("call 600 100 777 ul. Kwiatowa 7", ["100 777", "Kwiatowa"]),
    ("tel.600100200", ["600100200"]),
    ("\u002b48.600.100.200", ["600.100.200"]),
    ("0048 600 100 200", ["600 100"]),
    ("(0048) 600\u002d100\u002d200", ["600\u002d100"]),
    ("my number: 600\u200b100\u200b208", ["100\u200b208", "100208"]),
    ("6\u200b0\u200b0 1\u200b0\u200b0 209", ["209"]),
    ("whatsapp me 07700 900123", ["900123"]),
    ("numer: 22 555 66 77", ["555 66 77"]),
    ("ring 020 7946 0958", ["7946"]),
    ("mi tel 612 34 56 78", ["34 56 78"]),
    ("dzwoń: 601 102 203 lub 602 103 204", ["602 103 204"]),
    ("tel: 6\u200b0\u200b0\u200b1\u200b0\u200b0\u200b2\u200b0\u200b0", ["100200", "600100200"]),
    ("call me on \u002b48 600\u200b100\u200b200", ["100200", "600"]),
    ("my number is 0044 7700 900 123", ["900 123"]),
    ("(555)\u200b123\u002d4567", ["123\u002d4567"]),
    ("whatsapp: \u002b34 612 34 56 78", ["34 56 78"]),
    ("tel. (22) 555\u002d66\u002d77", ["555\u002d66\u002d77"]),
    ("ring \u002b1\u002d800\u002d555\u002d0199 x12", ["555\u002d0199"]),
    ("mob 07700900123", ["07700900123"]),
    ("tel: \u002b48 (22) 555 66 77", ["555 66 77"]),
    ("call me 0 600 100 200", ["600 100 200"]),
    ("hit me up on 5 5 5 1 2 3 4 5 6 7", ["1 2 3 4"]),
    ("\u002b1 555 0100", ["555 0100"]),
    ("wa: 48600100200", ["600100200"]),
    ("(0) 600 100 200", ["600 100 200"]),
    ("ph. 600 100 200", ["600 100"]),
    ("tel/fax 22 555 66 77", ["555 66 77"]),
    ("sms 555 0199 pls", ["555 0199"]),
    # ---- S-11 zip codes
    ("Washington, DC 20500", ["20500"]),
    ("im in los angeles, ca 90210", ["90210"]),
    ("Brooklyn, NY 11201 is where I live", ["11201"]),
    ("1600 pennsylvania avenue nw, washington, dc 20500", ["pennsylvania", "20500"]),
    ("742 evergreen terrace, springfield, il 62704", ["evergreen", "62704"]),
    ("10 downing street, london sw1a 2aa", ["downing", "sw1a"]),
    ("mail it to Austin, TX 78701", ["78701"]),
    ("portland, or 97201", ["97201"]),
    ("moved to Boulder CO 80301", ["80301"]),
    ("Seattle, WA 98101", ["98101"]),
    ("chicago il 60601 is where i live", ["60601"]),
    # ---- links
    ("see shorturl.at/abc12", ["abc12"]),
    ("mysite24.online is mine", ["mysite24"]),
    ("evil\u002dsite.store has it", ["evil\u002dsite"]),
    # ---- mixed lines
    ("contact: anna@wp.pl, tel 600\u002d100\u002d200, ul. lipowa 5", ["anna@", "600\u002d100", "lipowa"]),
    ("napisz na anna.k(at)gmail.com albo dzwoń 600 100 200", ["anna.k", "100 200"]),
]

# harmless text that must stay exactly as it is
MUST_KEEP = [
    # ---- D7 look-alikes that are not handles
    "my discord is down again",
    "discord \u002d great for gaming",
    "Telegram \u002d ok",
    "Instagram \u002d great app",
    "I'm on snapchat all day",
    "skype: yes",
    "ig: no",
    "snap: ok",
    "ok u/ur choice",
    "u/me or u/you",
    "user: admin",
    "line is busy",
    "signal: strong today",
    "kik is dead",
    "the discord server is full",
    "snap \u002d crackle \u002d pop",
    "Telegram: it works",
    "my instagram is blocked",
    "I'm done with discord",
    "discord \u002d voice chat later?",
    "Instagram \u002d\u003e my follows",
    "user: guest",
    "line: 5",
    "signal: strong",
    "tiktok is eating my battery",
    "Facebook is down again",
    "ig stories are slow",
    "fb marketplace again",
    "twitter \u002d nothing",
    "snapchat \u002d yes",
    "the signal: poor",
    "reddit \u002d good for advice",
    "my insta is private",
    "twitter \u002d hot take",
    "Discord: yes",
    "instagram \u002d none",
    "tiktok: off",
    "snapchat is for kids",
    "reddit: not today",
    "telegram is faster",
    "signal \u002d good",
    "the line: busy",
    "user: n/a",
    # ---- S-10 look-alikes that are not addresses
    "I live in a street with 5 houses",
    "avenue of approach 3 times",
    "main street shops 2 miles",
    "it's a 5 hour drive",
    "walked 5 minutes down the street",
    "I counted 5 road signs",
    "there were 12 st patricks day parades",
    "she has 3 cats on the road",
    "via email 5 times",
    "sent it via whatsapp 3 times",
    "calle cerrada hoy",
    "recorrí la calle 5 veces",
    "rue barrée ce matin",
    "chapter 5 street scenes",
    "highway 101 was closed",
    "route 66 is long",
    "exit 12 on the highway",
    "Lee et al. found 5 cases",
    "the 2nd floor has 3 rooms",
    "a 3 lane road",
    "i need 3 drive thru coffees",
    "we walked 2 blocks past the street food place",
    "ulica jest zamknięta",
    "mam 2 ulice do przejścia",
    "przejdź przez ulicę 3 razy",
    "w pokoju 12 jest zimno",
    "la rue 5 fois",
    "via 3 volte",
    "I paid 20 for the street food",
    "we need 4 more streets like that",
    "he lives 3 doors down the road",
    "it took 10 minutes to cross the street",
    "I live 2 hours from the main road",
    "only 5 st louis fans came",
    "at 5 pm on main street we met",
    "see you at 7 near the high street",
    "the 4 bedroom place was nice",
    "it's a 2 way street",
    "i bought 3 new road bikes",
    "we moved 3 streets down from the old road",
    "the 5 bus runs along main street every day",
    "I counted 7 street lamps on the road",
    "there are 4 drive through restaurants on the road",
    "he has 3 cars parked on oak lane",
    "she walked 2 miles along the avenue",
    "I ran 5 km down baker street",
    "the road trip took 3 days",
    "walking down main street 2 times a day",
    "I live at number 5",
    "we spent 3 days on route 66",
    "plaza hotel 5 stars",
    "camino de santiago 5 days",
    "mamy 3 ulice do końca",
    "calle 5 de mayo es larga",
    "vivo a 5 calles de aquí",
    "przejdź 2 ulice dalej",
    "ul. is short for ulica",
    "we sat on row 5 seat 12",
    "I bought 3 new street lights",
    "she has 2 road bikes",
    "my 10 favorite street food spots",
    "5 best street art pieces",
    "he lives 4 doors up the road",
    "I paid 40 for a 2 hour road trip game",
    "the 6 lane road was empty",
    "found 3 old street signs",
    "bus 12 goes down high street",
    "I took the 7 am train to the avenue",
    "we need 2 more road cones",
    "the next 3 streets are closed",
    "after 5 minutes on elm road we turned",
    "5 min walk from the station road entrance",
    "the 5 avenue shops were closed",
    "walked down the avenue 3 times",
    "it's 3 km to the road",
    "my dog ran 2 laps round the park",
    "bought 4 new road tyres",
    "she has 3 street dogs",
    "I took 5 pics on the street",
    "2 streets over there",
    "the 10 oak trees on the lane",
    "he waited 15 min on baker street",
    "the 3 buses on the high street",
    "we sold 7 houses on elm road",
    "10 people live on this road",
    "the road is 4 lanes wide",
    "i like 2 rue",
    "rue de la paix is nice",
    "calle mayor is busy today",
    "via roma was crowded 3 times",
    "the piazza 5 pm party",
    "ulica długa jest piękna",
    "plac zbawiciela jest ładny",
    "w pokoju 5 jest ciepło",
    "mieszkam na 3 piętrze",
    "mam 5 braci",
    "tengo 5 hermanos",
    "somos 12 en la calle",
    "en la calle hay 5 coches",
    "hay 10 personas en la plaza mayor",
    "il y a 5 personnes dans la rue",
    "ci sono 5 persone in via roma",
    "são 5 pessoas na rua augusta",
    # ---- S-11 look-alikes that are not IBANs
    "it 20 times",
    "de 12 tres",
    "no 12 3456",
    "she said pl 61 times",
    "at 2 pm",
    "ES 91 teams",
    "NL 18 players",
    # ---- S-11 look-alikes that are not network addresses
    "the ratio is 16:9 on that screen",
    "std::vector is slow",
    "a::b is a scope",
    "ok 12:30 works",
    "score 3:2 after extra time",
    "10:00\u002d11:30 tomorrow",
    "localhost is where it runs",
    "docker maps 8080:80 here",
    "we leave at 17:58:16",
    "wait 1:2:3 go",
    "the recipe is 1:1:1",
    "Matthew 5:3:4 is not a verse",
    "meet at 10:30:15",
    "the file is at 10:30:45 UTC",
    "ratio 3:1:1 for the mix",
    "https is on port 443",
    "1.2.3.4 is the version",
    "release 2.0.1.5 shipped",
    "note::this is important",
    "a::b::c is a path",
    "I'm free 10::30",
    "kick off 19:45:30",
    "cron 0:15:30",
    "tag v1.2.3.4 pushed",
    "score 12:10:8",
    "use 4.5.6.7 as the pattern",
    "hh:mm:ss 10:11:12",
    "ratio 4:3:2",
    "1:1 call at 5",
    "tag a:b:c",
    "see you at 3::30",
    "port 8080 and 443",
    "10:30 am",
    "rgb 255:128:0",
    "a::b::c::d",
    "version::1.0",
    # ---- S-11 look-alikes that are not zip codes
    "I was born in Washington, DC",
    "we flew to Springfield, IL last week",
    "she moved to Brooklyn, NY in May",
    "flights to Austin, TX are cheap",
    "see you in Portland, OR",
    "the OR 5 team",
    "my zip is 90210",
    "in DC 2 weeks ago",
    "we ship to Austin, TX and Dallas, TX",
    "area code 512",
    "Washington, DC is great",
    "in 20500 steps",
    "I paid in 12345 coins",
    "the 90210 show",
    "route 12345 is closed",
    "I have 54321 followers on it",
    "bought 15213 items at once",
    "up to 99950 users",
    "I'm in Dallas, TX this week",
    "she lives in Miami, FL",
    "we met in Paris, TX",
    "I was in Denver, CO in 2019",
    "flight to Portland, OR on 12 May",
    "the 5 AM train",
    "OK 5 min",
    "IN 2024 we grew",
    # ---- S-12 order, ticket and reference numbers (their word is right before)
    "order #7654321 shipped",
    "ticket 4829173 is closed",
    "invoice number 20240312 attached",
    "tracking number 9400111899223 says delivered",
    "ref 998877665544 on the form",
    "your order number 123456789 is confirmed",
    "case 5829174 was escalated",
    "booking reference 8837261 is ready",
    "receipt 77123456 is attached",
    "PO 4500123456 was approved",
    "my order number is 1234567",
    "invoice no. 2024031201 was paid",
    "ticket #8837261",
    "PO number 4500123456",
    "case number 20240312",
    "claim 77123456 is open",
    "reference: 99887766",
    "confirmation number 5829174",
    "your tracking number is 9400111899223",
    "booking ref 7742915 confirmed",
    "order no. 9987654",
    "your parcel 123456789012 is on the way",
    "timestamp 1700000000",
    "unix epoch 1700000000000",
    "serial 887766554433",
    "model 1234567",
    "case #5829174",
    "PO 4500123456",
    "ref no 7742915",
    # ---- S-12 prices written with spaces, decimals
    "price is 2 500 000 zlotych",
    "the house sold for 1 250 000 euros",
    "he makes 1 500 000 a year, imagine",
    "population is 8 336 817",
    "we got 12 345 678 views",
    "we raised 3 000 000 in seed",
    "ça coûte 2 000 000 d'euros",
    "cuesta 4 500 000 pesos",
    "koszt to 1 800 000 zł",
    "rent is 3 250 per month",
    "that's 100 000 000 people",
    "it is worth 5 000 000 000 dollars",
    "pi is 3.14159265",
    "the value was 0.123456789 exactly",
    "he ran 12.3456789 km",
    "the flat costs 1 450 000 zł",
    "we need to raise 2 000 000 by june",
    "salary is 120 000 per year",
    "he won 10 000 000 in the lottery",
    "views hit 5 600 000 yesterday",
    "price: 3 999 000 PLN",
    "that's 12 500 000 people",
    "total was 3,141,592.65",
    "Q3 2024 revenue 1,200,000",
    "pi starts 3.14159 and e is 2.71828182",
    "it cost 2 750 000 euros all in",
    "worth over 7 500 000 dollars",
    "\u20ac 1 234 567 for the house",
    "kr 1 234 567 in total",
    "\u0024 12 345 678 raised",
    "CHF 1 200 000 budget",
    "1 000 000 PLN",
    "10 000 000\u002b users",
    "5 000 000 000 stars",
    "he paid 2 345 678 cash",
    "1 500 000 EUR",
    "it cost 1\u00a0200\u00a0000 euros",
    "1\u202f000\u202f000 views",
    "3 250 000 inhabitants",
    "e \u003d 2.718281828459045",
    "speed of light 299 792 458 m/s",
    "population: 38 000 000",
    # ---- S-12 versions
    "Windows 10.0.22631 is installed",
    "build 10.0.19045.3693 failed",
    "chrome 118.0.5993.88 crashed",
    "ubuntu 22.04.3 works",
    "kernel 6.5.0\u002d14 is fine",
    "node 18.17.1 and npm 9.6.7",
    "firefox 121.0.1 is out",
    "android 14.0.0 on the phone",
    "macOS 14.2.1 broke it",
    "iOS 17.4.1 broke it",
    "version 3.12.4567 of the tool",
    "version 11.0.22621 installed",
    "SDK 33.0.1 and build\u002dtools 34.0.0",
    "Docker 24.0.7 works",
    "chrome 120.0.6099.109 is out",
    "Section 12.4.5.6 says no",
    "firmware 1.0.0.0",
    "see section 4.2.1.3 of the manual",
    "Windows 11 build 10.0.26100",
    "Postgres 16.1.2 and Redis 7.2.4",
    "I run Python 3.11.5 here",
    "Android 14.0.0 on the pixel",
    "python 3.12.1 and pip 23.3.1",
    "node v20.10.0",
    "gcc 13.2.0 here",
    "kubectl 1.28.4",
    "firefox 120.0.1",
    "ruby 3.3.0",
    "ubuntu 22.04.3 LTS",
    "macOS 14.1.2 (23B92)",
    "Xcode 15.0.1 (15A507)",
    # ---- numbers that are dates, scores, times
    "12.03.2024 14:30",
    "2024\u002d03\u002d12 17:58:16",
    "pages 123\u002d456",
    "scores 21\u002d19, 18\u002d21, 15\u002d12",
    "iPhone 15 Pro Max 256GB 1599 USD",
    "call me at 5",
    "see you at 7.30",
    "ok.thanks",
    "i.e. soon",
    "bp 120 over 80",
    "the postfach is full",
    "r/annak",
    "call 911",
    "my pin is 4821",
    "room 305 floor 3",
    "flight LH 1234",
    "gate 12 seat 34A",
    "the code 123456 expires",
    "ticket 12345",
    "score 21\u002d19 18\u002d21",
    "12:30\u002d13:45",
    "pages 12\u002d14",
    "2020\u002d2024",
    "1/2 cup",
    "50/50 chance",
    "24/7 support",
    "IMG_20240312_175816.jpg",
    "v2.3.4\u002dbeta.5",
    "3.5 GHz and 16 GB RAM",
    "5G coverage",
    "wifi 2.4 GHz",
    "iso 400 f/2.8 1/200s",
]

# the lines the second audit reported (S-10, S-11, S-12, D7), with the exact answer
REPORTED = [
    ("i live at 221b baker street", "i live at [address]"),
    ("come to 10 downing street", "come to [address]"),
    ("vivo en calle mayor 5", "vivo en [address]"),
    ("habito en via roma 3", "habito en [address]"),
    ("j'habite rue de la paix 12", "j'habite [address]"),
    ("moro na rua augusta 100", "moro na [address]"),
    ("piazza navona 4", "[address]"),
    ("ul. długa 5/12", "[address]"),
    ("plac zbawiciela 3", "[address]"),
    ("ulicy Długiej 5", "[address]"),
    ("i live at 42 maple street", "i live at [address]"),
    ("vivo en calle mayor 5, madrid", "vivo en [address], madrid"),
    ("mieszkam na ul. długa 5/12", "mieszkam na [address]"),
    ("ulicę Kwiatową 7 m. 3", "[address]"),
    ("Plac Zbawiciela 3, Warszawa", "[address], Warszawa"),
    ("carrer de balmes 20, 08007 Barcelona", "[address]"),
    ("Paseo de Gracia 43 2º 1ª, 08007 Barcelona", "[address]"),
    ("1600 Pennsylvania Avenue NW, Washington, DC 20500", "[address]"),
    ("I live in a street with 5 houses", "I live in a street with 5 houses"),
    ("avenue of approach 3 times", "avenue of approach 3 times"),
    ("main street shops 2 miles", "main street shops 2 miles"),
    ("call 600 100 777 ul. Kwiatowa 7", "call [phone] [address]"),
    ("konto: 61 1090 1014 0000 0712 1981 2874", "konto: [phone]"),
    ("pl61 1090 1014 0000 0712 1981 2874", "[phone]"),
    ("PL 61 1090 1014 0000 0712 1981 2874", "[phone]"),
    ("IBAN PL61109010140000071219812874", "IBAN [phone]"),
    ("see 10.0.0.36/status", "see [link]"),
    ("discord: annak#4401", "discord: [handle]"),
    ("skype: live:annak_46", "skype: [handle]"),
    ("ipv6 2001:db8:85a3::8a2e:370:7334 is the box", "ipv6 [link] is the box"),
    ("fe80::1ff:fe23:4567:890a", "[link]"),
    ("600\u200b100\u200b208", "[phone]"),
    ("6\u200b0\u200b0 1\u200b0\u200b0 209", "[phone]"),
    ("price is 1 000 000 zlotych", "price is 1 000 000 zlotych"),
    ("he earns 1 000 000 a year", "he earns 1 000 000 a year"),
    ("Windows 10.0.19045", "Windows 10.0.19045"),
    ("ça coûte 1 000 000 d'euros lol", "ça coûte 1 000 000 d'euros lol"),
    ("I am u/johnsmith on there", "I am [handle] on there"),
    ("Snapchat \u002d johnsmith", "Snapchat \u002d [handle]"),
    ("discord is john#1234", "discord is [handle]"),
    ("localhost:8080", "[link]"),
    ("10.0.0.5:22", "[link]"),
    ("abcdefghijklmnop.onion", "[link]"),
    ("skype: live:john.smith", "skype: [handle]"),
    ("Washington, DC 20500", "Washington, [address]"),
    ("what3words: filled.count.soap", "[address]"),
    ("///filled.count.soap", "[address]"),
    ("my number is five five five one two three four five six seven", "my number is [phone]"),
    ("write me at user37 at example dot com", "write me at [email]"),
    ("my email: sam.rivers19 [at] gmail [dot] com", "my email: [email]"),
    ("Meine Mail: klaus.berg28(at)gmx(punkt)de", "Meine Mail: [email]"),
    ("mi correo es lucia.perez46 arroba hotmail punto com", "mi correo es [email]"),
    ("psn id AnnaPlays54", "psn id [handle]"),
    ("DNI 12345678Z", "DNI [phone]"),
    ("NIE: X1234567L", "NIE: [phone]"),
    ("passport number AB1234567", "passport number [phone]"),
    ("we lost 21\u002d19 18\u002d21 21\u002d15", "we lost 21\u002d19 18\u002d21 21\u002d15"),
    ("\u002b48.600.100.200", "[phone]"),
    ("tel.600100200", "tel.[phone]"),
    ("I paid 12345 to Bob", "I paid 12345 to Bob"),
]


def test_the_tables_are_big_enough():
    assert len(MUST_MASK) >= 250 and len(MUST_KEEP) >= 330 and len(REPORTED) >= 25


def kinds(text):
    return {t for t in mask.PLACEHOLDERS if t in text}


@pytest.mark.parametrize("text,gone", MUST_MASK, ids=[t[:48] for t, _g in MUST_MASK])
def test_contact_details_are_masked_in_any_case_and_language(text, gone):
    out = mask.mask_text(text)
    assert out != text and kinds(out), out
    for raw in gone: assert raw not in out, (raw, out)


@pytest.mark.parametrize("text", MUST_KEEP, ids=[t[:48] for t in MUST_KEEP])
def test_harmless_text_is_left_alone(text):
    assert mask.mask_text(text) == text


@pytest.mark.parametrize("text,want", REPORTED, ids=[t[:48] for t, _w in REPORTED])
def test_the_lines_the_checkers_reported(text, want):
    assert mask.mask_text(text) == want


@pytest.mark.parametrize("text", [t for t, _g in MUST_MASK] + MUST_KEEP + [t for t, _w in REPORTED], ids=lambda t: t[:48])
def test_masking_twice_changes_nothing(text):
    once = mask.mask_text(text); assert mask.mask_text(once) == once                       # the store and the export mask again


def test_order_numbers_keep_their_word_but_a_bare_number_is_still_a_phone_number():
    for t in ("order #1234567 has shipped", "ticket 4829173 is closed", "invoice number 20240312 attached", "ref 998877665544 on the form", "my order number is 1234567", "your tracking number is 9400111899223"):
        assert mask.mask_text(t) == t, t
    for t in ("call 5551234567", "my number is 5551234567", "whatsapp me on 600100200", "Phone:5551234568", "number 5551234567", "ref me on 5551234567"):
        assert "[phone]" in mask.mask_text(t), t
    assert mask.mask_text("call me") == "call me"


def test_a_plus_makes_a_phone_number_even_when_the_digits_look_like_an_amount():
    assert mask.mask_text("+48.600.100.200") == "[phone]" and mask.mask_text("+48 600 100 200") == "[phone]" and mask.mask_text("1 000 000") == "1 000 000"


def test_three_groups_of_three_are_a_phone_number_unless_a_price_or_a_count_stands_next_to_them():
    assert mask.mask_text("call 600 100 200") == "call [phone]" and mask.mask_text("zadzwoń 600 100 200 teraz") == "zadzwoń [phone] teraz"
    for t in ("600 100 200 zł", "$600 100 200", "123 456 789 views", "3 250 000 inhabitants", "speed of light 299 792 458 m/s"): assert mask.mask_text(t) == t, t


def test_invisible_characters_next_to_plain_ones_are_dropped_but_emoji_and_other_scripts_keep_theirs():
    zw = "​"
    assert mask.mask_text(f"6{zw}0{zw}0 1{zw}0{zw}0 209") == "[phone]" and mask.mask_text(f"anna.kowalska{zw}@gmail.com") == "[email]" and mask.mask_text("anna.kowalska＠gmail.com") == "[email]"
    family = "\U0001f468‍\U0001f469‍\U0001f467 ok"; persian = "می‌خواهم"
    assert mask.mask_text(family) == family and mask.mask_text(persian) == persian
    assert mask.mask_text("k​i​l​l") == "kill"                                    # the hand-off screen runs on the original text; a model gets the clean one


def test_loopback_and_plain_versions_are_not_addresses():
    for t in ("127.0.0.1 is localhost", "::1 is the same", "std::vector is slow", "1.2.3.4 is the version", "use 4.5.6.7 as the pattern", "10::30 maybe"): assert mask.mask_text(t) == t, t
    assert mask.mask_text("localhost:8080") == "[link]" and mask.mask_text("127.0.0.1:8080") == "[link]" and mask.mask_text("ping 10.0.0.1") == "ping [link]"


def test_a_state_in_the_zip_rule_must_be_a_state_in_capitals():
    """The old rule masked any 5-digit number before any two-letter word, in any case."""
    for t in ("I paid 12345 to Bob", "the code is 90210 ok", "we need 54321 of them", "room 10101 on the left", "OK 12345 is the code", "in 20500 steps"): assert mask.mask_text(t) == t, t
    assert mask.mask_text("Seattle, WA 98101") == "Seattle, [address]" and mask.mask_text("seattle, wa 98101") == "seattle, [address]"


# ---- speed ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

N = 20000
HOSTILE = {
    "dash runs": "a-" * (N // 2), "dash and capital": "-A" * (N // 2), "apostrophes": "'A" * (N // 2), "k1ll": "k1ll-" * (N // 5), "dots": "a." * (N // 2), "digits and dashes": "- 5" * (N // 3), "000-": " 000-" * (N // 5),
    "street then spaces": "Calle Mayor 5" + " " * N + "x", "street name then spaces": "Calle Mayor" + " " * N + "x", "ul then spaces": "ul. Dluga" + " " * N + "x", "lower street then spaces": "calle mayor 5" + " " * N + "x",
    "number first then spaces": "5 elm road" + " " * N + "x", "tabs": "calle mayor 5" + "\t" * N + "x", "newlines": "5 Elm Road" + "\n" * N + "x", "nbsp": "via roma 3" + " " * N + "x",
    "city run": "5 elm road, " + "a-" * (N // 2), "city words": "5 elm road, " + "ab " * (N // 3), "zip city run": "calle mayor 5, 28013 " + "a-" * (N // 2), "name run": "calle " + "a-" * (N // 2) + " 5",
    "name words": "calle " + "ab " * (N // 3) + "5", "number first words": "5 " + "ab " * (N // 3) + "road", "name street words": "ab " * (N // 3) + "street 5", "rue words": "5 rue " + "ab " * (N // 3),
    "many calle": "calle a 1 " * (N // 10), "many rue": "5 rue a " * (N // 8), "many roads": "5 elm road, a " * (N // 14), "many de": "calle " + "de " * (N // 3) + "5", "zero width": "​" * N, "zero width between": "a​" * (N // 2),
    "what3words then spaces": "what3words" + " " * N + "x", "passport then spaces": "passport" + " " * N + "x", "digit pairs": "1 " * (N // 2) + "x", "phone then x": "55 " * (N // 3) + "x", "email local": "a." * (N // 2) + "@",
    "at words": "a at " * (N // 5), "dot words": "a dot " * (N // 6), "digit words": "one one two three four five six seven " * (N // 38), "labels": "ig: " * (N // 4), "dash handles": "instagram - a " * (N // 14),
    "tags": "discord is a#1 " * (N // 15), "trail labels": "a_b on instagram " * (N // 17), "colons": "a:" * (N // 2), "double colons": "1::" * (N // 3), "dotted quads": "1.1.1." * (N // 6), "full quads": "255.255.255.255 " * (N // 16),
    "states": "NY " * (N // 3), "comma states": ", ny 1" * (N // 5), "coordinates": "51.5074, " * (N // 9), "iban words": "pl61 " + "1234 " * (N // 5), "country codes": "pl 61 " * (N // 6), "groups": "61 1234 " * (N // 8),
    "brackets": "a[.]" * (N // 4), "open brackets": "a (" * (N // 3), "store links": "a-b.store " * (N // 10), "reddit": "u/a " * (N // 4), "long reddit": "u/" + "a" * N, "mixed": "see youtu.be/x, call 555-123-4567 @bob IG: bob_1 " * (N // 50),
}


@pytest.mark.parametrize("name", sorted(HOSTILE))
def test_masking_is_fast_on_hostile_text(name):
    """Every rule is linear. The slowest of these took 5 to 8 seconds before this audit (dash runs, spaces after a street); now each takes a few hundredths of a second."""
    t0 = time.perf_counter(); mask.mask_text(HOSTILE[name]); took = time.perf_counter() - t0
    assert took < 1.0, f"{name}: {took:.2f} s"


def test_the_mask_of_a_20000_message_chat_takes_seconds_not_minutes_and_hides_what_it_should():
    rnd = random.Random(7)
    pool = ["ok so I was thinking we could meet tomorrow at the cafe near the station if you are free", "Or maybe on Friday after work, I have 3 meetings and a call at 5.", "Thanks! See you soon.",
            "Did you see the game last night? 21-19 what a finish.", "It costs about 12.50 plus tax, so 2 500 000 would be too much.", "Let me know. I paid 250 euros for it and the 5 bus was late.",
            "Version 2.1.3 is out, Windows 10.0.19045 works.", "We walked 5 minutes down the street and 3 miles along the road.", "Haha no way, i.e. next week.", "Order #1234567 has shipped, ticket 4829173 is closed."]
    msgs = [" ".join(rnd.choice(pool) for _ in range(rnd.randint(1, 4))) for _ in range(20000)]
    for i in range(0, 20000, 100): msgs[i] += " call 555 123 4567 or mail bob@example.com or see youtu.be/abc, I live at 12 baker street and my ip is 10.0.0.7"
    t0 = time.perf_counter(); out = [mask.mask_text(m) for m in msgs]; took = time.perf_counter() - t0
    assert took < 10.0, f"{took:.1f} s"
    hit = [o for i, o in enumerate(out) if i % 100 == 0]
    assert all("[phone]" in o and "[email]" in o and "[link]" in o and "[address]" in o and "555 123" not in o and "bob@" not in o and "baker street" not in o and "10.0.0.7" not in o for o in hit)
    assert all(o == m for i, (o, m) in enumerate(zip(out, msgs)) if i % 100)                    # the other 19,800 messages stay exactly as they were


def test_the_one_pass_phone_scan_gives_what_the_regex_gives():
    """`_phones` reads each run of digits and separators once; it must find exactly what PHONE finds with the same rules."""
    rnd = random.Random(1); alpha = list("0123456789" * 3) + list("   -..()+:/#_ax A –,") + ["٣", "５"]
    for _ in range(20000):
        t = "".join(rnd.choice(alpha) for _ in range(rnd.randint(0, 40)))
        assert mask._phones(t) == mask.PHONE.sub(mask._phone, t), repr(t)


# ---- what leaves the computer -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------


NEW_FORMS = ("see 10.0.0.36/status, ipv6 2001:db8:85a3::8a2e:370:7334, localhost:8080, hidden.onion1234abcd.onion, u/canary_reddit7, discord: canary#4401, skype: live:canary_sk7, Snapchat - canarysnap7, "
             "i live at 42 canary lane, vivo en calle canario 5, ul. kanarkowa 5/12, pl61 1090 1014 0000 0712 1981 2874, Washington, DC 20500, call 600 100 777 ul. Kwiatowa 7")
GONE = ("10.0.0.36", "8a2e:370:7334", "localhost:8080", "hidden.onion", "canary_reddit7", "canary#4401", "canary_sk7", "canarysnap7", "canary lane", "canario", "kanarkowa", "1090 1014", "20500", "100 777", "Kwiatowa")


def test_the_new_forms_never_reach_a_model(monkeypatch):
    callers.set_stopped(False); sent = []

    def handler(req):
        sent.append(req.content.decode())
        return httpx.Response(200, json={"message": {"content": "{}"}, "content": [{"type": "text", "text": "{}"}], "stop_reason": "end_turn"})
    monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(handler))
    secrets_mem.set_key("sk-ant-test-0000")
    asyncio.run(callers.OllamaCaller()(NEW_FORMS, NEW_FORMS, "m", None)); asyncio.run(callers.AnthropicCaller()(NEW_FORMS, NEW_FORMS, "m", None))
    secrets_mem.clear_key()
    assert len(sent) == 2
    for body in sent:
        for raw in GONE: assert raw not in body, raw
        assert "[link]" in body and "[handle]" in body and "[address]" in body and "[phone]" in body


def test_a_whole_run_through_the_real_cli_caller_sends_none_of_the_new_forms(monkeypatch):
    callers.set_stopped(False); stdin = []
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude")

    class P:
        returncode = 0

        def communicate(self, prompt, timeout=None):
            stdin.append(prompt)
            if "soft signals" in prompt: return json.dumps({"result": json.dumps({"observations": []})}), ""
            if "name PATTERNS" in prompt: return json.dumps({"result": json.dumps({"patterns": []})}), ""
            nums = [int(n) for n in re.findall(r"^(?:>>| )\s?(\d+)\. [A-Z]: ", prompt, re.M)]
            return json.dumps({"result": json.dumps({"seen": max(nums, default=0), "r": []})}), ""

        def poll(self): return 0
        def kill(self): pass
    monkeypatch.setattr(callers, "_spawn", lambda a, c, e: P())
    rows = [("Marla", "Why are you ignoring me? Answer me now! " + NEW_FORMS), ("Ted", "I said I will look tonight. I am busy this week, sorry."), ("Marla", "Answer me. Why do you keep ignoring me? Come over, just once."),
            ("Ted", "Please stop pushing me, I need space right now."), ("Marla", "After all I have done for you, you owe me. Come on, just one more time."), ("Ted", "No. I said no already.")]
    msgs = [dict(n=i, who=w, text=t, t=1_700_000_000.0 + i * 600) for i, (w, t) in enumerate(rows, 1)]
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine={"key": "claude_cli", "model": "haiku", "mode": "screening"}, context={"key": "general", "areas": []})
    r = pipeline.run(msgs, req, callers.ClaudeCliCaller())
    blob = "\n".join(stdin)
    assert len(stdin) >= 3 and "[address]" in blob and "[handle]" in blob and "[link]" in blob
    for raw in GONE: assert raw not in blob, raw
    assert r["summary"]["messages_read"] == 6                                                   # all six were read (the masked text only goes to the model; the result is built from the original)


def test_a_kept_quote_hides_the_new_forms_too():
    n = RI.Names(["Zed Zeta", "Yan Ypsilon"], RI.Labels())
    out = RI.mask_text(NEW_FORMS, n)
    for raw in GONE: assert raw not in out, (raw, out)


def test_the_system_prompts_and_a_demo_chat_survive_the_new_rules_unchanged():
    from ptb_app import big_picture, chat, hints, patterns_ai as pai, review_export as RX, verify
    from ptb_app.engine import ptb_prompt
    for p in (hints.system_prompt(), pai.system_prompt(), pai.polish_system(), chat.SYSTEM, RX.SYSTEM_PROMPT, verify.system_prompt("screening"), verify.system_prompt("in_depth"), ptb_prompt.system_prompt("base"), ptb_prompt.system_prompt("tuned")):
        assert mask.mask_text(p) == p
    sample = open(mask.__file__.replace("mask.py", "sample_chat.txt"), encoding="utf-8").read()
    assert mask.mask_text(sample) == sample                                                     # the demo chat has no contact details and comes out as it went in
    data = 'DATA (JSON): {"file":{"messages":348,"people":["Anna","Ben"],"first":"2026-07-28T17:58:16+00:00","last":"2026-10-30T09:05:00+00:00","chars":1234567},"choices":{"timeframe":{"mode":"last_days","days":30}}}'
    assert mask.mask_text(data) == data
    lines = [f"[{i}] P{1 + i % 2}: {t}" for i, t in enumerate(["Please send the invoice for the Anna project before Friday, it is 12 days late and she said the fee is 5K.", "I was busy, sorry. See you at 10:30 on 12.03.2024?",
                                                              "We lost 21-19 18-21 21-15 last night, 3 sets in 2 hours.", "The 5 bus runs along main street every day and the road trip took 3 days.", "ok.thanks, i.e. tomorrow"], 1)]
    assert mask.mask_text("\n".join(lines)) == "\n".join(lines)


def test_the_placeholders_are_still_the_five_the_rest_of_the_app_knows():
    assert mask.PLACEHOLDERS == ("[email]", "[phone]", "[link]", "[address]", "[handle]") and mask.unmask_words("[link] [address] [handle] [phone] [email]") == "a link an address a handle a phone number an email address"


def test_a_phone_number_typed_with_emoji_keycap_digits_is_masked_and_a_short_list_is_not():
    def keys(d, sep=""): return sep.join(c + "️⃣" for c in d)
    assert mask.mask_text("call " + keys("5551234") + " now") == "call [phone] now" and mask.mask_text("x " + keys("5551234567", "-") + "!") == "x [phone]!"
    short = "1️⃣ first 2️⃣ second 3️⃣ third"
    assert mask.mask_text(short) == short and mask.mask_text("pick " + keys("123456")) == "pick " + keys("123456")


def test_a_po_box_in_another_language_and_a_degrees_minutes_position_are_masked():
    for t in ("Postfach 1234, 10115 Berlin", "Apartado de correos 123, 28001 Madrid", "Boîte postale 123, 75001 Paris", "Skrytka pocztowa 123", "52°13'46\"N 21°00'44\"E", "52° 13' N, 21° 0' E"):
        assert mask.mask_text(t) == "[address]", t
    for t in ("bp 120 over 80", "the postfach is full", "turn 90° left then 45° right"): assert mask.mask_text(t) == t, t


def test_eight_digits_in_groups_of_two_three_three_stay_a_phone_number_unless_a_price_or_a_count_is_next_to_them():
    """Latvia and Slovenia write a local mobile number as 21 234 567; one digit and two groups of three (1 000 000) is an amount whatever stands next to it."""
    for t, want in (("call 21 234 567", "call [phone]"), ("mój numer 40 123 456", "mój numer [phone]"), ("zadzwoń na 69 123 456 jutro", "zadzwoń na [phone] jutro")): assert mask.mask_text(t) == want, t
    for t in ("we got 12 345 678 views", "he makes 12 345 678 a year", "$ 12 345 678 raised", "price is 12 345 678", "his salary: 12 345 678", "the flat costs 12 500 000 zł", "1 000 000", "he earns 1 500 000 a year"):
        assert mask.mask_text(t) == t, t
