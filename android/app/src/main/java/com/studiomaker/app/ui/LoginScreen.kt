package com.studiomaker.app.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.studiomaker.app.auth.AuthManager
import com.studiomaker.app.data.RenderSettings
import com.studiomaker.app.data.Shot
import com.studiomaker.app.ui.theme.Studio
import kotlinx.coroutines.launch

@Composable
fun LoginScreen(auth: AuthManager) {
    val scope = rememberCoroutineScope()
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        scope.launch {
            runCatching { auth.completeSignIn(result.data) }.onFailure { error = it.message ?: "登录失败，请重试" }
            busy = false
        }
    }

    Column(Modifier.fillMaxSize().background(Studio.Frame).safeDrawingPadding()) {
        // A miniature of the product: one frame on screen, three clips on the timeline
        Column(Modifier.weight(1f).fillMaxWidth().padding(28.dp), verticalArrangement = Arrangement.Center) {
            Box(
                Modifier.fillMaxWidth().aspectRatio(16f / 9f).clip(RoundedCornerShape(8.dp)).background(Color(0xFFF3F6FB))
            ) {
                Box(Modifier.padding(start = 24.dp, top = 22.dp).size(110.dp, 12.dp).clip(RoundedCornerShape(3.dp)).background(Color(0xFF263238)))
                Box(Modifier.align(Alignment.CenterEnd).padding(end = 40.dp).size(84.dp).clip(CircleShape).background(Color(0xFF3D5AFE)))
                Box(Modifier.align(Alignment.BottomEnd).padding(end = 22.dp, bottom = 34.dp).size(90.dp, 22.dp).clip(RoundedCornerShape(4.dp)).background(Color(0xFFFFB74D)))
                Text(
                    "为什么天空是蓝色的？", color = Color.White, fontSize = 13.sp,
                    modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = 8.dp)
                        .background(Color(0x66000000), RoundedCornerShape(3.dp)).padding(horizontal = 6.dp)
                )
            }
            Spacer(Modifier.height(16.dp))
            TimelineRibbon(
                shots = listOf(Shot(narration = "开场：问题抛出"), Shot(narration = "原理拆解，循序渐进"), Shot(narration = "总结要点与回顾")),
                settings = RenderSettings(),
                job = null,
                onShotClick = {},
            )
        }
        Column(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(topStart = 22.dp, topEnd = 22.dp)).background(Studio.Paper)
                .padding(horizontal = 24.dp, vertical = 28.dp)
        ) {
            Text("把一句创意，做成一支动画短片", style = MaterialTheme.typography.headlineSmall, color = Studio.Ink)
            Spacer(Modifier.height(10.dp))
            Text(
                "Claude Opus 5.6 或 GPT-6.2 Astra 写分镜、逐个镜头编写动画、自己审片修改，再配上旁白和字幕。",
                color = Studio.Ink2, style = MaterialTheme.typography.bodyMedium
            )
            Spacer(Modifier.height(22.dp))
            Button(
                onClick = {
                    busy = true; error = null
                    scope.launch {
                        runCatching { launcher.launch(auth.signInIntent()) }
                            .onFailure { error = it.message ?: "无法打开登录页"; busy = false }
                    }
                },
                enabled = !busy,
                modifier = Modifier.fillMaxWidth().height(48.dp),
                shape = RoundedCornerShape(8.dp),
            ) {
                if (busy) CircularProgressIndicator(Modifier.size(18.dp), color = Color.White, strokeWidth = 2.dp)
                else Text("登录")
            }
            error?.let {
                Spacer(Modifier.height(10.dp))
                Text(it, color = Studio.Err, style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}
