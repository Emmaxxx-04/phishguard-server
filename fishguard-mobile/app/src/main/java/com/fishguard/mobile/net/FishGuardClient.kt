package com.fishguard.mobile.net

import com.google.gson.Gson
import com.google.gson.annotations.SerializedName
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query
import java.io.IOException
import java.util.concurrent.TimeUnit

/** Adresse du service FishGuard. Modifiable dans Compte > Serveur (tests en local). */
const val DEFAULT_SERVER_URL = "https://fishguard.me"

// ---------------------------------------------------------------------------
// Formats de l'API Flask (app.py, signalements.py). Tous les champs sont
// nullables : Gson ne respecte pas les valeurs par défaut Kotlin.
// ---------------------------------------------------------------------------
data class AnalyzeRequest(val text: String, val channel: String, val sender: String)

data class Indicator(
    val key: String?,
    /** "high" (signe grave), "medium" (signe d'alerte) ou "low" (indice). */
    val level: String?,
    val title: String?,
    val why: String?,
    val excerpts: List<String>?
)

data class CommunityMatch(
    val type: String?,
    val affichage: String?,
    val categorie: String?,
    val signalements: Int?
)

/** Réponse de POST /api/analyze : score entre 0 et 1, et non 0-100. */
data class AnalyzeResponse(
    val score: Double?,
    val label: String?,
    val reasons: List<String>?,
    val indicators: List<Indicator>?,
    val advice: List<String>?,
    val community: List<CommunityMatch>?
)

data class LoginRequest(val email: String, val password: String, val device: String, val replaces: String?)
data class LoginResponse(@SerializedName("api_key") val apiKey: String?, @SerializedName("user_name") val userName: String?)

data class MeResponse(val nom: String?, val email: String?, val analyses: Int?, val arnaques: Int?)

data class BlacklistEntry(
    val type: String?,
    val valeur: String?,
    val categorie: String?,
    @SerializedName("categorie_label") val categorieLabel: String?,
    val signalements: Int?,
    @SerializedName("dernier_signalement") val dernierSignalement: String?
)
data class BlacklistResponse(@SerializedName("genere_le") val genereLe: String?, val elements: List<BlacklistEntry>?)

data class MyReport(
    val type: String?,
    val affichage: String?,
    val statut: String?,
    val categorie: String?,
    @SerializedName("categorie_label") val categorieLabel: String?,
    val signalements: Int?,
    val date: String?
)
data class MyReportsResponse(val seuil: Int?, val elements: List<MyReport>?)

data class ReportRequest(val type: String, val valeur: String, val categorie: String?, val source: String = "mobile")
data class ReportedEntry(val type: String?, val affichage: String?, val signalements: Int?, val seuil: Int?, val statut: String?)
data class ReportResponse(val ok: Boolean?, val fiches: List<ReportedEntry>?)

interface FishGuardApi {
    @POST("api/analyze") suspend fun analyze(@Body body: AnalyzeRequest): AnalyzeResponse
    @POST("api/mobile/login") suspend fun login(@Body body: LoginRequest): LoginResponse
    @POST("api/mobile/logout") suspend fun logout(): Map<String, Any>
    @GET("api/me") suspend fun me(): MeResponse
    @GET("api/liste-noire") suspend fun blacklist(@Query("type") type: String? = null): BlacklistResponse
    @GET("api/signalements/mine") suspend fun myReports(): MyReportsResponse
    @POST("api/signalements") suspend fun report(@Body body: ReportRequest): ReportResponse
}

/** Erreur lisible : message du serveur (« email ou mot de passe incorrect »), ou réseau. */
class ApiError(message: String, val status: Int? = null) : Exception(message)

object FishGuardClient {

    private val gson = Gson()

    fun create(baseUrl: String, apiKey: String?, timeoutSeconds: Long = 8): FishGuardApi {
        val auth = Interceptor { chain ->
            val req = if (!apiKey.isNullOrBlank()) {
                chain.request().newBuilder().header("X-API-Key", apiKey).build()
            } else chain.request()
            chain.proceed(req)
        }
        val http = OkHttpClient.Builder()
            .connectTimeout(timeoutSeconds, TimeUnit.SECONDS)
            .readTimeout(timeoutSeconds + 4, TimeUnit.SECONDS)
            .addInterceptor(auth)
            .build()
        val url = baseUrl.trim().ifBlank { DEFAULT_SERVER_URL }.trimEnd('/') + "/"
        return Retrofit.Builder()
            .baseUrl(url)
            .client(http)
            .addConverterFactory(GsonConverterFactory.create(gson))
            .build()
            .create(FishGuardApi::class.java)
    }

    /** Exécute un appel et transforme les erreurs en [ApiError] avec un message en français. */
    suspend fun <T> call(block: suspend () -> T): Result<T> = try {
        Result.success(block())
    } catch (e: HttpException) {
        val body = try { e.response()?.errorBody()?.string() } catch (_: Exception) { null }
        val msg = try { gson.fromJson(body, Map::class.java)?.get("error") as? String } catch (_: Exception) { null }
        Result.failure(ApiError(msg?.replaceFirstChar { it.uppercase() } ?: "Erreur du serveur (${e.code()})", e.code()))
    } catch (e: IOException) {
        Result.failure(ApiError("Pas de connexion au serveur FishGuard"))
    } catch (e: Exception) {
        Result.failure(ApiError(e.message ?: "Erreur inattendue"))
    }
}
