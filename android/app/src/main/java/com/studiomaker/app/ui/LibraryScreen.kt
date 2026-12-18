@file:OptIn(ExperimentalMaterial3Api::class)

package com.studiomaker.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.AsyncImage
import com.studiomaker.app.StudioViewModel
import com.studiomaker.app.ui.theme.Studio
import com.studiomaker.app.ui.theme.Tabular
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@Composable
fun LibraryScreen(vm: StudioViewModel, onOpen: (String) -> Unit) {
    LaunchedEffect(Unit) { vm.refreshLibrary() }
    val fmt = SimpleDateFormat("M月d日 HH:mm", Locale.CHINA)

    PullToRefreshBox(isRefreshing = vm.libraryLoading, onRefresh = vm::refreshLibrary, modifier = Modifier.fillMaxSize()) {
        LazyVerticalGrid(
            columns = GridCells.Adaptive(160.dp),
            contentPadding = PaddingValues(16.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            modifier = Modifier.fillMaxSize(),
        ) {
            item(span = { GridItemSpan(maxLineSpan) }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("你渲染过的视频，点击播放、下载或删除。", color = Studio.Muted, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                    TextButton(onClick = vm::signOut) { Text("退出 ${vm.email}", fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis) }
                }
            }
            if (vm.library.isEmpty() && !vm.libraryLoading) {
                item(span = { GridItemSpan(maxLineSpan) }) {
                    Column(Modifier.fillMaxWidth().padding(top = 60.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                        Text("还没有作品", style = MaterialTheme.typography.titleMedium)
                        Spacer(Modifier.height(6.dp))
                        Text("在「创作」中生成分镜并开始渲染，完成的视频会出现在这里。", color = Studio.Muted, fontSize = 13.sp)
                    }
                }
            }
            items(vm.library, key = { it.id }) { j ->
                Column(
                    Modifier.clip(RoundedCornerShape(12.dp)).background(Studio.Surface)
                        .border(1.dp, Studio.Line, RoundedCornerShape(12.dp)).clickable { onOpen(j.id) }
                ) {
                    Box(Modifier.fillMaxWidth().aspectRatio(16f / 9f).background(Studio.Frame), contentAlignment = Alignment.Center) {
                        if (j.thumbnailUrl != null) AsyncImage(
                            model = vm.mediaUrl(j.thumbnailUrl), contentDescription = null,
                            contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize(),
                        ) else Text(statusLabel(j.status), color = Color(0xFF8D97A8), fontSize = 12.sp)
                    }
                    Column(Modifier.padding(10.dp)) {
                        Text(j.storyboard.title, style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Spacer(Modifier.height(4.dp))
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(fmt.format(Date((j.createdAt * 1000).toLong())), color = Studio.Muted, style = Tabular.copy(fontSize = 11.sp), modifier = Modifier.weight(1f))
                            StatusPill(j)
                        }
                    }
                }
            }
        }
    }
}
