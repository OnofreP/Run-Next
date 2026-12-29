package com.runnext.run_next

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import java.io.File
import java.io.FileNotFoundException
import java.nio.ByteBuffer
import java.security.KeyStore
import java.security.SecureRandom
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Identidad local de estación. La clave AES queda en Android Keystore y el
 * archivo de credenciales en almacenamiento privado excluido de respaldos.
 * Si no se puede descifrar una identidad existente, no se reemplaza.
 */
object StationIdentity {
    private const val ALIAS = "runnext_station_identity_v1"
    private const val VERSION = 1

    private fun keyStore() = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }

    private fun getKey(create: Boolean): SecretKey {
        val store = keyStore()
        val existing = store.getKey(ALIAS, null) as? SecretKey
        if (existing != null) return existing
        check(create) { "Clave de estación no disponible" }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").apply {
            init(
                KeyGenParameterSpec.Builder(
                    ALIAS,
                    KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
                ).setKeySize(256)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setRandomizedEncryptionRequired(true)
                    .build()
            )
        }.generateKey()
    }

    @Synchronized
    fun loadOrCreate(context: Context): Map<String, String> {
        val path = File(context.noBackupFilesDir, "runnext_station_identity.bin")
        val file = AtomicFile(path)
        val saved: ByteArray? = try {
            file.openRead().use { it.readBytes() }
        } catch (error: FileNotFoundException) {
            if (path.exists() || File(path.path + ".bak").exists()) throw error
            null
        }

        val decoded: String
        if (saved == null) {
            val identity = UUID.randomUUID().toString()
            val secret = ByteArray(32).apply { SecureRandom().nextBytes(this) }
                .joinToString("") { "%02x".format(it.toInt() and 0xff) }
            decoded = "$identity\n$secret"
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, getKey(true))
            val encrypted = cipher.doFinal(decoded.toByteArray(Charsets.UTF_8))
            val iv = cipher.iv
            val bytes = ByteBuffer.allocate(8 + iv.size + encrypted.size)
                .putInt(VERSION).putInt(iv.size).put(iv).put(encrypted).array()
            val stream = file.startWrite()
            try {
                stream.write(bytes)
                file.finishWrite(stream)
            } catch (error: Exception) {
                file.failWrite(stream)
                throw error
            }
        } else {
            require(saved.size in 32..4096)
            val reader = ByteBuffer.wrap(saved)
            require(reader.int == VERSION)
            val length = reader.int
            require(length in 12..16 && reader.remaining() > length)
            val iv = ByteArray(length).apply { reader.get(this) }
            val encrypted = ByteArray(reader.remaining()).apply { reader.get(this) }
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, getKey(false), GCMParameterSpec(128, iv))
            decoded = String(cipher.doFinal(encrypted), Charsets.UTF_8)
        }
        val parts = decoded.split("\n")
        require(parts.size == 2)
        UUID.fromString(parts[0])
        require(parts[1].matches(Regex("[0-9a-f]{64}")))
        return mapOf("installation_id" to parts[0], "device_secret" to parts[1])
    }
}
