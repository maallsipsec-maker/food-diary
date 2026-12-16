package io.github.maallsipsecmaker.fooddiary

import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.browser.customtabs.CustomTabsIntent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import io.github.maallsipsecmaker.fooddiary.data.*
import io.github.maallsipsecmaker.fooddiary.ui.*
import io.github.maallsipsecmaker.fooddiary.i18n.I18n
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.text.SimpleDateFormat
import java.time.Duration
import java.time.LocalDate
import java.time.LocalDateTime
import java.util.Date
import java.util.Locale

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val vm: DiaryViewModel = viewModel()
            val language by vm.language.collectAsState()
            val themeMode by vm.themeMode.collectAsState()
            val darkTheme = isAppInDarkTheme(themeMode)

            SideEffect {
                enableEdgeToEdge(
                    statusBarStyle = if (darkTheme) {
                        SystemBarStyle.dark(android.graphics.Color.TRANSPARENT)
                    } else {
                        SystemBarStyle.light(android.graphics.Color.TRANSPARENT, android.graphics.Color.TRANSPARENT)
                    },
                    navigationBarStyle = if (darkTheme) {
                        SystemBarStyle.dark(android.graphics.Color.TRANSPARENT)
                    } else {
                        SystemBarStyle.light(android.graphics.Color.TRANSPARENT, android.graphics.Color.TRANSPARENT)
                    }
                )
            }

            CompositionLocalProvider(LocalStrings provides stringsFor(language)) {
                FoodDiaryTheme(themeMode = themeMode) {
                    Surface(
                        modifier = Modifier.fillMaxSize(),
                        color = MaterialTheme.colorScheme.background
                    ) {
                        AppRoot(vm)
                    }
                }
            }
        }
    }
}

@Composable
fun AppRoot(vm: DiaryViewModel) {
    val paired by vm.isPaired.collectAsState()
    if (!paired) {
        PairingScreen(vm)
    } else {
        MainDiaryScreen(vm)
    }
}

/** Nyelvválasztó gomb: a nyelv kódja (HU, EN…), koppintásra lista a nyelvek nevével. */
@Composable
fun LanguagePicker(current: String, onSelect: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    val s = LocalStrings.current
    Box {
        TextButton(onClick = { open = true }, contentPadding = PaddingValues(horizontal = 6.dp)) {
            Icon(Icons.Default.Language, contentDescription = s.languageLabel, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(4.dp))
            Text(current.uppercase(), fontWeight = FontWeight.Bold)
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            I18n.langs.forEach { l ->
                DropdownMenuItem(
                    text = { Text(l.name) },
                    leadingIcon = if (l.code == current) { { Icon(Icons.Default.Check, null) } } else null,
                    onClick = { open = false; onSelect(l.code) }
                )
            }
        }
    }
}

@Composable
fun ThemeAndLanguageControls(
    currentLang: String,
    currentTheme: ThemeMode,
    onSelectLang: (String) -> Unit,
    onSelectTheme: (ThemeMode) -> Unit
) {
    val s = LocalStrings.current
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        LanguagePicker(currentLang, onSelectLang)
        Spacer(Modifier.weight(1f))
        val modes = listOf(
            Triple(ThemeMode.SYSTEM, Icons.Default.BrightnessAuto, s.themeSystem),
            Triple(ThemeMode.LIGHT, Icons.Default.LightMode, s.themeLight),
            Triple(ThemeMode.DARK, Icons.Default.DarkMode, s.themeDark)
        )
        modes.forEach { (mode, icon, label) ->
            FilterChip(
                selected = currentTheme == mode,
                onClick = { onSelectTheme(mode) },
                label = { Icon(icon, contentDescription = label, modifier = Modifier.size(18.dp)) }
            )
        }
    }
}

@Composable
fun PairingScreen(vm: DiaryViewModel) {
    val s = LocalStrings.current
    val currentLang by vm.language.collectAsState()
    val currentTheme by vm.themeMode.collectAsState()

    var url by remember { mutableStateOf(Prefs.serverUrl().ifBlank { "https://" }) }
    var user by remember { mutableStateOf(Prefs.username()) }
    var pass by remember { mutableStateOf("") }
    var showPass by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .navigationBarsPadding()
            .padding(24.dp)
            .verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.SpaceBetween
    ) {
        ThemeAndLanguageControls(
            currentLang = currentLang,
            currentTheme = currentTheme,
            onSelectLang = { vm.setLanguage(it) },
            onSelectTheme = { vm.setThemeMode(it) }
        )

        Column(modifier = Modifier.padding(vertical = 24.dp)) {
            Icon(
                Icons.Default.CloudSync,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(48.dp)
            )
            Spacer(Modifier.height(12.dp))
            Text(s.appTitle, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(6.dp))
            Text(
                s.pairingSubtitle,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(20.dp))

            OutlinedTextField(
                value = url,
                onValueChange = { url = it },
                label = { Text(s.serverUrlLabel) },
                placeholder = { Text(s.serverUrlPlaceholder) },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, autoCorrect = false,
                    capitalization = KeyboardCapitalization.None),
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(12.dp))
            OutlinedTextField(
                value = user,
                onValueChange = { user = it },
                label = { Text(s.usernameLabel) },
                singleLine = true,
                // a billentyűzet ne javítsa / ne írja nagybetűvel: a szerver betűre pontos egyezést vár
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Ascii, autoCorrect = false,
                    capitalization = KeyboardCapitalization.None),
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(12.dp))
            OutlinedTextField(
                value = pass,
                onValueChange = { pass = it },
                label = { Text(s.passwordLabel) },
                visualTransformation = if (showPass) VisualTransformation.None else PasswordVisualTransformation(),
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, autoCorrect = false,
                    capitalization = KeyboardCapitalization.None),
                trailingIcon = {
                    IconButton(onClick = { showPass = !showPass }) {
                        Icon(if (showPass) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                            contentDescription = if (showPass) s.hidePassword else s.showPassword)
                    }
                },
                modifier = Modifier.fillMaxWidth()
            )

            if (error != null) {
                Spacer(Modifier.height(12.dp))
                Text(error!!, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }

            Spacer(Modifier.height(20.dp))
            Button(
                onClick = {
                    busy = true
                    error = null
                    vm.pairServer(url, user, pass) { res ->
                        busy = false
                        if (res.isFailure) {
                            error = res.exceptionOrNull()?.message ?: s.connectionFailedDefault
                        }
                    }
                },
                enabled = !busy && url.isNotBlank(),
                modifier = Modifier.fillMaxWidth().height(48.dp)
            ) {
                Text(if (busy) s.connectingButton else s.connectButton)
            }
        }

        Spacer(Modifier.height(8.dp))
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainDiaryScreen(vm: DiaryViewModel) {
    val s = LocalStrings.current
    val context = LocalContext.current
    val profiles by vm.profiles.collectAsState()
    val selectedPid by vm.selectedProfileId.collectAsState()
    val entries by vm.entries.collectAsState()
    val phases by vm.phases.collectAsState()
    val outboxCount by vm.outboxCount.collectAsState()
    val failedCount by vm.failedCount.collectAsState()
    val tick by vm.syncStatusTick.collectAsState()
    val currentLang by vm.language.collectAsState()
    val currentTheme by vm.themeMode.collectAsState()

    var activeTab by remember { mutableIntStateOf(0) }
    var typeFilter by remember { mutableStateOf("all") }
    var editorTarget by remember { mutableStateOf<Pair<String, CachedEntry?>?>(null) }
    var showPhaseDialog by remember { mutableStateOf(false) }
    var showReauthDialog by remember { mutableStateOf(false) }
    var showShareDialog by remember { mutableStateOf(false) }
    var profileMenuOpen by remember { mutableStateOf(false) }

    val activeProfile = profiles.firstOrNull { it.id == selectedPid } ?: profiles.firstOrNull()

    Scaffold(
        topBar = {
            Column {
                TopAppBar(
                    title = {
                        Box {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier
                                    .clip(RoundedCornerShape(8.dp))
                                    .clickable { profileMenuOpen = true }
                                    .padding(horizontal = 8.dp, vertical = 4.dp)
                            ) {
                                Text(activeProfile?.name ?: s.defaultDiaryTitle, fontWeight = FontWeight.Bold)
                                Icon(Icons.Default.ArrowDropDown, contentDescription = s.switchProfileDesc)
                            }
                            DropdownMenu(expanded = profileMenuOpen, onDismissRequest = { profileMenuOpen = false }) {
                                profiles.forEach { p ->
                                    DropdownMenuItem(
                                        text = { Text(p.name) },
                                        leadingIcon = if (p.id == activeProfile?.id) {
                                            { Icon(Icons.Default.Check, null) }
                                        } else null,
                                        onClick = {
                                            vm.selectProfile(p.id)
                                            profileMenuOpen = false
                                        }
                                    )
                                }
                                HorizontalDivider()

                                // Theme mode selection in menu
                                DropdownMenuItem(
                                    text = {
                                        Row(
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                                        ) {
                                            listOf(
                                                ThemeMode.SYSTEM to s.themeSystem,
                                                ThemeMode.LIGHT to s.themeLight,
                                                ThemeMode.DARK to s.themeDark
                                            ).forEach { (mode, lbl) ->
                                                FilterChip(
                                                    selected = currentTheme == mode,
                                                    onClick = { vm.setThemeMode(mode) },
                                                    label = { Text(lbl, maxLines = 1) }
                                                )
                                            }
                                        }
                                    },
                                    leadingIcon = {
                                        val icon = when (currentTheme) {
                                            ThemeMode.SYSTEM -> Icons.Default.BrightnessAuto
                                            ThemeMode.LIGHT -> Icons.Default.LightMode
                                            ThemeMode.DARK -> Icons.Default.DarkMode
                                        }
                                        Icon(icon, null)
                                    },
                                    onClick = {}
                                )

                                HorizontalDivider()
                                DropdownMenuItem(
                                    text = { Text(I18n.t(s.lang, "rep.share")) },
                                    leadingIcon = { Icon(Icons.Default.QrCode2, null) },
                                    onClick = {
                                        profileMenuOpen = false
                                        showShareDialog = true
                                    }
                                )
                                DropdownMenuItem(
                                    text = { Text(s.webReportMenu) },
                                    leadingIcon = { Icon(Icons.Default.OpenInBrowser, null) },
                                    onClick = {
                                        profileMenuOpen = false
                                        val url = Prefs.serverUrl()
                                        if (url.isNotBlank()) {
                                            runCatching {
                                                CustomTabsIntent.Builder().build().launchUrl(context, Uri.parse(url))
                                            }
                                        }
                                    }
                                )
                                DropdownMenuItem(
                                    text = { Text(s.disconnectMenu) },
                                    leadingIcon = { Icon(Icons.Default.Logout, null) },
                                    onClick = {
                                        profileMenuOpen = false
                                        vm.unpairAndClear()
                                    }
                                )
                            }
                        }
                    },
                    actions = {
                        // Quick theme cycle button (System -> Light -> Dark)
                        IconButton(onClick = {
                            val next = when (currentTheme) {
                                ThemeMode.SYSTEM -> ThemeMode.LIGHT
                                ThemeMode.LIGHT -> ThemeMode.DARK
                                ThemeMode.DARK -> ThemeMode.SYSTEM
                            }
                            vm.setThemeMode(next)
                        }) {
                            val themeIcon = when (currentTheme) {
                                ThemeMode.SYSTEM -> Icons.Default.BrightnessAuto
                                ThemeMode.LIGHT -> Icons.Default.LightMode
                                ThemeMode.DARK -> Icons.Default.DarkMode
                            }
                            Icon(themeIcon, contentDescription = s.themeLabel)
                        }
                        LanguagePicker(currentLang) { vm.setLanguage(it) }
                        IconButton(onClick = {
                            val url = Prefs.serverUrl()
                            if (url.isNotBlank()) {
                                runCatching {
                                    CustomTabsIntent.Builder().build().launchUrl(context, Uri.parse(url))
                                }
                            }
                        }) {
                            Icon(Icons.Default.Assessment, contentDescription = s.webReportIconDesc)
                        }
                        IconButton(onClick = { vm.triggerManualSync() }) {
                            Icon(Icons.Default.Sync, contentDescription = s.syncIconDesc)
                        }
                    }
                )
                SyncBanner(
                    outboxCount = outboxCount,
                    failedCount = failedCount,
                    tick = tick,
                    onSyncClick = {
                        if (Prefs.authExpired()) showReauthDialog = true else vm.triggerManualSync()
                    }
                )
                TabRow(selectedTabIndex = activeTab) {
                    Tab(selected = activeTab == 0, onClick = { activeTab = 0 }, text = { Text(s.tabLog) })
                    Tab(selected = activeTab == 1, onClick = { activeTab = 1 }, text = { Text(s.tabPhases(phases.size)) })
                }
            }
        },
        bottomBar = {
            if (activeTab == 0) {
                Surface(shadowElevation = 8.dp) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .navigationBarsPadding()
                            .padding(horizontal = 12.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Button(
                            onClick = { editorTarget = "meal" to null },
                            modifier = Modifier.weight(1f),
                            contentPadding = PaddingValues(horizontal = 6.dp, vertical = 10.dp)
                        ) {
                            Text(s.addMealBtn, maxLines = 1)
                        }
                        FilledTonalButton(
                            onClick = { editorTarget = "symptom" to null },
                            modifier = Modifier.weight(1f),
                            contentPadding = PaddingValues(horizontal = 6.dp, vertical = 10.dp)
                        ) {
                            Text(s.addSymptomBtn, maxLines = 1)
                        }
                        OutlinedButton(
                            onClick = { editorTarget = "stool" to null },
                            modifier = Modifier.weight(1f),
                            contentPadding = PaddingValues(horizontal = 6.dp, vertical = 10.dp)
                        ) {
                            Text(s.addStoolBtn, maxLines = 1)
                        }
                    }
                }
            } else {
                Surface(shadowElevation = 8.dp) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .navigationBarsPadding()
                            .padding(12.dp)
                    ) {
                        Button(onClick = { showPhaseDialog = true }, modifier = Modifier.fillMaxWidth()) {
                            Text(s.addPhaseBtn)
                        }
                    }
                }
            }
        }
    ) { innerPadding ->
        Box(modifier = Modifier.padding(innerPadding).fillMaxSize()) {
            if (activeTab == 0) {
                LogTab(
                    entries = entries,
                    typeFilter = typeFilter,
                    onFilterChange = { typeFilter = it },
                    onEdit = { entry -> editorTarget = entry.type to entry },
                    onDelete = { id -> vm.deleteEntry(id) }
                )
            } else {
                PhasesTab(
                    phases = phases,
                    onDelete = { id -> vm.deletePhase(id) }
                )
            }
        }
    }

    editorTarget?.let { (kind, existing) ->
        val recentMeals = remember(entries) {
            entries.filter { it.type == "meal" }.take(25)
        }
        EntryEditorDialog(
            kind = kind,
            existing = existing,
            recentMeals = recentMeals,
            onDismiss = { editorTarget = null },
            onSave = { data ->
                vm.saveEntry(existing?.id, data)
                editorTarget = null
            }
        )
    }

    if (showPhaseDialog) {
        PhaseEditorDialog(
            onDismiss = { showPhaseDialog = false },
            onSave = { k, subj, start, end, notes ->
                vm.savePhase(k, subj, start, end, notes)
                showPhaseDialog = false
            }
        )
    }

    if (showShareDialog && activeProfile != null) {
        ShareDialog(
            profileId = activeProfile.id,
            childName = activeProfile.name,
            onDismiss = { showShareDialog = false }
        )
    }

    if (showReauthDialog) {
        ReauthDialog(
            vm = vm,
            onDismiss = { showReauthDialog = false }
        )
    }
}

@Composable
fun SyncBanner(outboxCount: Int, failedCount: Int, tick: Int, onSyncClick: () -> Unit) {
    val s = LocalStrings.current
    val sem = LocalSemanticColors.current
    val expired = remember(tick, outboxCount, failedCount) { Prefs.authExpired() }
    val lastSync = remember(tick, outboxCount, failedCount) { Prefs.lastSyncAt() }
    val lastErr = remember(tick, outboxCount, failedCount) { Prefs.lastSyncError() }

    val (bg, dotColor, label) = when {
        expired -> Triple(sem.syncErrBg, sem.syncErrDot, s.syncExpired)
        failedCount > 0 -> Triple(sem.syncErrBg, sem.syncErrDot,
            s.syncFailed(failedCount) + if (lastErr.isNotBlank()) " ($lastErr)" else "")
        outboxCount > 0 -> Triple(sem.syncWarnBg, sem.syncWarnDot, s.syncOfflineQueue(outboxCount))
        lastErr.isNotBlank() -> Triple(sem.syncWarnBg, sem.syncWarnDot, s.syncOfflineError(lastErr))
        else -> {
            val timeStr = if (lastSync > 0L) SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(lastSync)) else s.syncReadyWord
            val host = Prefs.serverUrl().removePrefix("https://").removePrefix("http://")
            Triple(sem.syncOkBg, sem.syncOkDot, s.syncOk(timeStr, host))
        }
    }

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .background(bg)
            .clickable { onSyncClick() }
            .padding(horizontal = 14.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Box(modifier = Modifier.size(8.dp).clip(CircleShape).background(dotColor))
        Spacer(Modifier.width(8.dp))
        Text(label, style = MaterialTheme.typography.labelMedium, color = sem.syncText, modifier = Modifier.weight(1f))
    }
}

@Composable
fun LogTab(
    entries: List<CachedEntry>,
    typeFilter: String,
    onFilterChange: (String) -> Unit,
    onEdit: (CachedEntry) -> Unit,
    onDelete: (String) -> Unit
) {
    val s = LocalStrings.current
    val mealLookup = remember(entries) {
        entries.filter { it.type == "meal" }.associate { it.id to runCatching { EntryData.fromJsonString(it.dataJson).food }.getOrDefault("") }
    }
    val filtered = remember(entries, typeFilter) {
        if (typeFilter == "all") entries else entries.filter { it.type == typeFilter }
    }
    val grouped = remember(filtered) {
        filtered.groupBy { it.at.take(10) }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            listOf(
                "all" to s.filterAll,
                "meal" to s.filterMeals,
                "symptom" to s.filterSymptoms,
                "stool" to s.filterStool
            ).forEach { (key, title) ->
                FilterChip(
                    selected = typeFilter == key,
                    onClick = { onFilterChange(key) },
                    label = { Text(title) }
                )
            }
        }

        if (filtered.isEmpty()) {
            Box(modifier = Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                Text(s.emptyEntries, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        } else {
            val today = LocalDate.now().toString()
            val yesterday = LocalDate.now().minusDays(1).toString()
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                grouped.forEach { (day, dayItems) ->
                    item(key = "hdr_$day") {
                        val pretty = runCatching {
                            LocalDate.parse(day).format(DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL).withLocale(I18n.locale(s.lang)))
                        }.getOrDefault(day)
                        val dayTitle = when (day) {
                            today -> s.todayLabel(pretty)
                            yesterday -> s.yesterdayLabel(pretty)
                            else -> pretty
                        }
                        Text(
                            dayTitle,
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.padding(top = 8.dp, bottom = 2.dp)
                        )
                    }
                    items(dayItems, key = { it.id }) { item ->
                        EntryCard(
                            entry = item,
                            linkedFoodName = runCatching { EntryData.fromJsonString(item.dataJson).mealId?.let { mealLookup[it] } }.getOrNull(),
                            onEdit = { onEdit(item) },
                            onDelete = { onDelete(item.id) }
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun EntryCard(
    entry: CachedEntry,
    linkedFoodName: String?,
    onEdit: () -> Unit,
    onDelete: () -> Unit
) {
    val s = LocalStrings.current
    val sem = LocalSemanticColors.current
    val lang = s.lang
    val parsed = remember(entry.dataJson) { runCatching { EntryData.fromJsonString(entry.dataJson) }.getOrNull() }
    val timePart = entry.at.substringAfter("T", entry.at)
    var confirmDelete by remember { mutableStateOf(false) }

    val badgeColor = when (entry.type) {
        "meal" -> sem.badgeMeal
        "symptom" -> sem.badgeSymptom
        else -> sem.badgeStool
    }
    val typeLabel = when (entry.type) {
        "meal" -> s.badgeMeal
        "symptom" -> s.badgeSymptom
        else -> s.badgeStool
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(modifier = Modifier.padding(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    timePart,
                    fontWeight = FontWeight.Bold,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    typeLabel,
                    color = Color.White,
                    style = MaterialTheme.typography.labelSmall,
                    modifier = Modifier
                        .clip(RoundedCornerShape(4.dp))
                        .background(badgeColor)
                        .padding(horizontal = 6.dp, vertical = 2.dp)
                )
                if (entry.pendingSync) {
                    Spacer(Modifier.width(6.dp))
                    Text(
                        s.pendingUpload,
                        color = sem.pendingText,
                        style = MaterialTheme.typography.labelSmall
                    )
                }
                Spacer(Modifier.weight(1f))
                IconButton(onClick = onEdit, modifier = Modifier.size(32.dp)) {
                    Icon(Icons.Default.Edit, contentDescription = s.editDesc, modifier = Modifier.size(18.dp))
                }
                IconButton(onClick = { confirmDelete = true }, modifier = Modifier.size(32.dp)) {
                    Icon(Icons.Default.Delete, contentDescription = s.deleteDesc, modifier = Modifier.size(18.dp))
                }
            }

            if (parsed != null) {
                Spacer(Modifier.height(4.dp))
                when (parsed.type) {
                    "meal" -> {
                        Text(
                            parsed.food + if (parsed.firstTime) s.firstTimeSuffix else "",
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        val meta = listOfNotNull(
                            parsed.amount.ifBlank { null },
                            parsed.prep.ifBlank { null }?.let { DomainConstants.prepLabel(it, lang) },
                            parsed.source.ifBlank { null }?.let { DomainConstants.sourceLabel(it, lang) }
                        ).joinToString(" · ")
                        if (meta.isNotBlank()) {
                            Text(meta, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        if (parsed.brand.isNotBlank()) {
                            Text(parsed.brand, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        if (parsed.allergens.isNotEmpty()) {
                            val txt = parsed.allergens.joinToString(", ") { DomainConstants.allergenLabel(it, lang) }
                            Text(s.allergensPrefix(txt), style = MaterialTheme.typography.bodySmall, color = sem.allergenText)
                        }
                        if (parsed.traces.isNotEmpty()) {
                            val txt = parsed.traces.joinToString(", ") { DomainConstants.allergenLabel(it, lang) }
                            Text(s.tracesPrefix(txt), style = MaterialTheme.typography.bodySmall, color = sem.traceText)
                        }
                        if (parsed.triggers.isNotEmpty()) {
                            val txt = parsed.triggers.joinToString(", ") { DomainConstants.triggerLabel(it, lang) }
                            Text(s.triggersPrefix(txt), style = MaterialTheme.typography.bodySmall, color = sem.triggerText)
                        }
                    }
                    "symptom" -> {
                        val sevText = when (parsed.severity) { 1 -> s.sevMild; 2 -> s.sevModerate; else -> s.sevSevere }
                        val localizedTags = parsed.tags.map { DomainConstants.symptomTagLabel(it, lang) }
                        val allSyms = (localizedTags + listOfNotNull(parsed.other.ifBlank { null })).joinToString(", ")
                        Text("[$sevText] $allSyms", fontWeight = FontWeight.SemiBold, color = sem.allergenText)
                        if (!linkedFoodName.isNullOrBlank()) {
                            Text(s.afterMealPrefix(linkedFoodName, parsed.delayMin), style = MaterialTheme.typography.bodySmall)
                        }
                        if (parsed.duration.isNotBlank()) {
                            Text(
                                s.durationPrefix(DomainConstants.durationLabel(parsed.duration, lang)),
                                style = MaterialTheme.typography.bodySmall
                            )
                        }
                        if (parsed.action.isNotBlank()) {
                            Text(s.actionPrefix(parsed.action), style = MaterialTheme.typography.bodySmall)
                        }
                    }
                    "stool" -> {
                        Text(
                            DomainConstants.bristolShort(parsed.bristol, lang),
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                    }
                }
                if (parsed.notes.isNotBlank()) {
                    Text(
                        s.notesPrefix(parsed.notes),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }

    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text(s.deleteDialogTitle) },
            text = { Text(s.deleteDialogBody) },
            confirmButton = {
                TextButton(onClick = { confirmDelete = false; onDelete() }) { Text(s.deleteConfirmBtn) }
            },
            dismissButton = {
                TextButton(onClick = { confirmDelete = false }) { Text(s.cancelBtn) }
            }
        )
    }
}

@Composable
fun PhasesTab(phases: List<CachedPhase>, onDelete: (String) -> Unit) {
    val s = LocalStrings.current
    if (phases.isEmpty()) {
        Box(modifier = Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
            Text(s.emptyPhases, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        return
    }
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        items(phases, key = { it.id }) { ph ->
            val kindLabel = when (ph.kind) {
                "elim" -> s.phaseElimLong
                "reintro" -> s.phaseReintroLong
                else -> s.phaseTreatLong
            }
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
            ) {
                Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("$kindLabel: ${ph.subject}", fontWeight = FontWeight.Bold)
                        Text("${ph.start} – ${ph.end.ifBlank { s.phaseOngoing }}", style = MaterialTheme.typography.bodySmall)
                        if (ph.notes.isNotBlank()) {
                            Text(ph.notes, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    IconButton(onClick = { onDelete(ph.id) }) {
                        Icon(Icons.Default.Delete, contentDescription = s.deletePhaseDesc)
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun EntryEditorDialog(
    kind: String,
    existing: CachedEntry?,
    recentMeals: List<CachedEntry>,
    onDismiss: () -> Unit,
    onSave: (EntryData) -> Unit
) {
    val s = LocalStrings.current
    val lang = s.lang
    val initData = remember(existing) {
        existing?.let { runCatching { EntryData.fromJsonString(it.dataJson) }.getOrNull() }
    }

    var at by remember { mutableStateOf(initData?.at ?: DomainConstants.nowAtString()) }
    var notes by remember { mutableStateOf(initData?.notes ?: "") }

    var food by remember { mutableStateOf(initData?.food ?: "") }
    var brand by remember { mutableStateOf(initData?.brand ?: "") }
    var amount by remember { mutableStateOf(initData?.amount ?: "") }
    var prep by remember { mutableStateOf(initData?.prep ?: "") }
    var source by remember { mutableStateOf(initData?.source ?: "") }
    var firstTime by remember { mutableStateOf(initData?.firstTime ?: false) }
    var allergens by remember { mutableStateOf(initData?.allergens?.toSet() ?: emptySet()) }
    var traces by remember { mutableStateOf(initData?.traces?.toSet() ?: emptySet()) }
    var triggers by remember { mutableStateOf(initData?.triggers?.toSet() ?: emptySet()) }

    var selectedTags by remember { mutableStateOf(initData?.tags?.toSet() ?: emptySet()) }
    var otherSym by remember { mutableStateOf(initData?.other ?: "") }
    var severity by remember { mutableIntStateOf(initData?.severity ?: 1) }
    var selectedMealId by remember { mutableStateOf(initData?.mealId) }
    var duration by remember { mutableStateOf(initData?.duration ?: "") }
    var action by remember { mutableStateOf(initData?.action ?: "") }

    var bristol by remember { mutableIntStateOf(initData?.bristol ?: 4) }
    var validationError by remember { mutableStateOf<String?>(null) }

    val title = s.editorTitle(kind, existing != null)

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title, fontWeight = FontWeight.Bold) },
        text = {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 460.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                OutlinedTextField(
                    value = at,
                    onValueChange = { at = it },
                    label = { Text(s.timestampLabel) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )

                when (kind) {
                    "meal" -> {
                        OutlinedTextField(
                            value = food,
                            onValueChange = { food = it },
                            label = { Text(s.foodLabel) },
                            placeholder = { Text(s.foodPlaceholder) },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                        OutlinedTextField(
                            value = brand,
                            onValueChange = { brand = it },
                            label = { Text(s.brandLabel) },
                            modifier = Modifier.fillMaxWidth()
                        )
                        OutlinedTextField(
                            value = amount,
                            onValueChange = { amount = it },
                            label = { Text(s.amountLabel) },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )

                        Text(s.prepSection, style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.PREPS.forEach { p ->
                                FilterChip(
                                    selected = prep == p,
                                    onClick = { prep = if (prep == p) "" else p },
                                    label = { Text(DomainConstants.prepLabel(p, lang)) }
                                )
                            }
                        }

                        Text(s.sourceSection, style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.SOURCES.forEach { src ->
                                FilterChip(
                                    selected = source == src,
                                    onClick = { source = if (source == src) "" else src },
                                    label = { Text(DomainConstants.sourceLabel(src, lang)) }
                                )
                            }
                        }

                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = firstTime, onCheckedChange = { firstTime = it })
                            Text(s.firstTimeCheckbox)
                        }

                        Text(s.allergensSection, style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.ALLERGENS.forEach { alg ->
                                FilterChip(
                                    selected = alg in allergens,
                                    onClick = { allergens = if (alg in allergens) allergens - alg else allergens + alg },
                                    label = { Text(DomainConstants.allergenLabel(alg, lang)) }
                                )
                            }
                        }

                        Text(s.tracesSection, style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.ALLERGENS.forEach { alg ->
                                FilterChip(
                                    selected = alg in traces,
                                    onClick = { traces = if (alg in traces) traces - alg else traces + alg },
                                    label = { Text(DomainConstants.allergenLabel(alg, lang)) }
                                )
                            }
                        }

                        Text(s.triggersSection, style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.TRIGGERS.forEach { trg ->
                                FilterChip(
                                    selected = trg in triggers,
                                    onClick = { triggers = if (trg in triggers) triggers - trg else triggers + trg },
                                    label = { Text(DomainConstants.triggerLabel(trg, lang)) }
                                )
                            }
                        }
                    }

                    "symptom" -> {
                        DomainConstants.SYMPTOM_GROUPS.forEach { (group, tags) ->
                            Text(
                                DomainConstants.symptomGroupLabel(group, lang),
                                style = MaterialTheme.typography.labelLarge,
                                fontWeight = FontWeight.SemiBold
                            )
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                tags.forEach { tag ->
                                    FilterChip(
                                        selected = tag in selectedTags,
                                        onClick = { selectedTags = if (tag in selectedTags) selectedTags - tag else selectedTags + tag },
                                        label = { Text(DomainConstants.symptomTagLabel(tag, lang)) }
                                    )
                                }
                            }
                        }
                        OutlinedTextField(
                            value = otherSym,
                            onValueChange = { otherSym = it },
                            label = { Text(s.otherSymptomLabel) },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )

                        Text(s.severitySection, style = MaterialTheme.typography.labelLarge)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            listOf(1 to s.sevMild, 2 to s.sevModerate, 3 to s.sevSevere).forEach { (v, lbl) ->
                                FilterChip(selected = severity == v, onClick = { severity = v }, label = { Text(lbl) })
                            }
                        }

                        Text(s.afterWhichMealSection, style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            FilterChip(
                                selected = selectedMealId == null,
                                onClick = { selectedMealId = null },
                                label = { Text(s.notLinkedToMeal) }
                            )
                            recentMeals.take(10).forEach { m ->
                                val mFood = runCatching { EntryData.fromJsonString(m.dataJson).food }.getOrDefault(s.badgeMeal)
                                val mTime = m.at.substringAfter("T")
                                FilterChip(
                                    selected = selectedMealId == m.id,
                                    onClick = { selectedMealId = m.id },
                                    label = { Text("$mTime $mFood") }
                                )
                            }
                        }

                        Text(s.durationSection, style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.DURATIONS.forEach { d ->
                                FilterChip(
                                    selected = duration == d,
                                    onClick = { duration = if (duration == d) "" else d },
                                    label = { Text(DomainConstants.durationLabel(d, lang)) }
                                )
                            }
                        }

                        OutlinedTextField(
                            value = action,
                            onValueChange = { action = it },
                            label = { Text(s.actionLabel) },
                            placeholder = { Text(s.actionPlaceholder) },
                            modifier = Modifier.fillMaxWidth()
                        )
                    }

                    "stool" -> {
                        Text(s.bristolSection, style = MaterialTheme.typography.labelLarge)
                        (1..7).forEach { num ->
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { bristol = num }
                                    .padding(vertical = 2.dp)
                            ) {
                                RadioButton(selected = bristol == num, onClick = { bristol = num })
                                Text(DomainConstants.bristolLabel(num, lang), style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }

                OutlinedTextField(
                    value = notes,
                    onValueChange = { notes = it },
                    label = { Text(s.notesLabel) },
                    modifier = Modifier.fillMaxWidth()
                )

                if (validationError != null) {
                    Text(validationError!!, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                }
            }
        },
        confirmButton = {
            Button(onClick = {
                val parsedAt = runCatching { LocalDateTime.parse(at.trim(), DomainConstants.AT_FORMATTER) }.getOrNull()
                if (parsedAt == null) {
                    validationError = s.errInvalidTimestamp
                    return@Button
                }
                if (kind == "meal" && food.isBlank()) {
                    validationError = s.errEmptyFood
                    return@Button
                }
                if (kind == "symptom" && selectedTags.isEmpty() && otherSym.isBlank()) {
                    validationError = s.errEmptySymptom
                    return@Button
                }

                val delayMin: Int? = if (kind == "symptom" && selectedMealId != null) {
                    val mealObj = recentMeals.firstOrNull { it.id == selectedMealId }
                    val mealTime = mealObj?.let { runCatching { LocalDateTime.parse(it.at, DomainConstants.AT_FORMATTER) }.getOrNull() }
                    mealTime?.let { Duration.between(it, parsedAt).toMinutes().toInt() }
                } else null

                onSave(
                    EntryData(
                        type = kind,
                        at = at.trim(),
                        notes = notes.trim(),
                        food = food.trim(),
                        brand = brand.trim(),
                        amount = amount.trim(),
                        prep = prep,
                        source = source,
                        firstTime = firstTime,
                        allergens = allergens.toList(),
                        traces = traces.toList(),
                        triggers = triggers.toList(),
                        tags = selectedTags.toList(),
                        other = otherSym.trim(),
                        severity = severity,
                        mealId = selectedMealId,
                        delayMin = delayMin,
                        duration = duration,
                        action = action.trim(),
                        bristol = bristol
                    )
                )
            }) {
                Text(s.saveBtn)
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text(s.cancelBtn) }
        }
    )
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PhaseEditorDialog(
    onDismiss: () -> Unit,
    onSave: (String, String, String, String, String) -> Unit
) {
    val s = LocalStrings.current
    var kind by remember { mutableStateOf("elim") }
    var subject by remember { mutableStateOf("") }
    var start by remember { mutableStateOf(LocalDate.now().format(DomainConstants.DATE_FORMATTER)) }
    var end by remember { mutableStateOf("") }
    var notes by remember { mutableStateOf("") }
    var err by remember { mutableStateOf<String?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(s.newPhaseTitle) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf(
                        "elim" to s.phaseElimLong,
                        "reintro" to s.phaseReintroLong,
                        "treat" to s.phaseTreatLong
                    ).forEach { (k, lbl) ->
                        FilterChip(selected = kind == k, onClick = { kind = k }, label = { Text(lbl) })
                    }
                }
                OutlinedTextField(
                    value = subject,
                    onValueChange = { subject = it },
                    label = { Text(s.phaseSubjectLabel) },
                    placeholder = { Text(s.phaseSubjectPlaceholder) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                OutlinedTextField(
                    value = start,
                    onValueChange = { start = it },
                    label = { Text(s.phaseStartLabel) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                OutlinedTextField(
                    value = end,
                    onValueChange = { end = it },
                    label = { Text(s.phaseEndLabel) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                OutlinedTextField(
                    value = notes,
                    onValueChange = { notes = it },
                    label = { Text(s.notesLabel) },
                    modifier = Modifier.fillMaxWidth()
                )
                if (err != null) Text(err!!, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
        },
        confirmButton = {
            Button(onClick = {
                if (subject.isBlank()) {
                    err = s.errPhaseSubject
                    return@Button
                }
                if (start.length != 10) {
                    err = s.errPhaseStart
                    return@Button
                }
                onSave(kind, subject, start, end, notes)
            }) { Text(s.saveBtn) }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text(s.cancelBtn) }
        }
    )
}

@Composable
fun ReauthDialog(vm: DiaryViewModel, onDismiss: () -> Unit) {
    val s = LocalStrings.current
    var pass by remember { mutableStateOf("") }
    var showPass by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf<String?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(s.reauthTitle) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(s.reauthBody)
                OutlinedTextField(
                    value = pass,
                    onValueChange = { pass = it },
                    label = { Text(s.reauthPasswordLabel(Prefs.username())) },
                    visualTransformation = if (showPass) VisualTransformation.None else PasswordVisualTransformation(),
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, autoCorrect = false,
                        capitalization = KeyboardCapitalization.None),
                    trailingIcon = {
                        IconButton(onClick = { showPass = !showPass }) {
                            Icon(if (showPass) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                                contentDescription = if (showPass) s.hidePassword else s.showPassword)
                        }
                    },
                    modifier = Modifier.fillMaxWidth()
                )
                if (err != null) Text(err!!, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
        },
        confirmButton = {
            Button(
                enabled = !busy && pass.isNotBlank(),
                onClick = {
                    busy = true
                    err = null
                    vm.pairServer(Prefs.serverUrl(), Prefs.username(), pass) { res ->
                        busy = false
                        if (res.isSuccess) onDismiss() else err = res.exceptionOrNull()?.message ?: s.wrongPasswordDefault
                    }
                }
            ) { Text(s.reauthLoginBtn) }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text(s.laterBtn) }
        }
    )
}
