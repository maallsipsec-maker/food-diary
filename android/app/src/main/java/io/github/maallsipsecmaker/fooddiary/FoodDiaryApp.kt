package io.github.maallsipsecmaker.fooddiary

import android.app.Application
import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import io.github.maallsipsecmaker.fooddiary.data.Prefs
import io.github.maallsipsecmaker.fooddiary.i18n.I18n
import io.github.maallsipsecmaker.fooddiary.sync.SyncWorker

class FoodDiaryApp : Application() {
    override fun onCreate() {
        super.onCreate()
        I18n.init(this)
        Prefs.init(this)
        registerConnectivityTrigger()
        if (Prefs.isPaired()) {
            SyncWorker.enqueue(this)
        }
    }

    private fun registerConnectivityTrigger() {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager ?: return
        val req = NetworkRequest.Builder()
            .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .build()
        cm.registerNetworkCallback(req, object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                if (Prefs.isPaired()) {
                    SyncWorker.enqueue(applicationContext)
                }
            }
        })
    }
}
