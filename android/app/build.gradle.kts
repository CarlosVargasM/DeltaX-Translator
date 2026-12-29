import java.util.Base64
plugins { id("com.android.application") version "8.7.3"; id("org.jetbrains.kotlin.android") version "2.0.21" }
android {
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    namespace = "com.deltax.translator"; compileSdk = 35
defaultConfig { applicationId = "com.deltax.translator.noche"; minSdk = 26; targetSdk = 35; versionCode = 10; versionName = "0.10-noche" } }

dependencies { implementation("com.squareup.okhttp3:okhttp:4.12.0"); implementation("com.google.mlkit:translate:17.0.3"); implementation("com.microsoft.onnxruntime:onnxruntime-android:1.20.0") }

val generateBrandIcon by tasks.registering {
    val source = file("src/main/assets/deltax-icon.png.b64")
    val target = file("src/main/res/drawable/deltax_icon.png")
    inputs.file(source); outputs.file(target)
    doLast { target.parentFile.mkdirs(); target.writeBytes(Base64.getMimeDecoder().decode(source.readText())) }
}
tasks.named("preBuild") { dependsOn(generateBrandIcon) }
