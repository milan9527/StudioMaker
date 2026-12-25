@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)

package com.studiomaker.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.PlayArrow
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.layout.heightIn
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.MenuAnchorType
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.studiomaker.app.BuildConfig
import com.studiomaker.app.StudioViewModel
import com.studiomaker.app.data.Character
import com.studiomaker.app.data.Line
import com.studiomaker.app.data.Shot
import com.studiomaker.app.data.Voice
import com.studiomaker.app.ui.theme.Studio
import com.studiomaker.app.ui.theme.Tabular
import kotlinx.coroutines.launch

@Composable
fun CreateScreen(vm: StudioViewModel, onPlay: (String) -> Unit, onTemplates: () -> Unit) {
    var showOptions by remember { mutableStateOf(false) }
    val listState = rememberLazyListState()
    val scope = rememberCoroutineScope()
    val sb = vm.storyboard
    val job = vm.job

    Box(Modifier.fillMaxSize()) {
        LazyColumn(
            state = listState,
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 16.dp, bottom = 120.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item { Composer(vm, onOptions = { showOptions = true }, onTemplates = onTemplates) }
            if (job?.mode == "automatic") {
                item {
                    Surface(color = Studio.Surface, shape = RoundedCornerShape(12.dp)) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(job.storyboard.title, style = MaterialTheme.typography.titleMedium)
                            Text(statusLabel(job.status), color = if (job.status == "failed") Studio.Err else Studio.Progress)
                            Text(
                                if (job.storyboard.drama || job.settings.kind == "drama") "故事与剧本 → 角色设计与配音 → 表演动画 → 配乐与合成"
                                else if (job.settings.narration) "故事线与分镜 → 风格与配音 → 动画制作 → 合成成片"
                                else "故事线与分镜 → 风格与画面文案 → 动画制作 → 合成成片",
                                style = MaterialTheme.typography.bodySmall,
                            )
                            Text(
                                job.error ?: if (job.running) "可以离开页面，稍后在「作品」中查看进度。" else "视频已完成，可播放或下载。",
                                color = Studio.Muted, style = MaterialTheme.typography.bodySmall,
                            )
                            if (job.status == "failed" && job.storyboard.shots.isEmpty()) {
                                OutlinedButton(onClick = vm::retry) { Text("重试制作") }
                            }
                        }
                    }
                }
            }

            if (sb != null && sb.shots.isNotEmpty()) {
                item {
                    Column {
                        Text(sb.title, style = MaterialTheme.typography.titleLarge)
                        val total = sb.shots.sumOf { shotSeconds(it, vm.settings) }
                        Text("${sb.shots.size} 个镜头，约 ${total.toInt()} 秒，${sb.aspectRatio}", color = Studio.Muted, style = Tabular.copy(fontSize = 13.sp))
                        if (sb.storyline.isNotBlank()) {
                            Text("故事线", style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(top = 12.dp))
                            Text(sb.storyline, color = Studio.Ink2, style = MaterialTheme.typography.bodyMedium)
                            val voice = vm.catalog?.voices?.firstOrNull { it.id == vm.settings.voice }
                            Text(
                                listOfNotNull(vm.style(sb.styleId)?.name,
                                    if (sb.drama) "短剧 · ${sb.characters.size} 个角色" else if (vm.settings.narration) voice?.name ?: "自动配音" else "无旁白",
                                    if (vm.settings.narration || sb.drama) "语速 ${vm.settings.speechRate}%" else null,
                                ).joinToString(" · "), color = Studio.Muted, style = MaterialTheme.typography.bodySmall,
                            )
                        }
                    }
                }
                vm.template(vm.fromTemplate)?.let { t ->
                    item {
                        Surface(color = Studio.AccentSoft, shape = RoundedCornerShape(10.dp)) {
                            Column(Modifier.padding(12.dp)) {
                                Row(verticalAlignment = Alignment.Top) {
                                    Icon(templateIcon(t.id), null, tint = Studio.Accent, modifier = Modifier.size(18.dp))
                                    Spacer(Modifier.width(8.dp))
                                    Text(
                                        "这是「${t.name}」模板的完整示例。示例品牌、业务数据和活动信息仅作演示，请替换成你的实际信息；也可以只改上方创意，让模型按模板结构重写全部镜头。",
                                        color = Studio.Ink2, style = MaterialTheme.typography.bodySmall,
                                    )
                                }
                                TextButton(onClick = vm::generateStoryboard, enabled = !vm.generating && !vm.submitting && job?.running != true, modifier = Modifier.align(Alignment.End)) {
                                    Text("按我的创意重写分镜")
                                }
                            }
                        }
                    }
                }
                item {
                    TimelineRibbon(sb.shots, vm.settings, job) { i -> scope.launch { listState.animateScrollToItem(firstShotItem(vm) + i) } }
                }
                item {
                    OutlinedTextField(
                        value = sb.design, onValueChange = { vm.storyboard = sb.copy(design = it) },
                        readOnly = job?.running == true,
                        label = { Text("设计规范（所有镜头共享）") }, minLines = 3, maxLines = 6,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
                if (sb.drama) item { CastCard(vm, sb.characters) }
                itemsIndexed(sb.shots) { i, shot -> ShotCard(vm, i, shot) }
                item {
                    OutlinedButton(onClick = vm::addShot, enabled = job?.running != true && sb.shots.size < 12, modifier = Modifier.fillMaxWidth()) {
                        Icon(Icons.Outlined.Add, null); Spacer(Modifier.width(6.dp)); Text("添加镜头")
                    }
                }
            }
        }

        if (sb != null && sb.shots.isNotEmpty()) RenderBar(vm, onPlay, Modifier.align(Alignment.BottomCenter))
    }

    if (showOptions) OptionsSheet(vm) { showOptions = false }
}

/** Index of the first shot card in the lazy list (composer, title, optional notice, ribbon, design). */
private fun firstShotItem(vm: StudioViewModel) = 4 + (if (vm.storyboard?.drama == true) 1 else 0) +
    (if (vm.template(vm.fromTemplate) != null) 1 else 0) + (if (vm.job?.mode == "automatic") 1 else 0)

@Composable
private fun Composer(vm: StudioViewModel, onOptions: () -> Unit, onTemplates: () -> Unit) {
    Surface(shape = RoundedCornerShape(12.dp), color = Studio.Surface, modifier = Modifier.border(1.dp, Studio.Line, RoundedCornerShape(12.dp))) {
        Column(Modifier.padding(14.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text(
                    if (vm.automatic) "一句话成片" else vm.template(vm.options.templateId)?.name ?: "分镜编辑",
                    style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f),
                )
                TextButton(onClick = onTemplates, enabled = !vm.generating && !vm.submitting) {
                    Text(if (vm.automatic) "选择模板" else "更换模板")
                }
            }
            if (!vm.automatic) TextButton(onClick = vm::returnToAutomatic, enabled = !vm.generating && !vm.submitting) {
                Text("返回一句话成片")
            }
            if (vm.automatic) Text(
                "描述主题和重点，或粘贴素材。时长、画幅、风格、配音和字幕要求都可直接写入，未指定的由系统安排。",
                color = Studio.Muted, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 10.dp),
            )
            if (!vm.automatic) FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                val t = vm.template(vm.options.templateId)
                if (t != null) {
                    AssistChip(
                        onClick = onTemplates,
                        label = { Text(t.name) },
                        leadingIcon = { Icon(templateIcon(t.id), null, tint = Studio.Accent, modifier = Modifier.size(16.dp)) },
                        trailingIcon = {
                            Icon(Icons.Outlined.Close, "移除模板", Modifier.size(16.dp).clickable { vm.options = vm.options.copy(templateId = null) })
                        },
                    )
                } else {
                    AssistChip(
                        onClick = onTemplates,
                        label = { Text("选择模板") },
                        leadingIcon = { Icon(templateIcon(null), null, tint = Studio.Accent, modifier = Modifier.size(16.dp)) },
                    )
                }
                val s = vm.style(vm.options.styleId)
                if (s != null) {
                    AssistChip(
                        onClick = onOptions,
                        label = { Text(s.name) },
                        leadingIcon = { Box(Modifier.size(width = 22.dp, height = 12.dp).clip(RoundedCornerShape(3.dp))) { Swatch(s.swatch.drop(1)) } },
                    )
                } else {
                    AssistChip(onClick = onOptions, label = { Text("风格：自动") })
                }
            }
            OutlinedTextField(
                value = vm.idea, onValueChange = { vm.idea = it.take(4000) },
                placeholder = { Text("例如：给小学生讲光合作用，45 秒，活泼插画，普通话配音，带字幕") },
                minLines = 3, modifier = Modifier.fillMaxWidth().padding(top = 6.dp),
            )
            Row(Modifier.fillMaxWidth().padding(top = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                OutlinedButton(onClick = onOptions) { Icon(Icons.Outlined.Tune, null, Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text(if (vm.automatic) "输出" else "选项") }
                Spacer(Modifier.weight(1f))
                Button(onClick = { if (vm.automatic) vm.startAutomatic() else vm.generateStoryboard() },
                    enabled = !vm.generating && !vm.submitting && vm.job?.running != true, shape = RoundedCornerShape(8.dp)) {
                    if (vm.generating || vm.submitting) {
                        CircularProgressIndicator(Modifier.size(16.dp), color = Color.White, strokeWidth = 2.dp)
                        Spacer(Modifier.width(8.dp)); Text(if (vm.generating) "正在写分镜" else "提交中")
                    } else Text(if (vm.automatic) "自动生成视频" else "先生成分镜")
                }
            }
        }
    }
}

@Composable
private fun ShotCard(vm: StudioViewModel, index: Int, shot: Shot) {
    var start = 0.0
    vm.storyboard?.shots?.take(index)?.forEach { start += shotSeconds(it, vm.settings) }
    Surface(shape = RoundedCornerShape(12.dp), color = Studio.Surface, modifier = Modifier.border(1.dp, Studio.Line, RoundedCornerShape(12.dp))) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(6.dp)).background(Studio.Frame).padding(horizontal = 10.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("%02d".format(index + 1), color = Color.White, fontWeight = FontWeight.ExtraBold, fontSize = 20.sp)
                Spacer(Modifier.width(10.dp))
                Text("${timecode(start)} 起，${"%.1f".format(shotSeconds(shot, vm.settings))} 秒", color = Color(0xFF9AA5B8), style = Tabular.copy(fontSize = 12.sp))
                Spacer(Modifier.weight(1f))
                IconButton(onClick = { vm.removeShot(index) }, enabled = vm.job?.running != true, modifier = Modifier.size(28.dp)) {
                    Icon(Icons.Outlined.Close, "删除镜头 ${index + 1}", tint = Color(0xFF9AA5B8), modifier = Modifier.size(18.dp))
                }
            }
            vm.job?.shots?.getOrNull(index)?.error?.let { Text(it, color = Studio.Err, style = MaterialTheme.typography.bodySmall) }
            OutlinedTextField(
                value = shot.scene, onValueChange = { vm.updateShot(index, shot.copy(scene = it)) },
                readOnly = vm.job?.running == true,
                label = { Text("画面与动效") }, minLines = 3, maxLines = 8, modifier = Modifier.fillMaxWidth(),
            )
            val drama = vm.storyboard?.drama == true
            if (drama) DialogueEditor(vm, index, shot)
            if (!drama && vm.settings.narration) {
                OutlinedTextField(
                    value = shot.narration, onValueChange = { vm.updateShot(index, shot.copy(narration = it)) },
                    readOnly = vm.job?.running == true,
                    label = { Text("旁白与字幕") }, minLines = 2, modifier = Modifier.fillMaxWidth(),
                )
            } else {
                OutlinedTextField(
                    value = shot.seconds.toString(),
                    onValueChange = { v -> v.toDoubleOrNull()?.let { vm.updateShot(index, shot.copy(seconds = it.coerceIn(if (drama) 2.0 else 3.0, 15.0))) } },
                    readOnly = vm.job?.running == true,
                    label = { Text(if (drama) "镜头时长（秒，台词较长时自动延长）" else "镜头时长（秒，3–15）") }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal), modifier = Modifier.fillMaxWidth(),
                )
            }
            val places = vm.catalog?.ambience.orEmpty()
            if (places.isNotEmpty()) Dropdown("环境声", listOf<Pair<String?, String>>("" to "无") + places.map { it.id to it.name }, shot.ambience) {
                vm.updateShot(index, shot.copy(ambience = it ?: ""))
            }
        }
    }
}

/** The people of a short drama: name, looks and voice. */
@Composable
private fun CastCard(vm: StudioViewModel, characters: List<Character>) {
    val locked = vm.job?.running == true
    Surface(shape = RoundedCornerShape(12.dp), color = Studio.Surface, modifier = Modifier.border(1.dp, Studio.Line, RoundedCornerShape(12.dp))) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("角色", style = MaterialTheme.typography.titleMedium)
            Text("外形决定所有镜头里的造型；每个角色用自己的声音说话。", color = Studio.Muted, style = MaterialTheme.typography.bodySmall)
            characters.forEachIndexed { i, c ->
                OutlinedTextField(c.name, { vm.updateCharacter(i, c.copy(name = it.take(20))) }, readOnly = locked, singleLine = true,
                    label = { Text("名字") }, modifier = Modifier.fillMaxWidth())
                if (!locked) VoicePicker(vm, vm.storyboard?.language, "${c.name}的声音", c.voice) { id ->
                    val gender = vm.catalog?.voices?.firstOrNull { it.id == id }?.gender ?: c.gender
                    vm.updateCharacter(i, c.copy(voice = id, gender = gender, voiceFixed = true))
                }
                OutlinedTextField(c.look, { vm.updateCharacter(i, c.copy(look = it)) }, readOnly = locked,
                    label = { Text("外形") }, minLines = 2, maxLines = 5, modifier = Modifier.fillMaxWidth())
            }
        }
    }
}

@Composable
private fun DialogueEditor(vm: StudioViewModel, index: Int, shot: Shot) {
    val characters = vm.storyboard?.characters.orEmpty()
    val locked = vm.job?.running == true
    fun set(lines: List<Line>) = vm.updateShot(index, shot.copy(lines = lines))
    shot.lines.forEachIndexed { k, line ->
        fun change(new: Line) = set(shot.lines.toMutableList().also { it[k] = new })
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) {
                Dropdown("角色", characters.map { it.id to it.name }, line.speaker) { id -> if (!locked && id != null) change(line.copy(speaker = id)) }
            }
            Box(Modifier.weight(1f)) {
                Dropdown("情绪", vm.catalog?.emotions.orEmpty().map { it.id to it.name }.ifEmpty { listOf(line.emotion to line.emotion) }, line.emotion) { id ->
                    if (!locked && id != null) change(line.copy(emotion = id))
                }
            }
            IconButton(onClick = { set(shot.lines.filterIndexed { i, _ -> i != k }) }, enabled = !locked, modifier = Modifier.size(28.dp)) {
                Icon(Icons.Outlined.Close, "删除台词", tint = Studio.Muted, modifier = Modifier.size(18.dp))
            }
        }
        OutlinedTextField(line.text, { change(line.copy(text = it.take(120))) }, readOnly = locked, label = { Text("台词") }, modifier = Modifier.fillMaxWidth())
    }
    if (shot.lines.size < 6 && characters.isNotEmpty()) TextButton(enabled = !locked, onClick = {
        val next = characters.firstOrNull { it.id != shot.lines.lastOrNull()?.speaker } ?: characters.first()
        set(shot.lines + Line(next.id, ""))
    }) { Text("添加台词") }
}

@Composable
private fun RenderBar(vm: StudioViewModel, onPlay: (String) -> Unit, modifier: Modifier) {
    val job = vm.job
    Surface(modifier.fillMaxWidth().padding(12.dp), shape = RoundedCornerShape(12.dp), shadowElevation = 6.dp, color = Studio.Surface) {
        Row(Modifier.padding(horizontal = 14.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                val q = mapOf("standard" to "标准", "fine" to "精细", "ultra" to "极致")[vm.settings.quality]
                Text("${vm.settings.resolution}，${vm.settings.fps} fps，${q}精度", color = Studio.Ink2, style = Tabular.copy(fontSize = 12.sp))
                when {
                    job == null -> {}
                    job.running -> Text(
                        "${statusLabel(job.status)}，${job.shots.count { it.status == "done" }}/${job.shots.size} 个镜头完成",
                        color = Studio.Progress, fontWeight = FontWeight.SemiBold, fontSize = 13.sp,
                    )
                    job.status == "done" -> Text("渲染完成", color = Studio.Ok, fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                    else -> Text("渲染失败", color = Studio.Err, fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                }
            }
            when {
                job?.running == true -> CircularProgressIndicator(Modifier.size(22.dp), color = Studio.Progress, strokeWidth = 2.dp)
                job?.status == "done" -> Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = vm::startRender, enabled = !vm.submitting) { Text("重新渲染") }
                    Button(onClick = { onPlay(job.id) }, shape = RoundedCornerShape(8.dp)) {
                        Icon(Icons.Outlined.PlayArrow, null); Text("播放")
                    }
                }
                job?.status == "failed" -> Button(onClick = vm::retry, shape = RoundedCornerShape(8.dp)) { Text("重试失败镜头") }
                else -> Button(onClick = vm::startRender, enabled = !vm.submitting, shape = RoundedCornerShape(8.dp)) { Text("开始渲染") }
            }
        }
    }
}

// ---------------------------------------------------------------- Options

@Composable
private fun OptionsSheet(vm: StudioViewModel, onDismiss: () -> Unit) {
    var tab by remember { mutableIntStateOf(if (vm.automatic) 3 else 0) }
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true), containerColor = Studio.Surface) {
        if (!vm.automatic) TabRow(selectedTabIndex = tab, containerColor = Studio.Surface) {
            listOf("画面", "声音", "品牌", "输出").forEachIndexed { i, label ->
                Tab(selected = tab == i, onClick = { tab = i }, text = { Text(label) })
            }
        }
        LazyColumn(contentPadding = PaddingValues(18.dp), verticalArrangement = Arrangement.spacedBy(16.dp), modifier = Modifier.height(560.dp)) {
            when (tab) {
                0 -> item { VisualOptions(vm) }
                1 -> item { SoundOptions(vm) }
                2 -> item { BrandOptions(vm) }
                else -> item { OutputOptions(vm) }
            }
        }
    }
}

@Composable
private fun Segmented(options: List<Pair<String?, String>>, selected: String?, onSelect: (String?) -> Unit) {
    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
        options.forEachIndexed { i, (value, label) ->
            SegmentedButton(
                selected = value == selected, onClick = { onSelect(value) },
                shape = SegmentedButtonDefaults.itemShape(i, options.size),
                label = { Text(label, fontSize = 13.sp, maxLines = 1) },
            )
        }
    }
}

@Composable
private fun Dropdown(label: String, options: List<Pair<String?, String>>, selected: String?, onSelect: (String?) -> Unit) {
    var open by remember { mutableStateOf(false) }
    ExposedDropdownMenuBox(expanded = open, onExpandedChange = { open = it }) {
        OutlinedTextField(
            value = options.firstOrNull { it.first == selected }?.second ?: options.first().second,
            onValueChange = {}, readOnly = true, label = { Text(label) },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(open) },
            modifier = Modifier.fillMaxWidth().menuAnchor(MenuAnchorType.PrimaryNotEditable),
        )
        ExposedDropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            options.forEach { (value, text) -> DropdownMenuItem(text = { Text(text) }, onClick = { onSelect(value); open = false }) }
        }
    }
}

@Composable
private fun VisualOptions(vm: StudioViewModel) {
    val o = vm.options
    val drama = vm.settings.kind == "drama"
    Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Column {
            SectionLabel("类型")
            Segmented(listOf("narrated" to "旁白视频", "drama" to "短剧"), if (drama) "drama" else "narrated") { vm.settings = vm.settings.copy(kind = it ?: "narrated") }
        }
        Column {
            SectionLabel("视觉风格")
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                val styles = listOf(null) + (vm.catalog?.styles ?: emptyList()).filter { !drama || it.renderer != "blender" }
                styles.forEach { s ->
                    val selected = o.styleId == s?.id
                    Column(
                        Modifier.width(100.dp).clip(RoundedCornerShape(6.dp))
                            .border(if (selected) 2.dp else 1.dp, if (selected) Studio.Accent else Studio.Line, RoundedCornerShape(6.dp))
                            .clickable { vm.options = o.copy(styleId = s?.id) }
                    ) {
                        Box(Modifier.fillMaxWidth().height(34.dp)) {
                            Swatch(s?.swatch ?: listOf("#F6F7F9", "#DCE0E6", "#C5CBD4", "#9AA3B2"))
                        }
                        Text(s?.name ?: "自动", fontSize = 12.sp, modifier = Modifier.padding(6.dp), maxLines = 1,
                            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal)
                    }
                }
            }
        }
        Column {
            SectionLabel("画幅")
            Segmented(listOf(null to "自动", "16:9" to "16:9", "9:16" to "9:16", "1:1" to "1:1"), o.aspectRatio) { vm.options = o.copy(aspectRatio = it) }
        }
        Dropdown("镜头数", listOf<Pair<String?, String>>(null to "自动") + (1..12).map { "$it" to "$it 个" }, o.shots?.toString()) {
            vm.options = o.copy(shots = it?.toInt())
        }
        Dropdown("目标时长", listOf<Pair<String?, String>>(null to "自动") + listOf(15, 30, 45, 60, 90, 120).map { "$it" to "$it 秒" }, o.targetSeconds?.toString()) {
            vm.options = o.copy(targetSeconds = it?.toInt())
        }
        Column {
            SectionLabel("节奏")
            Segmented(listOf(null to "自动", "calm" to "舒缓", "standard" to "标准", "fast" to "快"), o.pacing) { vm.options = o.copy(pacing = it) }
        }
        OutlinedTextField(o.audience, { vm.options = o.copy(audience = it) }, label = { Text("目标受众") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(o.tone, { vm.options = o.copy(tone = it) }, label = { Text("语气") }, modifier = Modifier.fillMaxWidth())
    }
}

private val LANGUAGES = listOf<Pair<String?, String>>(
    null to "跟随创意", "zh-CN" to "普通话", "yue-CN" to "粤语", "en-US" to "英语（美式）", "en-GB" to "英语（英式）",
    "ja-JP" to "日语", "ko-KR" to "韩语", "fr-FR" to "法语", "de-DE" to "德语", "es-ES" to "西班牙语", "pt-BR" to "葡萄牙语",
)

/** Shows the chosen voice, of the narrator or of a character; the dialog lists the voices of one language with a preview of each. */
@Composable
private fun VoicePicker(
    vm: StudioViewModel, language: String?, label: String = "配音员", selected: String = vm.settings.voice,
    onSelect: (String) -> Unit = { vm.settings = vm.settings.copy(voice = it) },
) {
    val forCharacter = label != "配音员"
    val voices = vm.catalog?.voices?.let { all -> if (forCharacter) all.sortedByDescending { it.role } else all } ?: return
    val current = voices.firstOrNull { it.id == selected }
    var open by remember { mutableStateOf(false) }
    var playing by remember { mutableStateOf<String?>(null) }
    val player = remember { android.media.MediaPlayer() }
    DisposableEffect(Unit) { onDispose { player.release() } }
    fun stop() { player.reset(); playing = null }
    fun play(voice: Voice) {
        val stopOnly = playing == voice.id
        stop()
        if (stopOnly) return
        playing = voice.id
        runCatching {
            player.setDataSource(BuildConfig.API_BASE + voice.sample)
            player.setOnPreparedListener { it.start() }
            player.setOnCompletionListener { playing = null }
            player.setOnErrorListener { _, _, _ -> playing = null; vm.say("试听加载失败，请稍后再试"); true }
            player.prepareAsync()
        }.onFailure { playing = null }
    }
    Column {
        SectionLabel(label)
        OutlinedButton(onClick = { open = true }, modifier = Modifier.fillMaxWidth()) {
            Text(current?.name ?: "自动", modifier = Modifier.weight(1f))
            Text("试听与更换", color = Studio.Accent, fontSize = 12.sp)
        }
    }
    if (!open) return
    val languages = voices.map { it.language }.distinct().filter { language == null || it == language }
    var shown by remember { mutableStateOf(current?.language?.takeIf { it in languages } ?: languages.firstOrNull()) }
    AlertDialog(
        onDismissRequest = { stop(); open = false },
        confirmButton = { TextButton(onClick = { stop(); open = false }) { Text("完成") } },
        title = { Text(if (forCharacter) label else "选择配音") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (languages.size > 1) Dropdown("语言", LANGUAGES.filter { it.first in languages }, shown) { shown = it }
                LazyColumn(Modifier.heightIn(max = 380.dp)) {
                    items((if (forCharacter) emptyList<Voice?>() else listOf<Voice?>(null)) + voices.filter { it.language == shown }) { voice ->
                        val id = voice?.id ?: "auto"
                        Row(
                            Modifier.fillMaxWidth().clickable { onSelect(id) },
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            RadioButton(selected = selected == id, onClick = { onSelect(id) })
                            Column(Modifier.weight(1f)) {
                                Text(voice?.name ?: "自动", fontSize = 14.sp)
                                val note = if (voice == null) "根据内容挑选合适的声音" else voice.description
                                if (note.isNotEmpty()) Text(note, color = Studio.Muted, fontSize = 12.sp)
                            }
                            if (voice != null && voice.sample.isNotEmpty()) TextButton(onClick = { play(voice) }) {
                                Text(if (playing == voice.id) "停止" else "试听")
                            }
                        }
                    }
                }
            }
        },
    )
}

@Composable
private fun SoundOptions(vm: StudioViewModel) {
    val s = vm.settings
    Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
        MixOptions(vm)
        val drama = s.kind == "drama"
        if (!drama) SwitchRow("旁白配音", s.narration) { vm.settings = s.copy(narration = it) }
        if (!drama && !s.narration) {
            Text("关闭旁白后，画面文字承担叙述，每个镜头由模型决定时长。", color = Studio.Muted, style = MaterialTheme.typography.bodySmall)
            return@Column
        }
        Dropdown("语言", LANGUAGES, vm.options.language) { lang ->
            vm.options = vm.options.copy(language = lang)
            val voice = vm.catalog?.voices?.firstOrNull { it.id == s.voice }
            if (lang != null && voice != null && voice.language != lang) vm.settings = s.copy(voice = "auto")
        }
        if (!drama) VoicePicker(vm, vm.options.language)
        Column {
            SectionLabel("语速 ${s.speechRate}%")
            Slider(value = s.speechRate.toFloat(), onValueChange = { vm.settings = s.copy(speechRate = (it / 5).toInt() * 5) }, valueRange = 70f..140f, steps = 13)
        }
        SwitchRow("烧录字幕", s.subtitles) { vm.settings = s.copy(subtitles = it) }
        if (s.subtitles) Column {
            SectionLabel("字幕字号")
            Segmented(listOf("s" to "小", "m" to "中", "l" to "大"), s.subtitleSize) { vm.settings = s.copy(subtitleSize = it ?: "m") }
        }
    }
}

/** Music and effects, for every kind of video. */
@Composable
private fun MixOptions(vm: StudioViewModel) {
    val s = vm.settings
    val moods = vm.catalog?.music.orEmpty()
    if (moods.isEmpty()) return
    Dropdown("配乐", listOf<Pair<String?, String>>("auto" to "自动搭配", "off" to "关闭") + moods.map { it.id to it.name }, s.music) { vm.settings = s.copy(music = it ?: "auto") }
    SwitchRow("音效与环境声", s.sounds) { vm.settings = s.copy(sounds = it) }
}

@Composable
private fun BrandOptions(vm: StudioViewModel) {
    val b = vm.options.brand
    fun set(update: (com.studiomaker.app.data.Brand) -> com.studiomaker.app.data.Brand) { vm.options = vm.options.copy(brand = update(b)) }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("填写后，模型会在结尾加入品牌落版，并使用品牌色。", color = Studio.Muted, style = MaterialTheme.typography.bodySmall)
        OutlinedTextField(b.name, { v -> set { it.copy(name = v.take(60)) } }, label = { Text("品牌名称") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(b.slogan, { v -> set { it.copy(slogan = v.take(120)) } }, label = { Text("口号") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(b.callToAction, { v -> set { it.copy(callToAction = v.take(120)) } }, label = { Text("行动号召") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(
            b.colors.joinToString(", "),
            { v -> set { it.copy(colors = v.split(",", " ").map(String::trim).filter { c -> c.matches(Regex("#[0-9a-fA-F]{6}")) }.take(5)) } },
            label = { Text("品牌色（HEX，逗号分隔，如 #D6336C）") }, modifier = Modifier.fillMaxWidth(),
        )
        if (b.colors.isNotEmpty()) Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            b.colors.forEach { Box(Modifier.size(28.dp).clip(RoundedCornerShape(6.dp)).background(hex(it))) }
        }
    }
}

@Composable
private fun OutputOptions(vm: StudioViewModel) {
    val s = vm.settings
    Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
        vm.catalog?.models?.takeIf { it.isNotEmpty() }?.let { models ->
            Column { SectionLabel("生成模型"); Segmented(models.map { it.id to it.name }, models.firstOrNull { it.id == s.model }?.id ?: models.first().id) { vm.settings = s.copy(model = it ?: "claude") } }
        }
        val drama = s.kind == "drama"
        if (vm.automatic) Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            SectionLabel("类型")
            Segmented(listOf("auto" to "自动", "narrated" to "旁白视频", "drama" to "短剧"), s.kind) { vm.settings = s.copy(kind = it ?: "auto") }
            if (drama) Text("自动写剧本、设计角色，由角色自己开口说话，通常 20–40 分钟完成。", color = Studio.Muted, fontSize = 12.sp)
        }
        if (vm.automatic && !drama && vm.catalog?.styles?.any { it.renderer == "blender" } == true) Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            SectionLabel("画面")
            Segmented(listOf("auto" to "自动", "animation" to "动画", "realistic" to "真实 3D"), s.look) { vm.settings = s.copy(look = it ?: "auto") }
            if (s.look == "realistic") Text("三维建模和光线追踪，约需 30–60 分钟；不适合人物和动物。", color = Studio.Muted, fontSize = 12.sp)
        }
        if (vm.automatic && !drama) VoicePicker(vm, null)
        if (vm.automatic) MixOptions(vm)
        Column { SectionLabel("分辨率"); Segmented(listOf("720p" to "720p", "1080p" to "1080p"), s.resolution) { vm.settings = s.copy(resolution = it ?: "1080p") } }
        Column { SectionLabel("帧率"); Segmented(listOf("24" to "24 fps", "30" to "30 fps"), s.fps.toString()) { vm.settings = s.copy(fps = it?.toInt() ?: 30) } }
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            SectionLabel("制作精度")
            listOf(
                Triple("standard", "标准", "速度优先，不做审片"),
                Triple("fine", "精细", "自动审片一轮并修改，推荐"),
                Triple("ultra", "极致", "最高推理强度，审片两轮，耗时最长"),
            ).forEach { (value, title, desc) ->
                val selected = s.quality == value
                Column(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp))
                        .background(if (selected) Studio.AccentSoft else Studio.Surface)
                        .border(1.dp, if (selected) Studio.Accent else Studio.LineStrong, RoundedCornerShape(8.dp))
                        .clickable { vm.settings = s.copy(quality = value) }.padding(12.dp)
                ) {
                    Text(title, fontWeight = FontWeight.SemiBold)
                    Text(desc, color = Studio.Muted, fontSize = 12.sp)
                }
            }
        }
    }
}

@Composable
private fun SwitchRow(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = MaterialTheme.typography.labelLarge, color = Studio.Ink2, modifier = Modifier.weight(1f))
        Switch(checked = checked, onCheckedChange = onChange)
    }
}
