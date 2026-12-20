package com.runnext.run_next

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import android.os.SystemClock
import android.util.Log
import org.json.JSONObject
import java.io.File

class GpsRecordingService : Service(), LocationListener {

    companion object {
        const val CHANNEL_ID = "run_next_gps"
        const val NOTIFICATION_ID = 2026

        const val ACTION_START = "com.runnext.gps.START"
        const val ACTION_STOP = "com.runnext.gps.STOP"

        @Volatile
        var running = false
            private set

        @Volatile
        var samples = 0
            private set

        @Volatile
        var lastError: String? = null
            private set
    }

    private lateinit var locationManager: LocationManager
    private var wakeLock: PowerManager.WakeLock? = null
    private var outputFile: File? = null

    override fun onCreate() {
        super.onCreate()

        locationManager =
            getSystemService(LOCATION_SERVICE) as LocationManager

        createNotificationChannel()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {

        when (intent?.action) {

            ACTION_START -> {
                if (!running) {
                    startRecording()
                }
            }

            ACTION_STOP -> {
                stopRecording()
            }

            else -> stopSelf()
        }

        return START_NOT_STICKY
    }

    private fun startRecording() {

        lastError = null
        samples = 0

        try {
            startForeground(
                NOTIFICATION_ID,
                createNotification()
            )

            if (checkSelfPermission(
                    Manifest.permission.ACCESS_FINE_LOCATION
                ) != PackageManager.PERMISSION_GRANTED
            ) {
                throw SecurityException(
                    "Se requiere ubicacion precisa"
                )
            }

            if (!locationManager.isProviderEnabled(
                    LocationManager.GPS_PROVIDER
                )
            ) {
                throw IllegalStateException("GPS desactivado")
            }

            val directory = File(filesDir, "gps_native")
            directory.mkdirs()

            outputFile = File(
                directory,
                "gps_${System.currentTimeMillis()}.jsonl"
            )

            outputFile!!.createNewFile()

            val powerManager =
                getSystemService(POWER_SERVICE) as PowerManager

            wakeLock = powerManager.newWakeLock(
                PowerManager.PARTIAL_WAKE_LOCK,
                "RunNext:GPSRecording"
            )

            // Limite de seguridad de ocho horas.
            wakeLock?.acquire(8L * 60 * 60 * 1000)

            locationManager.requestLocationUpdates(
                LocationManager.GPS_PROVIDER,
                1000L,
                0f,
                this
            )

            running = true

            Log.i("RunNextGPS", "Grabacion nativa iniciada")

        } catch (error: Exception) {

            lastError = error.message ?: "Error GPS"

            Log.e("RunNextGPS", "Error al iniciar", error)

            stopRecording()
        }
    }

    override fun onLocationChanged(location: Location) {

        if (!running) return

        try {
            val sample = JSONObject().apply {

                put("latitude", location.latitude)
                put("longitude", location.longitude)

                put(
                    "altitude",
                    if (location.hasAltitude())
                        location.altitude else JSONObject.NULL
                )

                put("accuracy", location.accuracy.toDouble())

                put(
                    "speed",
                    if (location.hasSpeed())
                        location.speed.toDouble()
                    else JSONObject.NULL
                )

                put("recorded_at", location.time)
                put("received_at", System.currentTimeMillis())

                put(
                    "elapsed_realtime_ns",
                    location.elapsedRealtimeNanos
                )

                put(
                    "received_elapsed_realtime_ns",
                    SystemClock.elapsedRealtimeNanos()
                )

                put("provider", location.provider)
            }

            outputFile?.appendText(
                sample.toString() + "\n"
            )

            samples++

            Log.d(
                "RunNextGPS",
                "Muestra $samples, precision=${location.accuracy}"
            )

        } catch (error: Exception) {

            lastError = error.message ?: "Error de almacenamiento"

            Log.e("RunNextGPS", "Error al guardar GPS", error)

            stopRecording()
        }
    }

    override fun onProviderDisabled(provider: String) {
        Log.w("RunNextGPS", "Proveedor desactivado: $provider")
    }

    override fun onProviderEnabled(provider: String) {
        Log.i("RunNextGPS", "Proveedor activado: $provider")
    }

    private fun createNotificationChannel() {

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {

            val channel = NotificationChannel(
                CHANNEL_ID,
                "Grabacion GPS Run Next",
                NotificationManager.IMPORTANCE_LOW
            )

            getSystemService(
                NotificationManager::class.java
            ).createNotificationChannel(channel)
        }
    }

    private fun createNotification(): Notification {

        val builder =
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                Notification.Builder(this, CHANNEL_ID)
            } else {
                Notification.Builder(this)
            }

        return builder
            .setContentTitle("Run Next GPS")
            .setContentText("Registrando coordenadas nativas")
            .setSmallIcon(android.R.drawable.ic_menu_mylocation)
            .setOngoing(true)
            .build()
    }

    private fun releaseResources() {

        running = false

        if (::locationManager.isInitialized) {
            locationManager.removeUpdates(this)
        }

        wakeLock?.let {
            if (it.isHeld) it.release()
        }

        wakeLock = null
    }

    private fun stopRecording() {

        releaseResources()

        stopForeground(STOP_FOREGROUND_REMOVE)

        stopSelf()

        Log.i("RunNextGPS", "Grabacion finalizada: $samples muestras")
    }

    override fun onDestroy() {

        releaseResources()

        super.onDestroy()
    }
}
