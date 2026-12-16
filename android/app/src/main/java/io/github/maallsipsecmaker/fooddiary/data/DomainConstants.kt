package io.github.maallsipsecmaker.fooddiary.data

import io.github.maallsipsecmaker.fooddiary.i18n.I18n
import java.security.SecureRandom
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

enum class ThemeMode(val code: String) {
    SYSTEM("system"),
    LIGHT("light"),
    DARK("dark");

    companion object {
        fun fromCode(code: String?): ThemeMode = entries.firstOrNull { it.code.equals(code, ignoreCase = true) } ?: SYSTEM
    }
}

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

    // Megjelenített nevek a szótárból (a tárolt érték magyar marad); lang = nyelvkód
    fun allergenLabel(v: String, lang: String) = I18n.tv(lang, "alg", v)
    fun triggerLabel(v: String, lang: String) = I18n.tv(lang, "trig", v)
    fun sourceLabel(v: String, lang: String) = I18n.tv(lang, "source", v)
    fun prepLabel(v: String, lang: String) = I18n.tv(lang, "prep", v)
    fun durationLabel(v: String, lang: String) = I18n.tv(lang, "dur", v)
    fun symptomGroupLabel(v: String, lang: String) = I18n.tv(lang, "tagGroup", v)
    fun symptomTagLabel(v: String, lang: String) = I18n.tv(lang, "tag", v)
    /** Hosszú leírás (űrlap) és rövid (napló) */
    fun bristolLabel(num: Int, lang: String) = I18n.t(lang, "form.bristol.$num")
    fun bristolShort(num: Int, lang: String) = I18n.t(lang, "bristol.$num")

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
