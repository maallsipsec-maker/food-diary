package io.github.maallsipsecmaker.fooddiary.i18n

import android.content.Context
import android.content.res.AssetManager
import android.icu.text.PluralRules
import org.json.JSONObject
import java.util.Locale

/**
 * Szótárak az assets/i18n/<nyelv>.json fájlokból. Ezeket a tools/android_i18n.py állítja elő a webes
 * szótárakból (static/js/lang) és az android/i18n-android.json Android-szövegeiből, így a web és az app
 * ugyanazokat a fordításokat használja.
 *
 * t(lang, "kulcs", "n" to 3): a {n} helyére a paraméter kerül. Többes szám: a szótárérték objektum is lehet
 * ({"one": …, "few": …, "other": …}), az alakot az {n} alapján a nyelv szabálya választja ki.
 * tv(lang, "alg", "Tej"): tárolt (magyar) érték megjelenített neve; ha nincs fordítás, maga az érték.
 */
object I18n {
    const val FALLBACK = "hu"

    data class Lang(val code: String, val name: String)

    private lateinit var assets: AssetManager
    private val cache = HashMap<String, JSONObject>()
    var langs: List<Lang> = listOf(Lang(FALLBACK, "Magyar"))
        private set

    fun init(context: Context) {
        assets = context.applicationContext.assets
        runCatching {
            val arr = JSONObject(read("index.json")).getJSONArray("langs")
            langs = (0 until arr.length()).map { arr.getJSONArray(it).let { p -> Lang(p.getString(0), p.getString(1)) } }
        }
    }

    private fun read(name: String): String =
        assets.open("i18n/$name").bufferedReader(Charsets.UTF_8).use { it.readText() }

    @Synchronized
    private fun dict(code: String): JSONObject = cache.getOrPut(code) {
        runCatching { JSONObject(read("$code.json")) }.getOrElse { JSONObject() }
    }

    fun supported(code: String?): Boolean = code != null && langs.any { it.code == code }

    /** Alapnyelv: a telefon nyelve, ha van hozzá szótár, különben magyar. */
    fun deviceDefault(): String {
        val dev = Locale.getDefault().language
        return if (supported(dev)) dev else FALLBACK
    }

    fun locale(code: String): Locale = Locale.forLanguageTag(dict(code).optString("_locale", code))

    fun t(code: String, key: String, vararg params: Pair<String, Any?>): String {
        var v: Any? = dict(code).opt(key)
        if (v == null) v = dict(FALLBACK).opt(key)
        if (v == null) return key
        if (v is JSONObject) {
            val n = (params.firstOrNull { it.first == "n" }?.second as? Number)?.toDouble() ?: 0.0
            val cat = runCatching { PluralRules.forLocale(locale(code)).select(n) }.getOrDefault("other")
            v = v.optString(cat, v.optString("other"))
        }
        var s = v.toString()
        for ((k, p) in params) s = s.replace("{$k}", p?.toString() ?: "")
        return s
    }

    fun tv(code: String, kind: String, value: String): String =
        if (value.isBlank()) value else dict(code).optString("v.$kind.$value", value)
}
