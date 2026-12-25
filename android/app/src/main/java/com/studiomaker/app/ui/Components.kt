package com.studiomaker.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.TheaterComedy
import androidx.compose.material.icons.outlined.AccountBalance
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Business
import androidx.compose.material.icons.outlined.Celebration
import androidx.compose.material.icons.outlined.Checklist
import androidx.compose.material.icons.outlined.ChildCare
import androidx.compose.material.icons.outlined.ConfirmationNumber
import androidx.compose.material.icons.outlined.FormatQuote
import androidx.compose.material.icons.outlined.Lightbulb
import androidx.compose.material.icons.outlined.LocalOffer
import androidx.compose.material.icons.outlined.AutoStories
import androidx.compose.material.icons.outlined.Newspaper
import androidx.compose.material.icons.outlined.PersonAdd
import androidx.compose.material.icons.outlined.PhoneAndroid
import androidx.compose.material.icons.outlined.QueryStats
import androidx.compose.material.icons.outlined.RocketLaunch
import androidx.compose.material.icons.outlined.Science
import androidx.compose.material.icons.outlined.Insights
import androidx.compose.material.icons.outlined.Map
import androidx.compose.material.icons.outlined.Restaurant
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.CompareArrows
import androidx.compose.material.icons.outlined.Assignment
import androidx.compose.material.icons.outlined.CoPresent
import androidx.compose.material.icons.outlined.Memory
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material.icons.outlined.Eco
import androidx.compose.material.icons.outlined.SoupKitchen
import androidx.compose.material.icons.outlined.AccessibilityNew
import androidx.compose.material.icons.outlined.MenuBook
import androidx.compose.material.icons.outlined.Bedtime
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.studiomaker.app.data.Job
import com.studiomaker.app.data.RenderSettings
import com.studiomaker.app.data.Shot
import com.studiomaker.app.data.StyleDef
import com.studiomaker.app.ui.theme.Studio
import com.studiomaker.app.ui.theme.Tabular

/** One icon per template (same subjects as the web icons). */
val TemplateIcons: Map<String, ImageVector> = mapOf(
    "product-launch" to Icons.Outlined.RocketLaunch,
    "app-demo" to Icons.Outlined.PhoneAndroid,
    "promo" to Icons.Outlined.LocalOffer,
    "brand-story" to Icons.Outlined.AutoStories,
    "science" to Icons.Outlined.Science,
    "kids" to Icons.Outlined.ChildCare,
    "history" to Icons.Outlined.AccountBalance,
    "tutorial" to Icons.Outlined.Checklist,
    "annual-report" to Icons.Outlined.Insights,
    "data-insight" to Icons.Outlined.QueryStats,
    "news-brief" to Icons.Outlined.Newspaper,
    "knowledge-card" to Icons.Outlined.Lightbulb,
    "quote" to Icons.Outlined.FormatQuote,
    "company-intro" to Icons.Outlined.Business,
    "recruiting" to Icons.Outlined.PersonAdd,
    "event-invite" to Icons.Outlined.ConfirmationNumber,
    "festival" to Icons.Outlined.Celebration,
    "travel-guide" to Icons.Outlined.Map,
    "restaurant-menu" to Icons.Outlined.Restaurant,
    "real-estate" to Icons.Outlined.Home,
    "course-promo" to Icons.Outlined.School,
    "product-compare" to Icons.Outlined.CompareArrows,
    "customer-case" to Icons.Outlined.Assignment,
    "onboarding" to Icons.Outlined.PersonAdd,
    "project-pitch" to Icons.Outlined.CoPresent,
    "how-it-works" to Icons.Outlined.Memory,
    "safety-training" to Icons.Outlined.Shield,
    "public-service" to Icons.Outlined.Eco,
    "recipe" to Icons.Outlined.SoupKitchen,
    "fitness" to Icons.Outlined.AccessibilityNew,
    "book-summary" to Icons.Outlined.MenuBook,
    "bedtime-story" to Icons.Outlined.Bedtime,
    "wedding-invite" to Icons.Outlined.FavoriteBorder,
)

fun templateIcon(id: String?) = TemplateIcons[id] ?: if (id?.startsWith("drama-") == true) Icons.Outlined.TheaterComedy else Icons.Outlined.AutoAwesome

fun hex(c: String): Color = runCatching { Color(android.graphics.Color.parseColor(c)) }.getOrDefault(Studio.LineStrong)

val STATUS_TEXT = mapOf(
    "pending" to "等待中", "voice" to "配音", "writing animation" to "编写动画", "modeling" to "3D 建模", "building set" to "搭建布景", "designing characters" to "设计角色", "test render" to "试渲染", "rendering" to "渲染",
    "reviewing" to "审片", "re-rendering" to "按审片修改", "editing" to "剪辑", "done" to "完成", "failed" to "失败",
    "queued" to "排队中", "planning" to "编排故事线、分镜与声音", "composing" to "合成成片",
)
private val STATUS_PROGRESS = mapOf(
    "pending" to 0f, "voice" to .08f, "writing animation" to .3f, "building set" to .04f, "designing characters" to .1f, "modeling" to .12f, "test render" to .25f, "rendering" to .55f, "reviewing" to .7f,
    "re-rendering" to .82f, "editing" to .92f, "done" to 1f, "failed" to 1f,
)
fun statusLabel(s: String) = STATUS_TEXT[s] ?: if (s.startsWith("fixing")) "修复渲染错误" else s.replace("rendering ", "渲染 ")
fun statusProgress(s: String) = STATUS_PROGRESS[s] ?: when {
    s.startsWith("fixing") -> .5f
    s.startsWith("rendering ") -> .4f + (s.filter(Char::isDigit).toIntOrNull() ?: 0) * .005f
    else -> .2f
}

private val CJK = Regex("[\\u3040-\\u30ff\\u3400-\\u9fff\\uac00-\\ud7af]")

/** Speaking time at ~4 CJK chars or 2.5 words per second. */
private fun speechSeconds(text: String, settings: RenderSettings): Double {
    val cjk = CJK.findAll(text).count()
    return (if (cjk > 0) cjk / 4.0 else text.trim().split(Regex("\\s+")).size / 2.5) * (100.0 / settings.speechRate)
}

/** Estimated shot length: what is said in it, else the shot's own seconds. */
fun shotSeconds(shot: Shot, settings: RenderSettings): Double {
    val lines = shot.lines.filter { it.text.isNotBlank() }
    if (lines.isNotEmpty()) return maxOf(2.0, shot.seconds, lines.sumOf { it.pause + speechSeconds(it.text, settings) } + .75)
    if (settings.narration && shot.narration.isNotBlank()) return maxOf(3.0, speechSeconds(shot.narration, settings) + 1)
    return maxOf(3.0, shot.seconds)
}

fun timecode(sec: Double) = "%02d:%02d".format((sec / 60).toInt(), (sec % 60).toInt())

/** The signature element: shots laid out to scale on a timeline, showing render progress in place. */
@Composable
fun TimelineRibbon(shots: List<Shot>, settings: RenderSettings, job: Job?, onShotClick: (Int) -> Unit) {
    val durations = shots.map { shotSeconds(it, settings) }
    val total = durations.sum().coerceAtLeast(1.0)
    val step = listOf(2, 5, 10, 15, 30, 60).firstOrNull { total / it <= 6 } ?: 60
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).background(Studio.Frame).padding(10.dp)
    ) {
        BoxWithConstraints(Modifier.fillMaxWidth().height(16.dp)) {
            var t = 0
            while (t <= total) {
                val x = maxWidth * (t / total).toFloat()
                Text(
                    timecode(t.toDouble()), color = Color(0xFF8D97A8), fontSize = 10.sp, style = Tabular,
                    modifier = Modifier.offset(x = if (t == 0) x else x - 14.dp)
                )
                t += step
            }
        }
        Row(Modifier.fillMaxWidth().height(52.dp).padding(top = 4.dp), horizontalArrangement = Arrangement.spacedBy(3.dp)) {
            shots.forEachIndexed { i, shot ->
                val state = job?.shots?.getOrNull(i)?.status
                val fill = when (state) {
                    null -> 0f
                    else -> statusProgress(state)
                }
                val fillColor = when (state) {
                    "done" -> Studio.Ok.copy(alpha = .55f)
                    "failed" -> Studio.Err.copy(alpha = .5f)
                    else -> Studio.Progress.copy(alpha = .5f)
                }
                Box(
                    Modifier.weight(durations[i].toFloat()).fillMaxHeight().clip(RoundedCornerShape(5.dp))
                        .background(Studio.FrameClip)
                        .border(1.dp, if (state == "failed") Studio.Err else Color(0xFF3D485B), RoundedCornerShape(5.dp))
                        .clickable { onShotClick(i) }
                ) {
                    Box(Modifier.fillMaxHeight().fillMaxWidth(fill).background(fillColor))
                    Column(Modifier.padding(horizontal = 6.dp, vertical = 4.dp)) {
                        Text("${i + 1}", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                        Text(
                            shot.narration.ifBlank { shot.lines.joinToString(" ") { it.text } }.ifBlank { shot.scene }, color = Color(0xFF9AA5B8), fontSize = 10.sp,
                            maxLines = 1, overflow = TextOverflow.Ellipsis
                        )
                    }
                    if (state != null) Text(
                        statusLabel(state), color = Color.White, fontSize = 9.sp,
                        modifier = Modifier.align(Alignment.BottomEnd).padding(end = 4.dp, bottom = 2.dp)
                    )
                }
            }
        }
    }
}

/** Abstract poster drawn from a style's swatch, framed at the template's aspect ratio. */
@Composable
fun StylePoster(style: StyleDef?, aspect: String, modifier: Modifier = Modifier) {
    val sw = style?.swatch?.map(::hex) ?: listOf(Studio.Line, Studio.Muted, Studio.LineStrong, Studio.Ink2, Studio.Ink)
    val seed = (style?.id ?: "x").sumOf { it.code }
    fun r(k: Int) = (((seed * (k + 3) * 9301 + 49297) % 233280) / 233280f)
    Canvas(modifier) {
        val ratio = when (aspect) { "9:16" -> 9f / 16f; "1:1" -> 1f; else -> 16f / 9f }
        val h = size.height * .8f
        val w = minOf(h * ratio, size.width * .86f)
        val fh = w / ratio
        val left = (size.width - w) / 2
        val top = (size.height - fh) / 2
        drawRoundRect(sw[0], Offset(left, top), Size(w, fh), CornerRadius(6f))
        drawCircle(sw[1], w * .17f, Offset(left + w * (.25f + r(1) * .3f), top + fh * (.32f + r(2) * .2f)))
        drawRoundRect(sw[2], Offset(left + w * (.48f + r(3) * .2f), top + fh * (.58f + r(4) * .1f)), Size(w * .38f, fh * .13f), CornerRadius(4f))
        rotate(r(7) * 45f, Offset(left + w * .2f, top + fh * .78f)) {
            drawRect(sw[3], Offset(left + w * (.12f + r(5) * .1f), top + fh * .7f), Size(w * .13f, w * .13f))
        }
        drawRoundRect(sw[4], Offset(left + w * .08f, top + fh * .1f), Size(w * .3f, fh * .05f), CornerRadius(3f))
        drawRoundRect(sw[4].copy(alpha = .55f), Offset(left + w * .08f, top + fh * .2f), Size(w * .2f, fh * .035f), CornerRadius(3f))
    }
}

@Composable
fun IconBadge(icon: ImageVector, tint: Color, size: Int = 34) {
    Box(
        Modifier.size(size.dp).clip(RoundedCornerShape(9.dp)).background(Studio.Surface2)
            .border(1.dp, Studio.Line, RoundedCornerShape(9.dp)),
        contentAlignment = Alignment.Center
    ) { Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size((size * .6f).dp)) }
}

@Composable
fun StatusPill(job: Job) {
    val (bg, fg, text) = when (job.status) {
        "done" -> Triple(Color(0xFFE6F4EA), Studio.Ok, "${job.duration?.let { "%.1f".format(it) } ?: ""} 秒")
        "failed" -> Triple(Color(0xFFFDECEC), Studio.Err, "失败")
        else -> Triple(Color(0xFFE3F4F6), Studio.Progress, "渲染中")
    }
    Text(
        text, color = fg, fontSize = 11.sp, style = Tabular,
        modifier = Modifier.clip(RoundedCornerShape(10.dp)).background(bg).padding(horizontal = 8.dp, vertical = 1.dp)
    )
}

@Composable
fun SectionLabel(text: String, modifier: Modifier = Modifier) =
    Text(text, style = MaterialTheme.typography.labelLarge, color = Studio.Ink2, modifier = modifier.padding(bottom = 6.dp))

@Composable
fun Swatch(colors: List<String>, modifier: Modifier = Modifier) {
    Row(modifier.fillMaxSize()) { colors.take(4).forEach { Box(Modifier.weight(1f).fillMaxHeight().background(hex(it))) } }
}
