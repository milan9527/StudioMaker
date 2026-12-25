package com.studiomaker.app

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.studiomaker.app.data.Brand
import com.studiomaker.app.data.Brief
import com.studiomaker.app.data.Catalog
import com.studiomaker.app.data.Character
import com.studiomaker.app.data.Job
import com.studiomaker.app.data.RenderSettings
import com.studiomaker.app.data.Shot
import com.studiomaker.app.data.Storyboard
import com.studiomaker.app.data.TemplateDef
import kotlinx.coroutines.Job as CoroutineJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/** Options sent with the storyboard request (narration lives in RenderSettings and is copied in). */
data class BriefOptions(
    val templateId: String? = null,
    val styleId: String? = null,
    val aspectRatio: String? = null,
    val shots: Int? = null,
    val targetSeconds: Int? = null,
    val pacing: String? = null,
    val language: String? = null,
    val audience: String = "",
    val tone: String = "",
    val brand: Brand = Brand(),
)

private data class EditorDraft(
    val idea: String = "",
    val options: BriefOptions = BriefOptions(),
    val settings: RenderSettings = RenderSettings(),
    val storyboard: Storyboard? = null,
    val fromTemplate: String? = null,
    val job: Job? = null,
)

class StudioViewModel(private val app: StudioApp) : ViewModel() {
    private val api = app.api

    var catalog by mutableStateOf<Catalog?>(null)
        private set
    var idea by mutableStateOf("")
    var options by mutableStateOf(BriefOptions())
    var settings by mutableStateOf(RenderSettings())
    var automatic by mutableStateOf(true)
        private set
    var storyboard by mutableStateOf<Storyboard?>(null)
    var fromTemplate by mutableStateOf<String?>(null)
        private set
    var job by mutableStateOf<Job?>(null)
        private set
    var generating by mutableStateOf(false)
        private set
    var submitting by mutableStateOf(false)
        private set
    var library by mutableStateOf<List<Job>>(emptyList())
        private set
    var libraryLoading by mutableStateOf(false)
        private set

    private val _messages = MutableSharedFlow<String>(extraBufferCapacity = 8)
    val messages: SharedFlow<String> = _messages
    private var poller: CoroutineJob? = null
    private var templateDraft by mutableStateOf<EditorDraft?>(null)
    val hasTemplateDraft get() = templateDraft != null

    val email get() = app.auth.email

    fun say(text: String) { _messages.tryEmit(text) }

    private fun currentDraft() = EditorDraft(idea, options, settings, storyboard, fromTemplate, job)

    private fun restoreDraft(draft: EditorDraft) {
        stopPolling()
        idea = draft.idea
        options = draft.options
        settings = draft.settings
        storyboard = draft.storyboard
        fromTemplate = draft.fromTemplate
        job = draft.job
        draft.job?.takeIf { it.running }?.let { watch(it.id) }
    }

    fun returnToAutomatic() {
        newCreation()
    }

    fun newCreation() {
        if (generating || submitting) return
        if (!automatic) templateDraft = currentDraft()
        automatic = true
        restoreDraft(EditorDraft())
    }

    fun resumeTemplateDraft() {
        val draft = templateDraft ?: return
        if (generating || submitting) return
        automatic = false
        restoreDraft(draft)
    }

    fun loadCatalog() {
        if (catalog != null) return
        viewModelScope.launch {
            runCatching { api.catalog() }.onSuccess { catalog = it }.onFailure { say(it.message ?: "无法加载模板") }
        }
    }

    fun template(id: String?) = catalog?.templates?.firstOrNull { it.id == id }
    fun style(id: String?) = catalog?.styles?.firstOrNull { it.id == id }

    /** Loads the whole template: idea, options, sample brand and its complete storyboard. */
    fun applyTemplate(t: TemplateDef) {
        if (generating || submitting) return
        automatic = false
        idea = t.example
        options = BriefOptions(
            templateId = t.id, styleId = t.styleId, aspectRatio = t.aspectRatio, shots = t.shots,
            pacing = t.pacing, tone = t.tone, audience = t.audience, language = options.language, brand = t.brand,
        )
        settings = settings.copy(narration = true, kind = t.kind)
        stopPolling()
        job = null
        storyboard = t.storyboard
        fromTemplate = t.storyboard?.let { t.id }
        say(if (t.storyboard != null) "已载入「${t.name}」，替换文字、数据和品牌后即可渲染" else "已应用模板「${t.name}」")
    }

    fun generateStoryboard() {
        if (generating || submitting || job?.running == true) return
        if (idea.trim().length < 2) return say("先写下你的创意")
        val o = options
        val voice = catalog?.voices?.firstOrNull { it.id == settings.voice }
        val brief = Brief(
            idea = idea.trim(), templateId = o.templateId, styleId = o.styleId, aspectRatio = o.aspectRatio,
            shots = o.shots, targetSeconds = o.targetSeconds, language = o.language ?: voice?.language,
            audience = o.audience, tone = o.tone, pacing = o.pacing, narration = settings.narration, brand = o.brand,
            model = settings.model, kind = if (settings.kind == "drama") "drama" else "narrated",
        )
        generating = true
        viewModelScope.launch {
            runCatching { api.storyboard(brief) }
                .onSuccess { storyboard = it; fromTemplate = null; stopPolling(); job = null }
                .onFailure { say(it.message ?: "生成分镜失败") }
            generating = false
        }
    }

    fun startAutomatic() {
        if (generating || submitting || job?.running == true) return
        if (idea.trim().length < 2) return say("先写下你的视频要求")
        submitting = true
        val requestIdea = idea.trim()
        val requestSettings = settings
        viewModelScope.launch {
            runCatching { api.createAutomatic(requestIdea, requestSettings) }
                .onSuccess {
                    stopPolling()
                    job = it; storyboard = null; fromTemplate = null
                    watch(it.id)
                    say("已提交自动制作，完成后可在「作品」中播放")
                }
                .onFailure { say(it.message ?: "提交失败") }
            submitting = false
        }
    }

    fun updateShot(index: Int, shot: Shot) {
        if (job?.running == true) return
        val sb = storyboard ?: return
        storyboard = sb.copy(shots = sb.shots.toMutableList().also { it[index] = shot })
    }

    fun removeShot(index: Int) {
        if (job?.running == true) return
        val sb = storyboard ?: return
        if (sb.shots.size == 1) return say("至少保留一个镜头")
        storyboard = sb.copy(shots = sb.shots.toMutableList().also { it.removeAt(index) })
    }

    fun addShot() {
        if (job?.running == true) return
        val sb = storyboard ?: return
        if (sb.shots.size >= 12) return say("最多 12 个镜头")
        storyboard = sb.copy(shots = sb.shots + Shot(seconds = if (sb.drama) 3.0 else 5.0))
    }

    fun updateCharacter(index: Int, character: Character) {
        if (job?.running == true) return
        val sb = storyboard ?: return
        storyboard = sb.copy(characters = sb.characters.toMutableList().also { it[index] = character })
    }

    fun startRender() {
        if (generating || submitting || job?.running == true) return
        val sb = storyboard ?: return
        if (sb.shots.isEmpty()) return
        if (sb.drama) {
            if (sb.shots.any { it.scene.isBlank() }) return say("每个镜头都需要画面描述")
            if (sb.shots.none { shot -> shot.lines.any { it.text.isNotBlank() } }) return say("短剧至少需要一句台词")
        } else if (sb.shots.any { it.scene.isBlank() || (settings.narration && it.narration.isBlank()) })
            return say(if (settings.narration) "每个镜头都需要画面描述和旁白" else "每个镜头都需要画面描述")
        submitting = true
        viewModelScope.launch {
            runCatching { api.createJob(sb, settings) }
                .onSuccess { job = it; watch(it.id); say("已开始渲染，完成后会在「作品」中出现") }
                .onFailure { say(it.message ?: "提交失败") }
            submitting = false
        }
    }

    fun retry() {
        val id = job?.id ?: return
        viewModelScope.launch {
            runCatching { api.retry(id) }.onSuccess { job = it; watch(id) }.onFailure { say(it.message ?: "重试失败") }
        }
    }

    private fun watch(id: String) {
        stopPolling()
        poller = viewModelScope.launch {
            while (isActive) {
                runCatching { api.job(id) }.onSuccess { latest ->
                    val was = job?.status
                    job = latest
                    if (latest.mode == "automatic" && storyboard?.shots.isNullOrEmpty() && latest.storyboard.shots.isNotEmpty()) {
                        storyboard = latest.storyboard
                        settings = latest.settings
                    }
                    if (!latest.running) {
                        if (was != null && was != latest.status)
                            say(if (latest.status == "done") "「${latest.storyboard.title}」制作完成" else "制作失败，可以重试")
                        return@launch
                    }
                }
                delay(5000)
            }
        }
    }

    private fun stopPolling() { poller?.cancel(); poller = null }

    /** Opens a library item in the editor (and keeps tracking it if it is still rendering). */
    fun openJob(j: Job) {
        storyboard = j.storyboard
        settings = j.settings
        fromTemplate = null
        automatic = j.mode == "automatic"
        j.requirements?.let { idea = it }
        job = j
        if (j.running) watch(j.id) else stopPolling()
    }

    fun refreshLibrary() {
        libraryLoading = true
        viewModelScope.launch {
            runCatching { api.jobs() }.onSuccess { library = it }.onFailure { say(it.message ?: "无法加载作品") }
            libraryLoading = false
        }
    }

    suspend fun fetchJob(id: String): Job? = runCatching { api.job(id) }.onFailure { say(it.message ?: "无法加载作品") }.getOrNull()

    fun deleteJob(j: Job, onDone: () -> Unit) {
        viewModelScope.launch {
            runCatching { api.delete(j.id) }
                .onSuccess {
                    library = library.filterNot { it.id == j.id } // the per-user index is eventually consistent
                    if (job?.id == j.id) job = null
                    say("作品已删除")
                    onDone()
                }
                .onFailure { say(it.message ?: "删除失败") }
        }
    }

    fun mediaUrl(path: String) = api.url(path)

    fun signOut() {
        stopPolling()
        app.auth.signOut()
    }
}
