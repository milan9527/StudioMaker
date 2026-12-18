package com.studiomaker.app.ui

import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.GridView
import androidx.compose.material.icons.outlined.VideoLibrary
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.studiomaker.app.StudioViewModel
import com.studiomaker.app.ui.theme.Studio

private data class Tab(val route: String, val label: String, val icon: androidx.compose.ui.graphics.vector.ImageVector)

private val TABS = listOf(
    Tab("create", "创作", Icons.Outlined.Edit),
    Tab("templates", "模板", Icons.Outlined.GridView),
    Tab("library", "作品", Icons.Outlined.VideoLibrary),
)

fun NavHostController.switchTab(route: String) = navigate(route) {
    popUpTo(graph.findStartDestination().id) { saveState = true }
    launchSingleTop = true
    restoreState = true
}

@Composable
fun MainScreen(vm: StudioViewModel) {
    val nav = rememberNavController()
    val snackbar = remember { SnackbarHostState() }
    val entry by nav.currentBackStackEntryAsState()
    val route = entry?.destination?.route

    LaunchedEffect(Unit) {
        vm.loadCatalog()
        vm.messages.collect { snackbar.showSnackbar(it) }
    }

    Scaffold(
        containerColor = Studio.Paper,
        snackbarHost = { SnackbarHost(snackbar) },
        bottomBar = {
            if (route?.startsWith("player") != true) NavigationBar(containerColor = Studio.Surface) {
                TABS.forEach { tab ->
                    NavigationBarItem(
                        selected = route == tab.route,
                        onClick = {
                            if (tab.route == "create") vm.newCreation()
                            nav.switchTab(tab.route)
                        },
                        icon = { Icon(tab.icon, contentDescription = null) },
                        label = { Text(tab.label) },
                        colors = NavigationBarItemDefaults.colors(indicatorColor = Studio.AccentSoft, selectedIconColor = Studio.Accent),
                    )
                }
            }
        },
    ) { padding ->
        NavHost(nav, startDestination = "create", modifier = Modifier.padding(padding)) {
            composable("create") { CreateScreen(vm, onPlay = { nav.navigate("player/$it") }, onTemplates = { nav.switchTab("templates") }) }
            composable("templates") { TemplatesScreen(vm, onPicked = { nav.switchTab("create") }) }
            composable("library") { LibraryScreen(vm, onOpen = { nav.navigate("player/$it") }) }
            composable("player/{id}") { back ->
                PlayerScreen(
                    vm, back.arguments?.getString("id").orEmpty(),
                    onBack = { nav.popBackStack() },
                    onOpenStoryboard = { nav.popBackStack(); nav.switchTab("create") },
                )
            }
        }
    }
}
