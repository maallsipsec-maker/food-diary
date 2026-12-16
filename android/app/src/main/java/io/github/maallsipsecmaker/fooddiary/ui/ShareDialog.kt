package io.github.maallsipsecmaker.fooddiary.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.widget.Toast
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.qrcode.QRCodeWriter
import com.google.zxing.qrcode.decoder.ErrorCorrectionLevel
import io.github.maallsipsecmaker.fooddiary.i18n.I18n
import io.github.maallsipsecmaker.fooddiary.sync.ApiClient
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/** QR-kód képként: fekete-fehér, 1 pixel modulonként (a megjelenítés nagyítja, élesen). */
fun qrBitmap(text: String): Bitmap {
    val m = QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, 0, 0,
        mapOf(EncodeHintType.ERROR_CORRECTION to ErrorCorrectionLevel.M, EncodeHintType.MARGIN to 2))
    val bmp = Bitmap.createBitmap(m.width, m.height, Bitmap.Config.ARGB_8888)
    for (y in 0 until m.height) for (x in 0 until m.width)
        bmp.setPixel(x, y, if (m.get(x, y)) android.graphics.Color.BLACK else android.graphics.Color.WHITE)
    return bmp
}

/**
 * Megosztás az orvosnak: csak olvasható, lejáró link a kiválasztott gyerek riportjához, QR-kóddal.
 * A rendelőben a telefon képernyőjéről beolvasható; másolható és elküldhető is. Kapcsolat kell hozzá.
 */
@Composable
fun ShareDialog(profileId: String, childName: String, onDismiss: () -> Unit) {
    val s = LocalStrings.current
    val t = { key: String -> I18n.t(s.lang, key) }
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var days by remember { mutableIntStateOf(7) }
    var busy by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf<String?>(null) }
    var link by remember { mutableStateOf<Pair<String, Long>?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(t("rep.share")) },
        text = {
            Column(
                modifier = Modifier.fillMaxWidth().verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                val current = link
                if (current == null) {
                    Text(t("share.valid"), style = MaterialTheme.typography.labelLarge)
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf(1, 7, 30).forEach { d ->
                            FilterChip(selected = days == d, onClick = { days = d }, label = { Text(t("share.days$d")) })
                        }
                    }
                    Text(
                        if (childName.isNotBlank()) I18n.t(s.lang, "share.warnNamed", "child" to childName) else t("share.warn"),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                } else {
                    val (url, exp) = current
                    val bmp = remember(url) { qrBitmap(url).asImageBitmap() }
                    Box(
                        modifier = Modifier.fillMaxWidth(),
                        contentAlignment = Alignment.Center
                    ) {
                        // mindig fehér háttéren (sötét témában is beolvasható legyen)
                        Image(
                            bitmap = bmp,
                            contentDescription = t("share.qrAlt"),
                            filterQuality = FilterQuality.None,
                            modifier = Modifier
                                .size(240.dp)
                                .clip(RoundedCornerShape(8.dp))
                                .background(Color.White)
                        )
                    }
                    val expText = Instant.ofEpochMilli(exp).atZone(ZoneId.systemDefault())
                        .format(DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM, FormatStyle.SHORT).withLocale(I18n.locale(s.lang)))
                    Text(I18n.t(s.lang, "share.qrNote", "exp" to expText), style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center)
                    SelectionContainerText(url)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(onClick = {
                            val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                            cm.setPrimaryClip(ClipData.newPlainText(t("share.linkLabel"), url))
                            Toast.makeText(context, t("share.copied"), Toast.LENGTH_SHORT).show()
                        }) { Text(t("share.copy")) }
                        OutlinedButton(onClick = {
                            val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, url)
                            context.startActivity(Intent.createChooser(send, t("rep.share")))
                        }) { Text(t("and.shareSend")) }
                    }
                }
                if (err != null) Text(err!!, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
        },
        confirmButton = {
            if (link == null) {
                Button(enabled = !busy, onClick = {
                    busy = true
                    err = null
                    scope.launch {
                        val res = withContext(Dispatchers.IO) { runCatching { ApiClient.createShare(days, profileId) } }
                        busy = false
                        res.onSuccess { link = it }.onFailure {
                            err = if (it is java.io.IOException) t("and.shareOffline") else (it.message ?: t("share.createFailed"))
                        }
                    }
                }) { Text(t("share.create")) }
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(t("form.close")) } }
    )
}

@Composable
private fun SelectionContainerText(text: String) {
    androidx.compose.foundation.text.selection.SelectionContainer {
        Text(text, style = MaterialTheme.typography.bodySmall)
    }
}
