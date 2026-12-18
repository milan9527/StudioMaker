@file:OptIn(ExperimentalMaterial3Api::class)

package com.studiomaker.app.ui

import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Environment
import androidx.annotation.OptIn as AndroidXOptIn
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.Share
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.MediaItem
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView
import com.studiomaker.app.StudioViewModel
import com.studiomaker.app.data.Job
import com.studiomaker.app.ui.theme.Studio
import kotlinx.coroutines.delay

@Composable
fun PlayerScreen(vm: StudioViewModel, jobId: String, onBack: () -> Unit, onOpenStoryboard: () -> Unit) {
    var job by remember { mutableStateOf(vm.library.firstOrNull { it.id == jobId } ?: vm.job?.takeIf { it.id == jobId }) }
    var confirmDelete by remember { mutableStateOf(false) }
    val context = LocalContext.current

    // Fetch the latest state; keep refreshing while it renders
    LaunchedEffect(jobId) {
        while (true) {
            vm.fetchJob(jobId)?.let { job = it }
            if (job?.running != true) break
            delay(5000)
        }
    }

    Column(Modifier.fillMaxSize().background(Studio.Paper)) {
        CenterAlignedTopAppBar(
            title = { Text(job?.storyboard?.title ?: "作品", maxLines = 1, overflow = TextOverflow.Ellipsis) },
            navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Outlined.ArrowBack, "返回") } },
            colors = TopAppBarDefaults.centerAlignedTopAppBarColors(containerColor = Studio.Surface),
        )
        val j = job
        if (j == null) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
            return@Column
        }
        Column(Modifier.verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            val ratio = when (j.storyboard.aspectRatio) { "9:16" -> 9f / 16f; "1:1" -> 1f; else -> 16f / 9f }
            Box(
                Modifier.fillMaxWidth().heightIn(max = 560.dp).clip(RoundedCornerShape(10.dp)).background(Color.Black),
                contentAlignment = Alignment.Center,
            ) {
                if (j.status == "done" && j.videoUrl != null) {
                    VideoPlayer(vm.mediaUrl(j.videoUrl), Modifier.aspectRatio(ratio))
                } else {
                    Column(Modifier.aspectRatio(16f / 9f).padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                        if (j.running) CircularProgressIndicator(color = Studio.Progress)
                        Spacer(Modifier.height(10.dp))
                        Text(
                            if (j.running) "正在${statusLabel(j.status)}，${j.shots.count { it.status == "done" }}/${j.shots.size} 个镜头完成" else "渲染失败：${j.error.orEmpty()}",
                            color = Color.White,
                        )
                    }
                }
            }
            Text(
                listOfNotNull(j.duration?.let { "%.1f 秒".format(it) }, "${j.storyboard.shots.size} 个镜头", j.storyboard.aspectRatio, j.settings.resolution, "${j.settings.fps} fps").joinToString("，"),
                color = Studio.Ink2, style = MaterialTheme.typography.bodySmall,
            )
            if (j.status == "done" && j.videoUrl != null) Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Button(onClick = { download(context, vm.mediaUrl(j.videoUrl), j.storyboard.title); vm.say("已开始下载到「影片/StudioMaker」") }, shape = RoundedCornerShape(8.dp)) {
                    Icon(Icons.Outlined.Download, null); Spacer(Modifier.width(6.dp)); Text("下载")
                }
                OutlinedButton(onClick = { share(context, vm.mediaUrl(j.videoUrl), j.storyboard.title) }) {
                    Icon(Icons.Outlined.Share, null); Spacer(Modifier.width(6.dp)); Text("分享")
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedButton(onClick = { vm.openJob(j); onOpenStoryboard() }) {
                    Icon(Icons.Outlined.Edit, null); Spacer(Modifier.width(6.dp)); Text("打开分镜")
                }
                if (!j.running) OutlinedButton(onClick = { confirmDelete = true }) {
                    Icon(Icons.Outlined.Delete, null, tint = Studio.Err); Spacer(Modifier.width(6.dp)); Text("删除作品", color = Studio.Err)
                }
            }
        }
        if (confirmDelete) AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("删除「${j.storyboard.title}」？") },
            text = { Text("视频文件会一并删除，无法恢复。") },
            confirmButton = { TextButton(onClick = { confirmDelete = false; vm.deleteJob(j, onBack) }) { Text("删除", color = Studio.Err) } },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text("取消") } },
        )
    }
}

@AndroidXOptIn(UnstableApi::class)
@Composable
private fun VideoPlayer(url: String, modifier: Modifier) {
    val context = LocalContext.current
    val player = remember(url) {
        ExoPlayer.Builder(context).build().apply {
            setMediaItem(MediaItem.fromUri(url))
            prepare()
            playWhenReady = true
        }
    }
    DisposableEffect(player) { onDispose { player.release() } }
    AndroidView(factory = { PlayerView(it).apply { this.player = player; setShowBuffering(PlayerView.SHOW_BUFFERING_WHEN_PLAYING) } }, modifier = modifier)
}

private fun safeName(title: String) = title.replace(Regex("[\\\\/:*?\"<>|]"), "_").take(60)

private fun download(context: Context, url: String, title: String) {
    val request = DownloadManager.Request(Uri.parse(url))
        .setTitle(title)
        .setMimeType("video/mp4")
        .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
        .setDestinationInExternalPublicDir(Environment.DIRECTORY_MOVIES, "StudioMaker/${safeName(title)}.mp4")
    (context.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(request)
}

private fun share(context: Context, url: String, title: String) {
    val intent = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_SUBJECT, title)
        putExtra(Intent.EXTRA_TEXT, "$title\n$url")
    }
    context.startActivity(Intent.createChooser(intent, "分享视频"))
}

@Suppress("unused")
private fun Job.isPlayable() = status == "done" && videoUrl != null
