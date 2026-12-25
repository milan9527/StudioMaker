package com.studiomaker.app.data

import com.studiomaker.app.BuildConfig
import com.studiomaker.app.auth.AuthManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.concurrent.TimeUnit

class ApiException(message: String, val status: Int = 0) : Exception(message)

val json = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    encodeDefaults = true
}

/** Same-origin API served by CloudFront under the /api path. */
class Api(private val auth: AuthManager) {
    private val http = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(90, TimeUnit.SECONDS) // storyboard generation can take ~40s
        .build()
    private val jsonType = "application/json".toMediaType()

    fun url(path: String) = if (path.startsWith("http")) path else BuildConfig.API_BASE + path

    private suspend fun send(method: String, path: String, body: String? = null): String = withContext(Dispatchers.IO) {
        val token = auth.freshAccessToken() ?: throw ApiException("请先登录", 401)
        val request = Request.Builder()
            .url(url(path))
            .header("Authorization", "Bearer $token")
            .method(method, body?.toRequestBody(jsonType) ?: if (method == "POST") "{}".toRequestBody(jsonType) else null)
            .build()
        http.newCall(request).execute().use { res ->
            val text = res.body?.string().orEmpty()
            if (res.code == 401) {
                auth.signOutLocally()
                throw ApiException("登录已过期，请重新登录", 401)
            }
            if (!res.isSuccessful) {
                val detail = runCatching { json.parseToJsonElement(text).jsonObject["detail"]?.jsonPrimitive?.content }.getOrNull()
                throw ApiException(detail ?: "请求失败（${res.code}），请稍后重试", res.code)
            }
            text
        }
    }

    suspend fun catalog(): Catalog = json.decodeFromString(send("GET", "/api/catalog"))
    suspend fun storyboard(brief: Brief): Storyboard =
        json.decodeFromString(send("POST", "/api/storyboard", json.encodeToString(Brief.serializer(), brief)))
    suspend fun createJob(sb: Storyboard, settings: RenderSettings): Job =
        json.decodeFromString(send("POST", "/api/jobs", json.encodeToString(RenderRequest.serializer(), RenderRequest(sb, settings))))
    suspend fun createAutomatic(idea: String, settings: RenderSettings): Job =
        json.decodeFromString(send("POST", "/api/jobs/automatic", json.encodeToString(
            AutomaticRequest.serializer(), AutomaticRequest(idea, OutputSettings(settings.resolution, settings.fps, settings.quality, settings.model, settings.look, settings.voice,
                settings.kind, settings.music, settings.sounds)))))
    suspend fun jobs(): List<Job> = json.decodeFromString(send("GET", "/api/jobs"))
    suspend fun job(id: String): Job = json.decodeFromString(send("GET", "/api/jobs/$id"))
    suspend fun retry(id: String): Job = json.decodeFromString(send("POST", "/api/jobs/$id/retry"))
    suspend fun delete(id: String) { send("DELETE", "/api/jobs/$id") }

    companion object {
        /** Public sign-in settings written by the web deployment (no auth needed). */
        suspend fun webConfig(): WebConfig = withContext(Dispatchers.IO) {
            OkHttpClient().newCall(Request.Builder().url(BuildConfig.API_BASE + "/config.json").build()).execute().use {
                if (!it.isSuccessful) throw ApiException("无法连接服务器（${it.code}）")
                json.decodeFromString(WebConfig.serializer(), it.body!!.string())
            }
        }
    }
}
