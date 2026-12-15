package io.github.maallsipsecmaker.fooddiary.data

import org.json.JSONArray
import org.json.JSONObject

data class EntryData(
    val type: String,
    val at: String,
    val notes: String = "",
    // meal
    val food: String = "",
    val brand: String = "",
    val amount: String = "",
    val prep: String = "",
    val source: String = "",
    val firstTime: Boolean = false,
    val allergens: List<String> = emptyList(),
    val traces: List<String> = emptyList(),
    val triggers: List<String> = emptyList(),
    // symptom
    val tags: List<String> = emptyList(),
    val other: String = "",
    val severity: Int = 1,
    val mealId: String? = null,
    val delayMin: Int? = null,
    val duration: String = "",
    val action: String = "",
    // stool
    val bristol: Int = 4
) {
    fun toServerJson(): JSONObject {
        val o = JSONObject()
        o.put("type", type)
        o.put("at", at)
        o.put("notes", notes)
        when (type) {
            "meal" -> {
                o.put("food", food)
                o.put("brand", brand)
                o.put("amount", amount)
                o.put("prep", prep)
                o.put("source", source)
                o.put("firstTime", firstTime)
                o.put("allergens", JSONArray(allergens))
                o.put("traces", JSONArray(traces))
                o.put("triggers", JSONArray(triggers))
            }
            "stool" -> {
                o.put("bristol", bristol)
            }
            "symptom" -> {
                o.put("tags", JSONArray(tags))
                o.put("other", other)
                o.put("severity", severity)
                if (mealId != null) o.put("mealId", mealId) else o.put("mealId", JSONObject.NULL)
                if (delayMin != null) o.put("delayMin", delayMin) else o.put("delayMin", JSONObject.NULL)
                o.put("duration", duration)
                o.put("action", action)
            }
        }
        return o
    }

    companion object {
        fun fromJsonString(raw: String): EntryData {
            val o = JSONObject(raw)
            fun strList(key: String): List<String> {
                val arr = o.optJSONArray(key) ?: return emptyList()
                return (0 until arr.length()).mapNotNull { arr.optString(it, null) }.filter { it.isNotBlank() }
            }
            val mealIdRaw = if (o.isNull("mealId")) null else o.optString("mealId", "").ifBlank { null }
            val delayRaw = if (o.isNull("delayMin") || !o.has("delayMin")) null else o.optInt("delayMin")
            return EntryData(
                type = o.optString("type", "meal"),
                at = o.optString("at", ""),
                notes = o.optString("notes", ""),
                food = o.optString("food", ""),
                brand = o.optString("brand", ""),
                amount = o.optString("amount", ""),
                prep = o.optString("prep", ""),
                source = o.optString("source", ""),
                firstTime = o.optBoolean("firstTime", false),
                allergens = strList("allergens"),
                traces = strList("traces"),
                triggers = strList("triggers"),
                tags = strList("tags"),
                other = o.optString("other", ""),
                severity = o.optInt("severity", 1),
                mealId = mealIdRaw,
                delayMin = delayRaw,
                duration = o.optString("duration", ""),
                action = o.optString("action", ""),
                bristol = o.optInt("bristol", 4)
            )
        }
    }
}
