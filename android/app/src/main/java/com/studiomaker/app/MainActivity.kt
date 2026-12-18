package com.studiomaker.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.lifecycle.viewmodel.compose.viewModel
import com.studiomaker.app.ui.LoginScreen
import com.studiomaker.app.ui.MainScreen
import com.studiomaker.app.ui.theme.StudioTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val app = application as StudioApp
        setContent {
            StudioTheme {
                val signedIn by app.auth.signedIn.collectAsState()
                if (!signedIn) {
                    LoginScreen(app.auth)
                } else {
                    val vm: StudioViewModel = viewModel { StudioViewModel(app) }
                    MainScreen(vm)
                }
            }
        }
    }
}
