package com.studiomaker.app.auth

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.util.Base64
import com.studiomaker.app.BuildConfig
import com.studiomaker.app.data.Api
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.suspendCancellableCoroutine
import net.openid.appauth.AuthState
import net.openid.appauth.AuthorizationException
import net.openid.appauth.AuthorizationRequest
import net.openid.appauth.AuthorizationResponse
import net.openid.appauth.AuthorizationService
import net.openid.appauth.AuthorizationServiceConfiguration
import net.openid.appauth.ResponseTypeValues
import org.json.JSONObject
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * Amazon Cognito managed login via AppAuth: authorization code + PKCE in a Custom Tab,
 * tokens persisted encrypted, refreshed transparently.
 */
class AuthManager(context: Context) {
    private val store = SecureStore(context)
    private val service = AuthorizationService(context)
    private var state: AuthState = store.get(KEY_STATE)?.let { runCatching { AuthState.jsonDeserialize(it) }.getOrNull() } ?: AuthState()
    private val _signedIn = MutableStateFlow(state.isAuthorized)
    val signedIn: StateFlow<Boolean> = _signedIn

    val email: String
        get() = state.idToken?.let { claims(it).optString("email") }.orEmpty()

    /** Intent that opens the Cognito sign-in page. */
    suspend fun signInIntent(): Intent {
        val cfg = Api.webConfig()
        store.put(KEY_CLIENT, cfg.clientId)
        val serviceConfig = AuthorizationServiceConfiguration(
            Uri.parse("${cfg.authDomain}/oauth2/authorize"),
            Uri.parse("${cfg.authDomain}/oauth2/token"),
        )
        val request = AuthorizationRequest.Builder(
            serviceConfig, cfg.clientId, ResponseTypeValues.CODE, Uri.parse(BuildConfig.REDIRECT_URI)
        )
            .setScopes("openid", "email", "profile")
            .setPrompt(if (store.get(KEY_FORCE_LOGIN) == "1") "login" else null)
            .setAdditionalParameters(mapOf("lang" to "zh-CN"))
            .build()
        return service.getAuthorizationRequestIntent(request)
    }

    /** Completes sign-in with the result of the Custom Tab. */
    suspend fun completeSignIn(data: Intent?) {
        val response = data?.let { AuthorizationResponse.fromIntent(it) }
        val error = data?.let { AuthorizationException.fromIntent(it) }
        if (response == null) throw error ?: IllegalStateException("登录已取消")
        state = AuthState(response, error)
        val tokens = suspendCancellableCoroutine { cont ->
            service.performTokenRequest(response.createTokenExchangeRequest()) { tokenResponse, ex ->
                if (tokenResponse != null) cont.resume(tokenResponse) else cont.resumeWithException(ex ?: IllegalStateException("登录失败"))
            }
        }
        state.update(tokens, null)
        persist()
        store.put(KEY_FORCE_LOGIN, null)
        _signedIn.value = true
    }

    /** A valid access token, refreshing it when it is about to expire. */
    suspend fun freshAccessToken(): String? {
        if (!state.isAuthorized) return null
        return runCatching {
            suspendCancellableCoroutine<String?> { cont ->
                state.performActionWithFreshTokens(service) { accessToken, _, ex ->
                    if (ex != null) cont.resumeWithException(ex) else cont.resume(accessToken)
                }
            }
        }.onSuccess { persist() }.getOrElse {
            signOutLocally()
            null
        }
    }

    fun signOutLocally() {
        state = AuthState()
        persist()
        _signedIn.value = false
    }

    /** Signs out and makes the next sign-in ask for credentials again. */
    fun signOut() {
        store.put(KEY_FORCE_LOGIN, "1")
        signOutLocally()
    }

    private fun persist() = store.put(KEY_STATE, state.jsonSerializeString())

    private fun claims(jwt: String): JSONObject = runCatching {
        JSONObject(String(Base64.decode(jwt.split(".")[1], Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP)))
    }.getOrDefault(JSONObject())

    companion object {
        private const val KEY_STATE = "auth_state"
        private const val KEY_CLIENT = "client_id"
        private const val KEY_FORCE_LOGIN = "force_login"
    }
}
