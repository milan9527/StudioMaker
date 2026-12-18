package com.studiomaker.app.ui

import androidx.compose.foundation.border
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.studiomaker.app.StudioViewModel
import com.studiomaker.app.data.RenderSettings
import com.studiomaker.app.data.TemplateDef
import com.studiomaker.app.ui.theme.Studio

@Composable
fun TemplatesScreen(vm: StudioViewModel, onPicked: () -> Unit) {
    val catalog = vm.catalog
    var filter by remember { mutableStateOf("全部") }
    var search by remember { mutableStateOf("") }
    var pending by remember { mutableStateOf<TemplateDef?>(null) }
    if (catalog == null) {
        Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
            CircularProgressIndicator()
        }
        return
    }
    val categories = listOf("全部") + catalog.templates.map { it.category }.distinct()
    val pick = { t: TemplateDef ->
        if (vm.storyboard != null && vm.fromTemplate != t.id) {
            pending = t
        } else {
            vm.applyTemplate(t)
            onPicked()
        }
    }

    LazyVerticalGrid(
        columns = GridCells.Adaptive(160.dp),
        contentPadding = PaddingValues(16.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item(span = { GridItemSpan(maxLineSpan) }) {
            Column {
                Text("每个模板都是一个完整项目：分镜、品牌和选项都已填好，替换成你的内容即可渲染。", color = Studio.Muted, style = MaterialTheme.typography.bodySmall)
                if (vm.hasTemplateDraft) {
                    TextButton(onClick = { vm.resumeTemplateDraft(); onPicked() }, enabled = !vm.generating && !vm.submitting) {
                        Text("继续上次模板编辑")
                    }
                }
                OutlinedTextField(search, { search = it }, label = { Text("搜索 ${catalog.templates.size} 个场景模板") },
                    singleLine = true, modifier = Modifier.fillMaxWidth())
                Spacer(Modifier.height(10.dp))
                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    items(categories) { c ->
                        FilterChip(
                            selected = filter == c, onClick = { filter = c }, label = { Text(c) },
                            colors = FilterChipDefaults.filterChipColors(selectedContainerColor = Studio.Ink, selectedLabelColor = Color.White),
                        )
                    }
                }
            }
        }
        items(catalog.templates.filter {
            (filter == "全部" || it.category == filter) &&
                "${it.name} ${it.category} ${it.description} ${it.example}".contains(search.trim(), ignoreCase = true)
        }, key = { it.id }) { t ->
            TemplateCard(vm, t) { pick(t) }
        }
    }

    pending?.let { t ->
        AlertDialog(
            onDismissRequest = { pending = null },
            title = { Text("载入「${t.name}」？") },
            text = { Text("会替换当前的创意和分镜。") },
            confirmButton = { TextButton(onClick = { vm.applyTemplate(t); pending = null; onPicked() }) { Text("载入模板") } },
            dismissButton = { TextButton(onClick = { pending = null }) { Text("取消") } },
        )
    }
}

@Composable
fun TemplateCard(vm: StudioViewModel, t: TemplateDef, modifier: Modifier = Modifier, onClick: () -> Unit) {
    val style = vm.style(t.styleId)
    val seconds = t.storyboard?.shots?.sumOf { shotSeconds(it, RenderSettings()) }?.toInt()
    Column(
        modifier.clip(RoundedCornerShape(12.dp)).background(Studio.Surface)
            .border(1.dp, Studio.Line, RoundedCornerShape(12.dp)).clickable(onClick = onClick)
    ) {
        StylePoster(
            style, t.aspectRatio,
            Modifier.fillMaxWidth().height(110.dp).background((style?.swatch?.firstOrNull()?.let(::hex) ?: Studio.Paper).copy(alpha = .14f))
        )
        Column(Modifier.padding(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconBadge(templateIcon(t.id), style?.swatch?.getOrNull(1)?.let(::hex) ?: Studio.Ink, size = 30)
                Spacer(Modifier.width(8.dp))
                Text(t.name, style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            Spacer(Modifier.height(6.dp))
            Text(t.description, color = Studio.Ink2, fontSize = 12.sp, maxLines = 2, overflow = TextOverflow.Ellipsis, minLines = 2)
            Spacer(Modifier.height(4.dp))
            Text(
                listOfNotNull(style?.name, t.aspectRatio, "${t.shots} 个镜头", seconds?.let { "约 $it 秒" }).joinToString("，"),
                color = Studio.Muted, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
        }
    }
}
