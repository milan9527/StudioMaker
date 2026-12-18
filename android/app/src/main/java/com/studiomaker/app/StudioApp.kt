package com.studiomaker.app

import android.app.Application
import com.studiomaker.app.auth.AuthManager
import com.studiomaker.app.data.Api

class StudioApp : Application() {
    lateinit var auth: AuthManager
        private set
    lateinit var api: Api
        private set

    override fun onCreate() {
        super.onCreate()
        auth = AuthManager(this)
        api = Api(auth)
    }
}
