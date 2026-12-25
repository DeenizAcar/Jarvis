import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

// google-services.json (Firebase) git'e girmez. Yoksa uygulama FCM'siz derlenir.
val hasFirebase = file("google-services.json").exists()
if (hasFirebase) apply(plugin = "com.google.gms.google-services")

android {
    namespace = "com.deniz.jarvis"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.deniz.jarvis"
        minSdk = 26
        targetSdk = 36
        versionCode = 26
        versionName = "0.8.3"
        // Yapay zekâ kütüphanesi işlemci başına ~20 MB: telefon arm64. Emülatör için: gradlew … -Pemulator
        ndk { abiFilters += if (project.hasProperty("emulator")) listOf("x86_64") else listOf("arm64-v8a") }
        testInstrumentationRunner = "com.deniz.jarvis.Surucu" // emülatör denemesi (src/androidTest)
        // PC'nin Tailscale adresi (Ayarlar'dan değiştirilebilir).
        buildConfigField("String", "DEFAULT_SERVER_URL", "\"http://100.119.168.10:8765\"")
        buildConfigField("boolean", "HAS_FIREBASE", hasFirebase.toString())
    }

    // HUD sayfası (repo kökündeki hud/index.html) APK'ya gömülür; PC servisi aynı dosyayı /hud'da sunar.
    sourceSets["main"].assets.srcDir("../../hud")

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.core)
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    implementation(libs.okhttp)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.litertlm) // internetsiz yapay zekâ (Gemma), yalnız telefonda
    testImplementation(libs.junit)
}
