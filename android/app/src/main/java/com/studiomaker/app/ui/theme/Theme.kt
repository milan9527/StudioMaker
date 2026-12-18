package com.studiomaker.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

// Same "light table" palette as the web app
object Studio {
    val Paper = Color(0xFFEEF0F3)
    val Surface = Color(0xFFFFFFFF)
    val Surface2 = Color(0xFFF6F7F9)
    val Ink = Color(0xFF18202B)
    val Ink2 = Color(0xFF485263)
    val Muted = Color(0xFF7B8594)
    val Line = Color(0xFFDCE0E6)
    val LineStrong = Color(0xFFC5CBD4)
    val Frame = Color(0xFF1E2430)
    val FrameClip = Color(0xFF2E3747)
    val FrameInk = Color(0xFFDDE3EC)
    val Accent = Color(0xFFD6336C)
    val AccentSoft = Color(0xFFFCE8EF)
    val Progress = Color(0xFF0C8599)
    val Ok = Color(0xFF2B8A3E)
    val Err = Color(0xFFC92A2A)
}

private val colors = lightColorScheme(
    primary = Studio.Accent,
    onPrimary = Color.White,
    primaryContainer = Studio.AccentSoft,
    onPrimaryContainer = Studio.Ink,
    secondary = Studio.Progress,
    onSecondary = Color.White,
    secondaryContainer = Studio.Ink,
    onSecondaryContainer = Color.White,
    background = Studio.Paper,
    onBackground = Studio.Ink,
    surface = Studio.Surface,
    onSurface = Studio.Ink,
    surfaceVariant = Studio.Surface2,
    onSurfaceVariant = Studio.Ink2,
    surfaceContainer = Studio.Surface,
    surfaceContainerLow = Studio.Surface,
    surfaceContainerHigh = Studio.Surface,
    outline = Studio.LineStrong,
    outlineVariant = Studio.Line,
    error = Studio.Err,
)

private val type = Typography().run {
    copy(
        titleLarge = titleLarge.copy(fontWeight = FontWeight.Bold, fontSize = 20.sp),
        titleMedium = titleMedium.copy(fontWeight = FontWeight.SemiBold),
        labelLarge = labelLarge.copy(fontWeight = FontWeight.SemiBold),
    )
}

val Tabular = TextStyle(fontFeatureSettings = "tnum")

@Composable
fun StudioTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = colors, typography = type, content = content)
}
