package com.studiomaker.app.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// Mirrors the StudioMaker API (backend/studiomaker/*.py)

@Serializable
data class Character(
    val id: String, val name: String, val gender: String, val voice: String = "", val look: String = "",
    @SerialName("voice_fixed") val voiceFixed: Boolean = false,
)

@Serializable
data class Line(val speaker: String, val text: String, val emotion: String = "calm", val pause: Double = 0.3)

@Serializable
data class Shot(
    val scene: String = "",
    val narration: String = "",
    val seconds: Double = 5.0,
    val lines: List<Line> = emptyList(),
    val ambience: String = "",
    val music: String = "",
)

@Serializable
data class Storyboard(
    val title: String,
    val language: String,
    @SerialName("voice_gender") val voiceGender: String,
    @SerialName("aspect_ratio") val aspectRatio: String,
    val design: String,
    val shots: List<Shot>,
    val storyline: String = "",
    @SerialName("style_id") val styleId: String = "",
    val voice: String = "",
    val kind: String = "narrated",
    val characters: List<Character> = emptyList(),
    val music: String = "",
) {
    val drama get() = kind == "drama"
}

@Serializable
data class Brand(
    val name: String = "",
    val slogan: String = "",
    @SerialName("call_to_action") val callToAction: String = "",
    val colors: List<String> = emptyList(),
)

@Serializable
data class Brief(
    val idea: String,
    @SerialName("template_id") val templateId: String? = null,
    @SerialName("style_id") val styleId: String? = null,
    @SerialName("aspect_ratio") val aspectRatio: String? = null,
    val shots: Int? = null,
    @SerialName("target_seconds") val targetSeconds: Int? = null,
    val language: String? = null,
    val audience: String = "",
    val tone: String = "",
    val pacing: String? = null,
    val narration: Boolean = true,
    val brand: Brand? = null,
    val model: String = "claude",
    val kind: String = "narrated",
)

@Serializable
data class RenderSettings(
    val resolution: String = "1080p",
    val fps: Int = 30,
    val quality: String = "fine",
    val model: String = "claude",
    val look: String = "auto",
    val narration: Boolean = true,
    val voice: String = "auto",
    @SerialName("speech_rate") val speechRate: Int = 100,
    val subtitles: Boolean = true,
    @SerialName("subtitle_size") val subtitleSize: String = "m",
    val kind: String = "auto",
    val music: String = "auto",
    val sounds: Boolean = true,
)

@Serializable
data class ShotState(val status: String = "pending", val error: String? = null)

@Serializable
data class Job(
    val id: String,
    val status: String,
    @SerialName("created_at") val createdAt: Double,
    val storyboard: Storyboard,
    val shots: List<ShotState>,
    val settings: RenderSettings = RenderSettings(),
    val error: String? = null,
    @SerialName("video_url") val videoUrl: String? = null,
    @SerialName("thumbnail_url") val thumbnailUrl: String? = null,
    val duration: Double? = null,
    val mode: String = "animation",
    val requirements: String? = null,
) {
    val running get() = status != "done" && status != "failed"
}

@Serializable
data class StyleDef(val id: String, val name: String, val description: String, val swatch: List<String>, val renderer: String = "html")

@Serializable
data class TemplateDef(
    val id: String,
    val category: String,
    val name: String,
    val description: String,
    @SerialName("style_id") val styleId: String,
    @SerialName("aspect_ratio") val aspectRatio: String,
    val shots: Int,
    val pacing: String,
    val tone: String,
    val example: String,
    val audience: String = "",
    val brand: Brand = Brand(),
    val storyboard: Storyboard? = null,
    val kind: String = "narrated",
)

@Serializable
data class Voice(
    val id: String, val name: String, val language: String, val gender: String,
    val sample: String = "", val engine: String = "", val description: String = "",
    val role: Boolean = false,
)

/** A named choice such as a music mood, an ambience or an emotion. */
@Serializable
data class Option(val id: String, val name: String)

@Serializable
data class ModelDef(val id: String, val name: String)

@Serializable
data class Catalog(val templates: List<TemplateDef>, val styles: List<StyleDef>, val voices: List<Voice>, val models: List<ModelDef> = emptyList(),
    val music: List<Option> = emptyList(), val ambience: List<Option> = emptyList(), val emotions: List<Option> = emptyList())

@Serializable
data class WebConfig(val authDomain: String, val clientId: String)

@Serializable
data class RenderRequest(val storyboard: Storyboard, val settings: RenderSettings)

@Serializable
data class OutputSettings(
    val resolution: String = "1080p",
    val fps: Int = 30,
    val quality: String = "fine",
    val model: String = "claude",
    val look: String = "auto",
    val voice: String = "auto",
    val kind: String = "auto",
    val music: String = "auto",
    val sounds: Boolean = true,
)

@Serializable
data class AutomaticRequest(val idea: String, val output: OutputSettings)
