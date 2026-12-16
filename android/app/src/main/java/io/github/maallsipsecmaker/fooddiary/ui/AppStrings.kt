package io.github.maallsipsecmaker.fooddiary.ui

import androidx.compose.runtime.staticCompositionLocalOf
import io.github.maallsipsecmaker.fooddiary.i18n.I18n

/**
 * A felület szövegei az adott nyelven. Minden szöveg a szótárból jön (assets/i18n, lásd I18n):
 * a webes felülettel közös kulcsok (pl. "form.food") és az Android-specifikusak ("and.*").
 */
class AppStrings(val lang: String) {
    private fun t(key: String, vararg p: Pair<String, Any?>) = I18n.t(lang, key, *p)

    /** Időtartam a webbel azonos formában: "40 perc", "1 óra 20 perc" */
    fun delay(min: Int): String = when {
        min < 60 -> t("delay.min", "n" to min)
        min % 60 == 0 -> t("delay.hour", "h" to min / 60)
        else -> t("delay.hourMin", "h" to min / 60, "m" to min % 60)
    }

    val appTitle = t("app.title")
    val pairingSubtitle = t("and.pairSubtitle")
    val serverUrlLabel = t("and.serverUrl")
    val serverUrlPlaceholder = t("and.serverUrlPh")
    val usernameLabel = t("login.user")
    val passwordLabel = t("login.password")
    val showPassword = t("login.showPw")
    val hidePassword = t("login.hidePw")
    val connectButton = t("and.connect")
    val connectingButton = t("and.connecting")
    val connectionFailedDefault = t("login.err.failed")

    val languageLabel = t("lang.label")
    val themeLabel = t("theme.group")
    val themeSystem = t("and.themeSystem")
    val themeLight = t("theme.light.title")
    val themeDark = t("theme.dark.title")

    val defaultDiaryTitle = t("nav.log")
    val switchProfileDesc = t("and.switchProfile")
    val webReportMenu = t("and.webReport")
    val webReportIconDesc = t("and.webReport")
    val disconnectMenu = t("and.disconnect")
    val syncIconDesc = t("and.syncNow")

    val tabLog = t("nav.log")
    fun tabPhases(n: Int) = t("and.tabPhases", "n" to n)

    val syncExpired = t("and.syncExpired")
    fun syncOfflineQueue(n: Int) = t("and.syncQueue", "n" to n)
    fun syncOfflineError(e: String) = t("and.syncOffline", "e" to e)
    fun syncFailed(n: Int) = t("and.syncFailed", "n" to n)
    val syncReadyWord = t("and.syncReady")
    fun syncOk(time: String, host: String) = t("and.syncOk", "t" to time, "h" to host)

    val addMealBtn = t("bar.meal")
    val addSymptomBtn = t("bar.symptom")
    val addStoolBtn = t("bar.stool")
    val addPhaseBtn = t("phase.add")

    val filterAll = t("filter.all")
    val filterMeals = t("filter.meals")
    val filterSymptoms = t("filter.symptoms")
    val filterStool = t("filter.stool")

    val emptyEntries = t("log.empty.title") + ". " + t("log.empty.write")
    val emptyPhases = t("phase.empty")
    fun todayLabel(day: String) = t("day.today", "d" to day)
    fun yesterdayLabel(day: String) = t("day.yesterday", "d" to day)

    val badgeMeal = t("and.badge.meal")
    val badgeSymptom = t("and.badge.symptom")
    val badgeStool = t("and.badge.stool")
    val pendingUpload = t("and.pending")
    val editDesc = t("common.edit")
    val deleteDesc = t("common.delete")
    val firstTimeSuffix = t("rep.firstTime")
    fun allergensPrefix(list: String) = t("rep.algs", "v" to list)
    fun tracesPrefix(list: String) = t("rep.trace", "v" to list)
    fun triggersPrefix(list: String) = t("rep.trigs", "v" to list)
    val sevMild = t("sev.1")
    val sevModerate = t("sev.2")
    val sevSevere = t("sev.3")
    fun afterMealPrefix(food: String, min: Int?): String {
        val base = t("and.afterMeal", "food" to food)
        return if (min != null && min >= 0) "$base (${t("delay.after", "d" to delay(min))})" else base
    }
    fun durationPrefix(d: String) = t("rep.duration", "v" to d)
    fun actionPrefix(a: String) = t("rep.action", "v" to a)
    fun notesPrefix(n: String) = t("rep.note", "v" to n)

    val deleteDialogTitle = t("and.deleteTitle")
    val deleteDialogBody = t("common.confirmDelete")
    val deleteConfirmBtn = t("common.yesDelete")
    val cancelBtn = t("common.cancel")
    val saveBtn = t("common.save")

    val phaseElimLong = t("phase.kind.elim")
    val phaseReintroLong = t("phase.kind.reintro")
    val phaseTreatLong = t("phase.kind.treat")
    val phaseOngoing = t("phase.ongoing")
    val deletePhaseDesc = t("common.delete")

    private fun what(kind: String) = t("form.title.$kind")
    fun editorTitle(kind: String, edit: Boolean) = t(if (edit) "form.title.edit" else "form.title.new", "what" to what(kind))
    val timestampLabel = t("and.atLabel")
    val foodLabel = t("col.food") + " *"
    val foodPlaceholder = t("form.foodPlaceholder")
    val brandLabel = t("form.brand")
    val amountLabel = t("form.amount")
    val prepSection = t("form.prep")
    val sourceSection = t("form.source")
    val firstTimeCheckbox = t("form.firstTime")
    val allergensSection = t("form.allergens")
    val tracesSection = t("form.traces")
    val triggersSection = t("form.triggers")
    val otherSymptomLabel = t("form.other")
    val severitySection = t("form.sev") + " *"
    val afterWhichMealSection = t("form.rel")
    val notLinkedToMeal = t("form.noMeal")
    val durationSection = t("form.duration")
    val actionLabel = t("form.action")
    val actionPlaceholder = t("form.actionPlaceholder")
    val bristolSection = t("form.bristol") + " *"
    val notesLabel = t("common.notes")

    val errInvalidTimestamp = t("and.errAt")
    val errEmptyFood = t("form.err.food")
    val errEmptySymptom = t("form.err.tags")

    val newPhaseTitle = t("and.newPhase")
    val phaseSubjectLabel = t("phase.form.subject") + " *"
    val phaseSubjectPlaceholder = t("phase.form.subjectPlaceholder")
    val phaseStartLabel = t("phase.form.start") + " *"
    val phaseEndLabel = t("phase.form.end")
    val errPhaseSubject = t("phase.err.subject")
    val errPhaseStart = t("phase.err.start")

    val reauthTitle = t("and.reauthTitle")
    val reauthBody = t("and.reauthBody")
    fun reauthPasswordLabel(user: String) = "$passwordLabel ($user)"
    val reauthLoginBtn = t("and.reauthBtn")
    val laterBtn = t("and.later")
    val wrongPasswordDefault = t("login.err.bad")
}

private val cache = HashMap<String, AppStrings>()

@Synchronized
fun stringsFor(lang: String): AppStrings = cache.getOrPut(lang) { AppStrings(lang) }

val LocalStrings = staticCompositionLocalOf { AppStrings(I18n.FALLBACK) }
