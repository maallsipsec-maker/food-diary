package io.github.maallsipsecmaker.fooddiary.data

import java.security.SecureRandom
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

object DomainConstants {
    val ALLERGENS = listOf(
        "Glutén", "Rákfélék", "Tojás", "Hal", "Földimogyoró", "Szója", "Tej",
        "Diófélék", "Zeller", "Mustár", "Szezámmag", "Szulfit", "Csillagfürt", "Puhatestűek"
    )

    val TRIGGERS = listOf(
        "Hagyma / fokhagyma",
        "Magas hisztamin / hosszú főzés",
        "Zsíros / olajban sült",
        "Tejföl / laktóz",
        "Cukros / édes",
        "Fűszeres / csípős",
        "Savas / paradicsomos",
        "Koffein / kakaó"
    )

    val SOURCES = listOf(
        "Házi",
        "Ipari konyha / étterem",
        "Kényelmi étel (bolti, kész)"
    )

    val PREPS = listOf(
        "nyers", "főtt", "párolt", "sült", "pürésített", "egyéb"
    )

    val DURATIONS = listOf(
        "még tart",
        "15 percnél rövidebb",
        "15–60 perc",
        "1–3 óra",
        "3 óránál hosszabb",
        "egy napnál tovább"
    )

    val SYMPTOM_GROUPS: List<Pair<String, List<String>>> = listOf(
        "Bőr" to listOf("Csalánkiütés", "Kiütés, vörös foltok", "Viszketés", "Ekcéma fellángolása", "Szájkörüli pír"),
        "Emésztés" to listOf("Hányinger", "Hányás", "Hasfájás", "Hasmenés", "Puffadás", "Véres vagy nyálkás széklet"),
        "Légutak, szem" to listOf("Orrfolyás, tüsszögés", "Köhögés", "Szemviszketés, könnyezés"),
        "Egyéb" to listOf("Fejfájás", "Nyugtalanság, sírás"),
        "Azonnali ellátást igényel" to listOf(
            "Légzési nehézség",
            "Arc-, ajak- vagy nyelvduzzanat",
            "Ismétlődő hányás",
            "Elájulás, nagyon aluszékony"
        )
    )

    val BRISTOL_LABELS = mapOf(
        1 to "1 – Különálló kemény bogyók (székrekedés)",
        2 to "2 – Hurka alakú, de rögös",
        3 to "3 – Hurka alakú, repedezett felszínű (normál)",
        4 to "4 – Sima, puha hurka (ideális)",
        5 to "5 – Puha darabok éles szélekkel (hasmenés felé)",
        6 to "6 – Pépes darabok szaggatott szélekkel (hasmenés)",
        7 to "7 – Teljesen folyékony (hasmenés)"
    )

    val AT_FORMATTER: DateTimeFormatter = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm")
    val DATE_FORMATTER: DateTimeFormatter = DateTimeFormatter.ofPattern("yyyy-MM-dd")

    private val rng = SecureRandom()

    /** 16 karakteres kisbetűs hex azonosító (egyezik a szerver ID_RE = ^[0-9a-f]{16}$ szabályával). */
    fun newHexId16(): String {
        val bytes = ByteArray(8)
        rng.nextBytes(bytes)
        return bytes.joinToString("") { "%02x".format(it) }
    }

    fun nowAtString(): String = LocalDateTime.now().format(AT_FORMATTER)
}
