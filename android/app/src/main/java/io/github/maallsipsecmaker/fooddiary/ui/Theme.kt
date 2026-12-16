package io.github.maallsipsecmaker.fooddiary.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import io.github.maallsipsecmaker.fooddiary.data.ThemeMode

private val LightColorScheme = lightColorScheme(
    primary = Color(0xFF1E6B52),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFD5EFE5),
    onPrimaryContainer = Color(0xFF062117),
    secondary = Color(0xFF3A6B5C),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFDCECE6),
    onSecondaryContainer = Color(0xFF10241D),
    background = Color(0xFFF6F8F7),
    onBackground = Color(0xFF161D1A),
    surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF161D1A),
    surfaceVariant = Color(0xFFE7EDE9),
    onSurfaceVariant = Color(0xFF434E49)
)

private val DarkColorScheme = darkColorScheme(
    primary = Color(0xFF7AD8B6),
    onPrimary = Color(0xFF003828),
    primaryContainer = Color(0xFF00513C),
    onPrimaryContainer = Color(0xFF96F5D1),
    secondary = Color(0xFFB1CCC1),
    onSecondary = Color(0xFF1D352D),
    secondaryContainer = Color(0xFF334B43),
    onSecondaryContainer = Color(0xFFCCE8DD),
    background = Color(0xFF101513),
    onBackground = Color(0xFFE0E4E1),
    surface = Color(0xFF181E1B),
    onSurface = Color(0xFFE0E4E1),
    surfaceVariant = Color(0xFF232B27),
    onSurfaceVariant = Color(0xFFBFC9C3)
)

@Immutable
data class SemanticColors(
    val syncOkBg: Color,
    val syncOkDot: Color,
    val syncWarnBg: Color,
    val syncWarnDot: Color,
    val syncErrBg: Color,
    val syncErrDot: Color,
    val syncText: Color,
    val badgeMeal: Color,
    val badgeSymptom: Color,
    val badgeStool: Color,
    val pendingText: Color,
    val allergenText: Color,
    val traceText: Color,
    val triggerText: Color
)

private val LightSemanticColors = SemanticColors(
    syncOkBg = Color(0xFFE8F5E9),
    syncOkDot = Color(0xFF2E7D32),
    syncWarnBg = Color(0xFFFFF8E1),
    syncWarnDot = Color(0xFFEF6C00),
    syncErrBg = Color(0xFFFDECEA),
    syncErrDot = Color(0xFFC62828),
    syncText = Color(0xFF1B1F1D),
    badgeMeal = Color(0xFF1E6B52),
    badgeSymptom = Color(0xFFC62828),
    badgeStool = Color(0xFF6D4C41),
    pendingText = Color(0xFFE65100),
    allergenText = Color(0xFFB71C1C),
    traceText = Color(0xFFE65100),
    triggerText = Color(0xFF4E342E)
)

private val DarkSemanticColors = SemanticColors(
    syncOkBg = Color(0xFF162B20),
    syncOkDot = Color(0xFF66BB6A),
    syncWarnBg = Color(0xFF2D2212),
    syncWarnDot = Color(0xFFFFA726),
    syncErrBg = Color(0xFF331618),
    syncErrDot = Color(0xFFEF5350),
    syncText = Color(0xFFE6EBE8),
    badgeMeal = Color(0xFF1F6F54),
    badgeSymptom = Color(0xFFB71C1C),
    badgeStool = Color(0xFF5D4037),
    pendingText = Color(0xFFFFB74D),
    allergenText = Color(0xFFFF8A80),
    traceText = Color(0xFFFFCC80),
    triggerText = Color(0xFFD7CCC8)
)

val LocalSemanticColors = staticCompositionLocalOf { LightSemanticColors }

@Composable
fun isAppInDarkTheme(mode: ThemeMode): Boolean {
    return when (mode) {
        ThemeMode.SYSTEM -> isSystemInDarkTheme()
        ThemeMode.LIGHT -> false
        ThemeMode.DARK -> true
    }
}

@Composable
fun FoodDiaryTheme(
    themeMode: ThemeMode,
    content: @Composable () -> Unit
) {
    val dark = isAppInDarkTheme(themeMode)
    val colorScheme = if (dark) DarkColorScheme else LightColorScheme
    val semanticColors = if (dark) DarkSemanticColors else LightSemanticColors

    CompositionLocalProvider(LocalSemanticColors provides semanticColors) {
        MaterialTheme(
            colorScheme = colorScheme,
            content = content
        )
    }
}
