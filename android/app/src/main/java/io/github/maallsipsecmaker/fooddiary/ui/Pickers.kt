package io.github.maallsipsecmaker.fooddiary.ui

import android.text.format.DateFormat
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.Keyboard
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import io.github.maallsipsecmaker.fooddiary.i18n.I18n
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

private val AT = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm")
private val DAY = DateTimeFormatter.ISO_LOCAL_DATE

private fun dateLabel(d: LocalDate, lang: String): String =
    d.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(I18n.locale(lang)))

/**
 * Időpont-választó, mint egy ébresztőnél: a dátumra koppintva naptár, az órára koppintva óralap
 * (kézi bevitelre is átváltható), mellette „Most”. Az érték a szerver formátuma: "2026-12-16T08:30".
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DateTimeField(at: String, onChange: (String) -> Unit) {
    val s = LocalStrings.current
    val t = { key: String -> I18n.t(s.lang, key) }
    val dt = remember(at) { runCatching { LocalDateTime.parse(at, AT) }.getOrElse { LocalDateTime.now().withSecond(0).withNano(0) } }
    var pickDate by remember { mutableStateOf(false) }
    var pickTime by remember { mutableStateOf(false) }

    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(t("form.at"), style = MaterialTheme.typography.labelLarge)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            OutlinedButton(onClick = { pickDate = true }, contentPadding = PaddingValues(horizontal = 10.dp)) {
                Icon(Icons.Default.CalendarMonth, null, Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text(dateLabel(dt.toLocalDate(), s.lang))
            }
            OutlinedButton(onClick = { pickTime = true }, contentPadding = PaddingValues(horizontal = 10.dp)) {
                Icon(Icons.Default.Schedule, null, Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text(dt.toLocalTime().format(DateTimeFormatter.ofPattern("HH:mm")))
            }
            TextButton(onClick = { onChange(LocalDateTime.now().format(AT)) }) { Text(t("and.now")) }
        }
    }

    if (pickDate) {
        val state = rememberDatePickerState(
            initialSelectedDateMillis = dt.toLocalDate().atStartOfDay().toInstant(ZoneOffset.UTC).toEpochMilli()
        )
        DatePickerDialog(
            onDismissRequest = { pickDate = false },
            confirmButton = {
                TextButton(onClick = {
                    state.selectedDateMillis?.let { ms ->
                        val d = Instant.ofEpochMilli(ms).atZone(ZoneOffset.UTC).toLocalDate()
                        onChange(LocalDateTime.of(d, dt.toLocalTime()).format(AT))
                    }
                    pickDate = false
                }) { Text(t("and.ok")) }
            },
            dismissButton = { TextButton(onClick = { pickDate = false }) { Text(t("common.cancel")) } }
        ) { DatePicker(state = state) }
    }

    if (pickTime) {
        val context = LocalContext.current
        val state = rememberTimePickerState(
            initialHour = dt.hour,
            initialMinute = dt.minute,
            is24Hour = DateFormat.is24HourFormat(context)
        )
        var keyboard by remember { mutableStateOf(false) }
        AlertDialog(
            onDismissRequest = { pickTime = false },
            title = { Text(t("form.at")) },
            text = {
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
                    if (keyboard) TimeInput(state = state) else TimePicker(state = state)
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    onChange(LocalDateTime.of(dt.toLocalDate(), LocalTime.of(state.hour, state.minute)).format(AT))
                    pickTime = false
                }) { Text(t("and.ok")) }
            },
            dismissButton = {
                Row {
                    IconButton(onClick = { keyboard = !keyboard }) {
                        Icon(
                            if (keyboard) Icons.Default.Schedule else Icons.Default.Keyboard,
                            contentDescription = t(if (keyboard) "and.timeDial" else "and.timeKeyboard")
                        )
                    }
                    TextButton(onClick = { pickTime = false }) { Text(t("common.cancel")) }
                }
            }
        )
    }
}

/**
 * Dátumválasztó naptárral (szakasz kezdete / vége). Ha [emptyLabel] meg van adva, az érték üres is lehet
 * (pl. a szakasz vége: „folyamatban”). Az érték "2026-12-16" vagy "".
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DateField(label: String, value: String, emptyLabel: String? = null, onChange: (String) -> Unit) {
    val s = LocalStrings.current
    val t = { key: String -> I18n.t(s.lang, key) }
    val d = remember(value) { runCatching { LocalDate.parse(value, DAY) }.getOrNull() }
    var open by remember { mutableStateOf(false) }

    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(label, style = MaterialTheme.typography.labelLarge)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            OutlinedButton(onClick = { open = true }, contentPadding = PaddingValues(horizontal = 10.dp)) {
                Icon(Icons.Default.CalendarMonth, null, Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text(if (d != null) dateLabel(d, s.lang) else (emptyLabel ?: "—"))
            }
            if (emptyLabel != null && d != null) {
                TextButton(onClick = { onChange("") }) { Text(emptyLabel) }
            }
        }
    }

    if (open) {
        val state = rememberDatePickerState(
            initialSelectedDateMillis = (d ?: LocalDate.now()).atStartOfDay().toInstant(ZoneOffset.UTC).toEpochMilli()
        )
        DatePickerDialog(
            onDismissRequest = { open = false },
            confirmButton = {
                TextButton(onClick = {
                    state.selectedDateMillis?.let { ms ->
                        onChange(Instant.ofEpochMilli(ms).atZone(ZoneOffset.UTC).toLocalDate().format(DAY))
                    }
                    open = false
                }) { Text(t("and.ok")) }
            },
            dismissButton = { TextButton(onClick = { open = false }) { Text(t("common.cancel")) } }
        ) { DatePicker(state = state) }
    }
}
