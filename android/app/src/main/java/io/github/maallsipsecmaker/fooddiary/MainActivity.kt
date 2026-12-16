package io.github.maallsipsecmaker.fooddiary

import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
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
import io.github.maallsipsecmaker.fooddiary.ui.DiaryViewModel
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
            MaterialTheme(
                colorScheme = lightColorScheme(
                    primary = Color(0xFF1E6B52),
                    secondary = Color(0xFF3A6B5C),
                    background = Color(0xFFF7F8F7),
                    surface = Color.White
                )
            ) {
                Surface(modifier = Modifier.fillMaxSize()) {
                    AppRoot()
                }
            }
        }
    }
}

@Composable
fun AppRoot(vm: DiaryViewModel = viewModel()) {
    val paired by vm.isPaired.collectAsState()
    if (!paired) {
        PairingScreen(vm)
    } else {
        MainDiaryScreen(vm)
    }
}

@Composable
fun PairingScreen(vm: DiaryViewModel) {
    var url by remember { mutableStateOf(Prefs.serverUrl().ifBlank { "https://" }) }
    var user by remember { mutableStateOf(Prefs.username()) }
    var pass by remember { mutableStateOf("") }
    var showPass by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp)
            .verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.Center
    ) {
        Icon(
            Icons.Default.CloudSync,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.primary,
            modifier = Modifier.size(48.dp)
        )
        Spacer(Modifier.height(12.dp))
        Text("Étkezés- és tünetnapló", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(6.dp))
        Text(
            "Ez az alkalmazás a saját otthoni szervered offline-képes kliense. Használat előtt csatlakoztasd a szerverhez.",
            style = MaterialTheme.typography.bodyMedium,
            color = Color.DarkGray
        )
        Spacer(Modifier.height(20.dp))

        OutlinedTextField(
            value = url,
            onValueChange = { url = it },
            label = { Text("Szerver címe") },
            placeholder = { Text("https://naplo.sajatdomain.hu") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, autoCorrect = false,
                capitalization = KeyboardCapitalization.None),
            modifier = Modifier.fillMaxWidth()
        )
        Spacer(Modifier.height(12.dp))
        OutlinedTextField(
            value = user,
            onValueChange = { user = it },
            label = { Text("Felhasználónév") },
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
            label = { Text("Jelszó") },
            visualTransformation = if (showPass) VisualTransformation.None else PasswordVisualTransformation(),
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, autoCorrect = false,
                capitalization = KeyboardCapitalization.None),
            trailingIcon = {
                IconButton(onClick = { showPass = !showPass }) {
                    Icon(if (showPass) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                        contentDescription = if (showPass) "Jelszó elrejtése" else "Jelszó megjelenítése")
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
                        error = res.exceptionOrNull()?.message ?: "Sikertelen csatlakozás."
                    }
                }
            },
            enabled = !busy && url.isNotBlank(),
            modifier = Modifier.fillMaxWidth().height(48.dp)
        ) {
            Text(if (busy) "Csatlakozás és szinkronizálás…" else "Csatlakozás a szerverhez")
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainDiaryScreen(vm: DiaryViewModel) {
    val context = LocalContext.current
    val profiles by vm.profiles.collectAsState()
    val selectedPid by vm.selectedProfileId.collectAsState()
    val entries by vm.entries.collectAsState()
    val phases by vm.phases.collectAsState()
    val outboxCount by vm.outboxCount.collectAsState()
    val failedCount by vm.failedCount.collectAsState()
    val tick by vm.syncStatusTick.collectAsState()

    var activeTab by remember { mutableIntStateOf(0) } // 0 = Napló, 1 = Szakaszok
    var typeFilter by remember { mutableStateOf("all") } // all | meal | symptom | stool
    var editorTarget by remember { mutableStateOf<Pair<String, CachedEntry?>?>(null) }
    var showPhaseDialog by remember { mutableStateOf(false) }
    var showReauthDialog by remember { mutableStateOf(false) }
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
                                Text(activeProfile?.name ?: "Napló", fontWeight = FontWeight.Bold)
                                Icon(Icons.Default.ArrowDropDown, contentDescription = "Profil váltás")
                            }
                            DropdownMenu(expanded = profileMenuOpen, onDismissRequest = { profileMenuOpen = false }) {
                                profiles.forEach { p ->
                                    DropdownMenuItem(
                                        text = { Text(p.name) },
                                        onClick = {
                                            vm.selectProfile(p.id)
                                            profileMenuOpen = false
                                        }
                                    )
                                }
                                HorizontalDivider()
                                DropdownMenuItem(
                                    text = { Text("Orvosi riport / statisztika (Web)") },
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
                                    text = { Text("Szerver leválasztása") },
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
                        IconButton(onClick = {
                            val url = Prefs.serverUrl()
                            if (url.isNotBlank()) {
                                runCatching {
                                    CustomTabsIntent.Builder().build().launchUrl(context, Uri.parse(url))
                                }
                            }
                        }) {
                            Icon(Icons.Default.Assessment, contentDescription = "Webes orvosi riport")
                        }
                        IconButton(onClick = { vm.triggerManualSync() }) {
                            Icon(Icons.Default.Sync, contentDescription = "Szinkronizálás")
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
                    Tab(selected = activeTab == 0, onClick = { activeTab = 0 }, text = { Text("Napló") })
                    Tab(selected = activeTab == 1, onClick = { activeTab = 1 }, text = { Text("Szakaszok (${phases.size})") })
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
                            Text("+ Étkezés", maxLines = 1)
                        }
                        FilledTonalButton(
                            onClick = { editorTarget = "symptom" to null },
                            modifier = Modifier.weight(1f),
                            contentPadding = PaddingValues(horizontal = 6.dp, vertical = 10.dp)
                        ) {
                            Text("+ Tünet", maxLines = 1)
                        }
                        OutlinedButton(
                            onClick = { editorTarget = "stool" to null },
                            modifier = Modifier.weight(1f),
                            contentPadding = PaddingValues(horizontal = 6.dp, vertical = 10.dp)
                        ) {
                            Text("+ Széklet", maxLines = 1)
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
                            Text("+ Új szakasz (elimináció / visszavezetés / kezelés)")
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

    if (showReauthDialog) {
        ReauthDialog(
            vm = vm,
            onDismiss = { showReauthDialog = false }
        )
    }
}

@Composable
fun SyncBanner(outboxCount: Int, failedCount: Int, tick: Int, onSyncClick: () -> Unit) {
    // tick forces recomposition when Prefs update
    val expired = remember(tick, outboxCount, failedCount) { Prefs.authExpired() }
    val lastSync = remember(tick, outboxCount, failedCount) { Prefs.lastSyncAt() }
    val lastErr = remember(tick, outboxCount, failedCount) { Prefs.lastSyncError() }

    val (bg, dotColor, label) = when {
        expired -> Triple(Color(0xFFFDECEA), Color(0xFFC62828), "Munkamenet lejárt – koppints az újrabelépéshez")
        failedCount > 0 -> Triple(
            Color(0xFFFDECEA),
            Color(0xFFC62828),
            "$failedCount tételt a szerver nem fogadott el – szerkeszd vagy töröld" + (if (lastErr.isNotBlank()) " ($lastErr)" else "")
        )
        outboxCount > 0 -> Triple(
            Color(0xFFFFF8E1),
            Color(0xFFEF6C00),
            "Offline várólista: $outboxCount tétel feltöltésre vár"
        )
        lastErr.isNotBlank() -> Triple(Color(0xFFFFF8E1), Color(0xFFEF6C00), "Offline mód · $lastErr")
        else -> {
            val timeStr = if (lastSync > 0L) SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(lastSync)) else "kész"
            Triple(Color(0xFFE8F5E9), Color(0xFF2E7D32), "Szinkronizálva ($timeStr) · ${Prefs.serverUrl().removePrefix("https://").removePrefix("http://")}")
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
        Text(label, style = MaterialTheme.typography.labelMedium, color = Color.Black, modifier = Modifier.weight(1f))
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
            listOf("all" to "Mind", "meal" to "Étkezések", "symptom" to "Tünetek", "stool" to "Széklet").forEach { (key, title) ->
                FilterChip(
                    selected = typeFilter == key,
                    onClick = { onFilterChange(key) },
                    label = { Text(title) }
                )
            }
        }

        if (filtered.isEmpty()) {
            Box(modifier = Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                Text("Nincs rögzített bejegyzés. Használd az alsó sáv gombjait.", color = Color.Gray)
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
                        val dayTitle = when (day) {
                            today -> "Ma · $day"
                            yesterday -> "Tegnap · $day"
                            else -> day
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
    val parsed = remember(entry.dataJson) { runCatching { EntryData.fromJsonString(entry.dataJson) }.getOrNull() }
    val timePart = entry.at.substringAfter("T", entry.at)
    var confirmDelete by remember { mutableStateOf(false) }

    val badgeColor = when (entry.type) {
        "meal" -> Color(0xFF1E6B52)
        "symptom" -> Color(0xFFC62828)
        else -> Color(0xFF6D4C41)
    }
    val typeLabel = when (entry.type) {
        "meal" -> "Étkezés"
        "symptom" -> "Tünet"
        else -> "Széklet"
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(modifier = Modifier.padding(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(timePart, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.bodyMedium)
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
                        "feltöltésre vár",
                        color = Color(0xFFE65100),
                        style = MaterialTheme.typography.labelSmall
                    )
                }
                Spacer(Modifier.weight(1f))
                IconButton(onClick = onEdit, modifier = Modifier.size(32.dp)) {
                    Icon(Icons.Default.Edit, contentDescription = "Szerkesztés", modifier = Modifier.size(18.dp))
                }
                IconButton(onClick = { confirmDelete = true }, modifier = Modifier.size(32.dp)) {
                    Icon(Icons.Default.Delete, contentDescription = "Törlés", modifier = Modifier.size(18.dp))
                }
            }

            if (parsed != null) {
                Spacer(Modifier.height(4.dp))
                when (parsed.type) {
                    "meal" -> {
                        Text(
                            parsed.food + if (parsed.firstTime) " (először)" else "",
                            fontWeight = FontWeight.SemiBold
                        )
                        val meta = listOfNotNull(
                            parsed.amount.ifBlank { null },
                            parsed.prep.ifBlank { null },
                            parsed.source.ifBlank { null }
                        ).joinToString(" · ")
                        if (meta.isNotBlank()) Text(meta, style = MaterialTheme.typography.bodySmall, color = Color.DarkGray)
                        if (parsed.brand.isNotBlank()) Text(parsed.brand, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                        if (parsed.allergens.isNotEmpty()) {
                            Text("Allergén: ${parsed.allergens.joinToString(", ")}", style = MaterialTheme.typography.bodySmall, color = Color(0xFFB71C1C))
                        }
                        if (parsed.traces.isNotEmpty()) {
                            Text("Nyomokban: ${parsed.traces.joinToString(", ")}", style = MaterialTheme.typography.bodySmall, color = Color(0xFFE65100))
                        }
                        if (parsed.triggers.isNotEmpty()) {
                            Text("Tényező: ${parsed.triggers.joinToString(", ")}", style = MaterialTheme.typography.bodySmall, color = Color(0xFF4E342E))
                        }
                    }
                    "symptom" -> {
                        val sevText = when (parsed.severity) { 1 -> "Enyhe"; 2 -> "Közepes"; else -> "Erős" }
                        val allSyms = (parsed.tags + listOfNotNull(parsed.other.ifBlank { null })).joinToString(", ")
                        Text("[$sevText] $allSyms", fontWeight = FontWeight.SemiBold, color = Color(0xFFB71C1C))
                        if (!linkedFoodName.isNullOrBlank()) {
                            val dStr = parsed.delayMin?.let { " (~${it} perc után)" } ?: ""
                            Text("Étel után: $linkedFoodName$dStr", style = MaterialTheme.typography.bodySmall)
                        }
                        if (parsed.duration.isNotBlank()) Text("Időtartam: ${parsed.duration}", style = MaterialTheme.typography.bodySmall)
                        if (parsed.action.isNotBlank()) Text("Teendő: ${parsed.action}", style = MaterialTheme.typography.bodySmall)
                    }
                    "stool" -> {
                        Text(DomainConstants.BRISTOL_LABELS[parsed.bristol] ?: "Bristol ${parsed.bristol}", fontWeight = FontWeight.SemiBold)
                    }
                }
                if (parsed.notes.isNotBlank()) {
                    Text("Megjegyzés: ${parsed.notes}", style = MaterialTheme.typography.bodySmall, color = Color.DarkGray)
                }
            }
        }
    }

    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("Bejegyzés törlése") },
            text = { Text("Biztosan törlöd ezt a bejegyzést?") },
            confirmButton = {
                TextButton(onClick = { confirmDelete = false; onDelete() }) { Text("Igen, törlés") }
            },
            dismissButton = {
                TextButton(onClick = { confirmDelete = false }) { Text("Mégse") }
            }
        )
    }
}

@Composable
fun PhasesTab(phases: List<CachedPhase>, onDelete: (String) -> Unit) {
    if (phases.isEmpty()) {
        Box(modifier = Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
            Text("Nincs rögzített eliminációs, visszavezetési vagy kezelési szakasz.", color = Color.Gray)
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
                "elim" -> "Elimináció (megvonás)"
                "reintro" -> "Visszavezetés"
                else -> "Kezelés"
            }
            Card(modifier = Modifier.fillMaxWidth()) {
                Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("$kindLabel: ${ph.subject}", fontWeight = FontWeight.Bold)
                        Text("${ph.start} – ${ph.end.ifBlank { "folyamatban" }}", style = MaterialTheme.typography.bodySmall)
                        if (ph.notes.isNotBlank()) Text(ph.notes, style = MaterialTheme.typography.bodySmall, color = Color.DarkGray)
                    }
                    IconButton(onClick = { onDelete(ph.id) }) {
                        Icon(Icons.Default.Delete, contentDescription = "Szakasz törlése")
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
    val initData = remember(existing) {
        existing?.let { runCatching { EntryData.fromJsonString(it.dataJson) }.getOrNull() }
    }

    var at by remember { mutableStateOf(initData?.at ?: DomainConstants.nowAtString()) }
    var notes by remember { mutableStateOf(initData?.notes ?: "") }

    // Meal fields
    var food by remember { mutableStateOf(initData?.food ?: "") }
    var brand by remember { mutableStateOf(initData?.brand ?: "") }
    var amount by remember { mutableStateOf(initData?.amount ?: "") }
    var prep by remember { mutableStateOf(initData?.prep ?: "") }
    var source by remember { mutableStateOf(initData?.source ?: "") }
    var firstTime by remember { mutableStateOf(initData?.firstTime ?: false) }
    var allergens by remember { mutableStateOf(initData?.allergens?.toSet() ?: emptySet()) }
    var traces by remember { mutableStateOf(initData?.traces?.toSet() ?: emptySet()) }
    var triggers by remember { mutableStateOf(initData?.triggers?.toSet() ?: emptySet()) }

    // Symptom fields
    var selectedTags by remember { mutableStateOf(initData?.tags?.toSet() ?: emptySet()) }
    var otherSym by remember { mutableStateOf(initData?.other ?: "") }
    var severity by remember { mutableIntStateOf(initData?.severity ?: 1) }
    var selectedMealId by remember { mutableStateOf(initData?.mealId) }
    var duration by remember { mutableStateOf(initData?.duration ?: "") }
    var action by remember { mutableStateOf(initData?.action ?: "") }

    // Stool fields
    var bristol by remember { mutableIntStateOf(initData?.bristol ?: 4) }
    var validationError by remember { mutableStateOf<String?>(null) }

    val title = when (kind) {
        "meal" -> if (existing == null) "Új étkezés" else "Étkezés szerkesztése"
        "symptom" -> if (existing == null) "Új tünet" else "Tünet szerkesztése"
        else -> if (existing == null) "Új széklet" else "Széklet szerkesztése"
    }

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
                    label = { Text("Időpont (ÉÉÉÉ-HH-NN ÓÓ:PP)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )

                when (kind) {
                    "meal" -> {
                        OutlinedTextField(
                            value = food,
                            onValueChange = { food = it },
                            label = { Text("Mit evett? *") },
                            placeholder = { Text("pl. rántotta, párolt répa") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                        OutlinedTextField(
                            value = brand,
                            onValueChange = { brand = it },
                            label = { Text("Márka, termék, összetevők") },
                            modifier = Modifier.fillMaxWidth()
                        )
                        OutlinedTextField(
                            value = amount,
                            onValueChange = { amount = it },
                            label = { Text("Mennyiség") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )

                        Text("Elkészítés", style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.PREPS.forEach { p ->
                                FilterChip(
                                    selected = prep == p,
                                    onClick = { prep = if (prep == p) "" else p },
                                    label = { Text(p) }
                                )
                            }
                        }

                        Text("Honnan származik?", style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.SOURCES.forEach { src ->
                                FilterChip(
                                    selected = source == src,
                                    onClick = { source = if (source == src) "" else src },
                                    label = { Text(src) }
                                )
                            }
                        }

                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = firstTime, onCheckedChange = { firstTime = it })
                            Text("Először kapta ezt az ételt")
                        }

                        Text("Allergének (csomagolás szerint)", style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.ALLERGENS.forEach { alg ->
                                FilterChip(
                                    selected = alg in allergens,
                                    onClick = { allergens = if (alg in allergens) allergens - alg else allergens + alg },
                                    label = { Text(alg) }
                                )
                            }
                        }

                        Text("Nyomokban tartalmazhat", style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.ALLERGENS.forEach { alg ->
                                FilterChip(
                                    selected = alg in traces,
                                    onClick = { traces = if (alg in traces) traces - alg else traces + alg },
                                    label = { Text(alg) }
                                )
                            }
                        }

                        Text("Egyéb jellemzők (triggerek)", style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.TRIGGERS.forEach { trg ->
                                FilterChip(
                                    selected = trg in triggers,
                                    onClick = { triggers = if (trg in triggers) triggers - trg else triggers + trg },
                                    label = { Text(trg) }
                                )
                            }
                        }
                    }

                    "symptom" -> {
                        DomainConstants.SYMPTOM_GROUPS.forEach { (group, tags) ->
                            Text(group, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold)
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                tags.forEach { tag ->
                                    FilterChip(
                                        selected = tag in selectedTags,
                                        onClick = { selectedTags = if (tag in selectedTags) selectedTags - tag else selectedTags + tag },
                                        label = { Text(tag) }
                                    )
                                }
                            }
                        }
                        OutlinedTextField(
                            value = otherSym,
                            onValueChange = { otherSym = it },
                            label = { Text("Más tünet") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )

                        Text("Erősség *", style = MaterialTheme.typography.labelLarge)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            listOf(1 to "Enyhe", 2 to "Közepes", 3 to "Erős").forEach { (v, lbl) ->
                                FilterChip(selected = severity == v, onClick = { severity = v }, label = { Text(lbl) })
                            }
                        }

                        Text("Melyik étkezés után?", style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            FilterChip(
                                selected = selectedMealId == null,
                                onClick = { selectedMealId = null },
                                label = { Text("Nem köthető étkezéshez") }
                            )
                            recentMeals.take(10).forEach { m ->
                                val mFood = runCatching { EntryData.fromJsonString(m.dataJson).food }.getOrDefault("Étkezés")
                                val mTime = m.at.substringAfter("T")
                                FilterChip(
                                    selected = selectedMealId == m.id,
                                    onClick = { selectedMealId = m.id },
                                    label = { Text("$mTime $mFood") }
                                )
                            }
                        }

                        Text("Mennyi ideig tartott?", style = MaterialTheme.typography.labelLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            DomainConstants.DURATIONS.forEach { d ->
                                FilterChip(
                                    selected = duration == d,
                                    onClick = { duration = if (duration == d) "" else d },
                                    label = { Text(d) }
                                )
                            }
                        }

                        OutlinedTextField(
                            value = action,
                            onValueChange = { action = it },
                            label = { Text("Mit tettetek?") },
                            placeholder = { Text("pl. antihisztamin, orvos hívása") },
                            modifier = Modifier.fillMaxWidth()
                        )
                    }

                    "stool" -> {
                        Text("Állag (Bristol-skála) *", style = MaterialTheme.typography.labelLarge)
                        DomainConstants.BRISTOL_LABELS.forEach { (num, lbl) ->
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { bristol = num }
                                    .padding(vertical = 2.dp)
                            ) {
                                RadioButton(selected = bristol == num, onClick = { bristol = num })
                                Text(lbl, style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }

                OutlinedTextField(
                    value = notes,
                    onValueChange = { notes = it },
                    label = { Text("Megjegyzés") },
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
                    validationError = "Érvénytelen időpont formátum (pl. 2026-12-16T08:30)."
                    return@Button
                }
                if (kind == "meal" && food.isBlank()) {
                    validationError = "Írd be, mit evett."
                    return@Button
                }
                if (kind == "symptom" && selectedTags.isEmpty() && otherSym.isBlank()) {
                    validationError = "Jelölj be legalább egy tünetet."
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
                Text("Mentés")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("Mégse") }
        }
    )
}

@Composable
fun PhaseEditorDialog(
    onDismiss: () -> Unit,
    onSave: (String, String, String, String, String) -> Unit
) {
    var kind by remember { mutableStateOf("elim") }
    var subject by remember { mutableStateOf("") }
    var start by remember { mutableStateOf(LocalDate.now().format(DomainConstants.DATE_FORMATTER)) }
    var end by remember { mutableStateOf("") }
    var notes by remember { mutableStateOf("") }
    var err by remember { mutableStateOf<String?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Új szakasz") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("elim" to "Elimináció", "reintro" to "Visszavezetés", "treat" to "Kezelés").forEach { (k, lbl) ->
                        FilterChip(selected = kind == k, onClick = { kind = k }, label = { Text(lbl) })
                    }
                }
                OutlinedTextField(
                    value = subject,
                    onValueChange = { subject = it },
                    label = { Text("Mit / milyen kezelés *") },
                    placeholder = { Text("pl. Tej vagy antibiotikum") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                OutlinedTextField(
                    value = start,
                    onValueChange = { start = it },
                    label = { Text("Kezdete (ÉÉÉÉ-HH-NN) *") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                OutlinedTextField(
                    value = end,
                    onValueChange = { end = it },
                    label = { Text("Vége (üresen hagyva: folyamatban)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                OutlinedTextField(
                    value = notes,
                    onValueChange = { notes = it },
                    label = { Text("Megjegyzés") },
                    modifier = Modifier.fillMaxWidth()
                )
                if (err != null) Text(err!!, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
        },
        confirmButton = {
            Button(onClick = {
                if (subject.isBlank()) {
                    err = "Add meg a szakasz tárgyát."
                    return@Button
                }
                if (start.length != 10) {
                    err = "Add meg a kezdődátumot (ÉÉÉÉ-HH-NN)."
                    return@Button
                }
                onSave(kind, subject, start, end, notes)
            }) { Text("Mentés") }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("Mégse") }
        }
    )
}

@Composable
fun ReauthDialog(vm: DiaryViewModel, onDismiss: () -> Unit) {
    var pass by remember { mutableStateOf("") }
    var showPass by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf<String?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Újrabelépés szükséges") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("A munkamenet lejárt. Az offline várólistán lévő tételeid megmaradtak; a feltöltéshez add meg újra a jelszavad.")
                OutlinedTextField(
                    value = pass,
                    onValueChange = { pass = it },
                    label = { Text("Jelszó (${Prefs.username()})") },
                    visualTransformation = if (showPass) VisualTransformation.None else PasswordVisualTransformation(),
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, autoCorrect = false,
                        capitalization = KeyboardCapitalization.None),
                    trailingIcon = {
                        IconButton(onClick = { showPass = !showPass }) {
                            Icon(if (showPass) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                                contentDescription = if (showPass) "Jelszó elrejtése" else "Jelszó megjelenítése")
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
                        if (res.isSuccess) onDismiss() else err = res.exceptionOrNull()?.message ?: "Hibás jelszó"
                    }
                }
            ) { Text("Belépés és szinkron") }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("Később") }
        }
    )
}
