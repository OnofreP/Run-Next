package com.runnext.run_next

import android.content.Intent
import android.os.Build
import android.os.SystemClock
import android.view.WindowManager
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {

    private val channel = "com.runnext/native"

    override fun configureFlutterEngine(
        flutterEngine: FlutterEngine
    ) {
        super.configureFlutterEngine(flutterEngine)

        MethodChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            channel
        ).setMethodCallHandler { call, result ->

            when (call.method) {

                "monotonicTime" -> {
                    result.success(SystemClock.elapsedRealtime())
                }

                "getStationIdentity" -> {
                    try {
                        result.success(StationIdentity.loadOrCreate(this))
                    } catch (_: Exception) {
                        result.error(
                            "STATION_IDENTITY_ERROR",
                            "No se pudo abrir la identidad. Conserva los datos de Run Next.",
                            null
                        )
                    }
                }

                "keepScreenOn" -> {
                    val enabled = call.argument<Boolean>("enabled") ?: false

                    if (enabled) {
                        window.addFlags(
                            WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
                        )
                    } else {
                        window.clearFlags(
                            WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
                        )
                    }

                    result.success(true)
                }

                
                "startNativeGps" -> {
                    try {
                        val intent = Intent(
                            this,
                            GpsRecordingService::class.java
                        ).apply {
                            action = GpsRecordingService.ACTION_START
                        }

                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                            startForegroundService(intent)
                        } else {
                            startService(intent)
                        }

                        result.success(true)

                    } catch (error: Exception) {
                        result.error(
                            "GPS_START_ERROR",
                            error.message,
                            null
                        )
                    }
                }

                "stopNativeGps" -> {
                    stopService(
                        Intent(
                            this,
                            GpsRecordingService::class.java
                        )
                    )

                    result.success(true)
                }

                "nativeGpsStatus" -> {
                    result.success(
                        mapOf(
                            "running" to GpsRecordingService.running,
                            "samples" to GpsRecordingService.samples,
                            "error" to GpsRecordingService.lastError
                        )
                    )
                }

                else -> result.notImplemented()

            }
        }
    }
}
