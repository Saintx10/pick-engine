plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val siteUrl = System.getenv("VIGIL_URL") ?: "https://the-machine.showemimomichael99.workers.dev/"
val keystorePath = System.getenv("VIGIL_KEYSTORE")

android {
    namespace = "dev.vigil.app"
    compileSdk = 34

    defaultConfig {
        applicationId = "dev.vigil.app"
        minSdk = 24
        targetSdk = 34
        versionCode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()
        versionName = "1.0.${System.getenv("GITHUB_RUN_NUMBER") ?: "0"}"
        buildConfigField("String", "SITE_URL", "\"$siteUrl\"")
    }

    signingConfigs {
        create("release") {
            if (keystorePath != null) {
                storeFile = file(keystorePath)
                storePassword = System.getenv("VIGIL_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("VIGIL_KEY_ALIAS")
                keyPassword = System.getenv("VIGIL_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            if (keystorePath != null) signingConfig = signingConfigs.getByName("release")
        }
    }
    buildFeatures { buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.swiperefreshlayout:swiperefreshlayout:1.1.0")
    implementation("androidx.webkit:webkit:1.11.0")
    implementation("androidx.work:work-runtime-ktx:2.9.1")
}
